#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-04 (Cache Stampede, MQ Rebalance & Stream Backpressure).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def drill_1_hotkey_stampede_singleflight() -> dict:
    """Drill 1: Hot-key TTL expiry stampede, Singleflight/Mutex backfire, and L1 + logical expiry."""
    m_pods = 120
    q_hot = 150_000.0  # QPS for single hot key sku:top1
    val_bytes = 8 * 1024  # 8 KiB payload
    redis_shard_cap = 120_000.0  # single Redis shard saturation QPS
    redis_nic_gbps = 10.0  # 10 Gbps shard NIC
    db_cap_qps = 8_000.0  # DB read saturation QPS
    db_safe_qps = 5_600.0  # 70% safe ceiling
    db_conn_per_pod = 20
    db_pool_total = m_pods * db_conn_per_pod  # 2,400
    l_db_norm_s = 0.012  # 12 ms normal DB query
    l_db_slow_s = 0.180  # 180 ms overloaded DB query

    # 1. Pre-expiry single-shard saturation
    shard_cpu_util_pct = (q_hot / redis_shard_cap) * 100.0
    hot_egress_gbps = (q_hot * val_bytes * 8.0) / 1e9
    nic_util_pct = (hot_egress_gbps / redis_nic_gbps) * 100.0

    # 2. Naive Cache-Aside stampede upon TTL expiry
    db_overload_x = q_hot / db_cap_qps
    misses_in_norm_window = q_hot * l_db_norm_s
    inflight_slow_total = q_hot * l_db_slow_s
    inflight_slow_per_pod = inflight_slow_total / m_pods
    db_pool_overload_x = inflight_slow_total / db_pool_total

    # 3. Per-pod Singleflight & aligned-TTL wave + leader hang blast radius
    k_aligned_keys = 200
    sf_db_queries_1key = m_pods
    sf_db_queries_wave = m_pods * k_aligned_keys
    sf_wave_db_ratio = sf_db_queries_wave / db_cap_qps
    sf_wave_pool_ratio = sf_db_queries_wave / db_pool_total
    leader_hang_s = 2.0
    q_per_pod = q_hot / m_pods
    sf_blocked_per_pod = q_per_pod * leader_hang_s
    sf_blocked_fleet = q_hot * leader_hang_s

    # 4. Distributed Mutex (SET NX) + spin-wait retry backfire
    spin_interval_s = 0.020  # 20 ms sleep retry
    retry_rounds = int(l_db_slow_s / spin_interval_s)  # 9 rounds
    mutex_redis_qps = q_hot * retry_rounds
    mutex_shard_overload_x = mutex_redis_qps / redis_shard_cap
    pod_worker_pool = 200
    mutex_blocked_per_pod = q_per_pod * l_db_slow_s
    mutex_worker_util_pct = (mutex_blocked_per_pod / pod_worker_pool) * 100.0

    # 5. L1 Local Cache (TTL=3s) + Logical Expiry + XFetch
    t_l1_s = 3.0
    t_redis_ttl_s = 60.0
    redis_qps_with_l1 = m_pods / t_l1_s  # 40 QPS
    redis_qps_reduction_x = q_hot / redis_qps_with_l1
    redis_bw_with_l1_mbps = (redis_qps_with_l1 * val_bytes * 8.0) / 1e6
    top_k_l1 = 5_000
    l1_mem_mib = (top_k_l1 * val_bytes) / (1024.0 * 1024.0)
    db_qps_logical_1key = 1.0 / t_redis_ttl_s
    db_qps_logical_200keys = k_aligned_keys / t_redis_ttl_s
    db_load_share_pct = (db_qps_logical_200keys / db_cap_qps) * 100.0

    return {
        "m_pods": m_pods,
        "q_hot_qps": int(q_hot),
        "shard_cpu_util_pct": round(shard_cpu_util_pct, 2),
        "hot_egress_gbps": round(hot_egress_gbps, 4),
        "nic_util_pct": round(nic_util_pct, 2),
        "db_overload_x": round(db_overload_x, 2),
        "misses_in_12ms_window": int(misses_in_norm_window),
        "inflight_slow_total": int(inflight_slow_total),
        "inflight_slow_per_pod": round(inflight_slow_per_pod, 1),
        "db_pool_total": db_pool_total,
        "db_pool_overload_x": round(db_pool_overload_x, 2),
        "sf_db_queries_1key": sf_db_queries_1key,
        "sf_db_queries_200keys": sf_db_queries_wave,
        "sf_wave_db_ratio": round(sf_wave_db_ratio, 2),
        "sf_wave_pool_ratio": round(sf_wave_pool_ratio, 2),
        "sf_blocked_per_pod_2s_hang": int(sf_blocked_per_pod),
        "sf_blocked_fleet_2s_hang": int(sf_blocked_fleet),
        "mutex_retry_rounds": retry_rounds,
        "mutex_redis_qps": int(mutex_redis_qps),
        "mutex_shard_overload_x": round(mutex_shard_overload_x, 2),
        "mutex_blocked_per_pod": round(mutex_blocked_per_pod, 1),
        "mutex_worker_util_pct": round(mutex_worker_util_pct, 2),
        "redis_qps_with_l1": round(redis_qps_with_l1, 1),
        "redis_qps_reduction_x": int(redis_qps_reduction_x),
        "redis_bw_with_l1_mbps": round(redis_bw_with_l1_mbps, 3),
        "l1_mem_5k_keys_mib": round(l1_mem_mib, 2),
        "db_qps_logical_200keys": round(db_qps_logical_200keys, 2),
        "db_load_share_pct": round(db_load_share_pct, 4),
    }


def drill_2_redis_slot_migration_bigkey() -> dict:
    """Drill 2: Redis Cluster slot resharding, big-key synchronous MIGRATE stall & pool exhaustion."""
    total_slots = 16_384
    n_old = 8
    n_new = 12
    data_per_old_gib = 24.0
    total_data_gib = n_old * data_per_old_gib  # 192 GiB
    target_data_per_shard_gib = total_data_gib / n_new  # 16 GiB
    export_per_old_gib = data_per_old_gib - target_data_per_shard_gib  # 8 GiB
    total_migrate_gib = export_per_old_gib * n_old  # 64 GiB

    slots_per_old = total_slots / n_old  # 2048
    slots_per_new = total_slots / n_new  # 1365.33
    slots_migrated_total = round(total_slots - n_old * slots_per_new)  # 5461
    slots_export_per_old = round(slots_per_old - slots_per_new)  # 683

    # Big-key synchronous MIGRATE stall model on Shard-03
    q_shard = 60_000.0
    big_key_mib = 128.0
    dump_rate_mib_s = 200.0
    wire_gbps = 1.0
    wire_mib_s = (wire_gbps * 1e9 / 8.0) / (1024.0 * 1024.0)  # 119.2093 MiB/s
    restore_rate_mib_s = 180.0
    sync_del_ms = 150.0

    t_dump_ms = (big_key_mib / dump_rate_mib_s) * 1000.0
    t_wire_ms = (big_key_mib / wire_mib_s) * 1000.0
    t_restore_ms = (big_key_mib / restore_rate_mib_s) * 1000.0
    t_stall_total_ms = t_dump_ms + t_wire_ms + t_restore_ms + sync_del_ms

    # Client impact during 2.57s freeze
    t_cli_timeout_s = 0.050  # 50 ms client timeout
    app_pods = 80
    pool_per_pod = 64
    pool_total = app_pods * pool_per_pod  # 5,120
    queued_cmds_during_stall = q_shard * (t_stall_total_ms / 1000.0)
    inflight_no_retry = q_shard * t_cli_timeout_s  # 3,000
    inflight_with_1retry = (q_shard * 2.0) * t_cli_timeout_s  # 6,000
    pool_overload_pct = (inflight_with_1retry / pool_total) * 100.0

    # Mitigation: pre-split big key into 1,024 sub-keys of 128 KiB + lazyfree + 20 MiB/s throttle
    sub_keys = 1024
    sub_key_kib = (big_key_mib * 1024.0) / sub_keys  # 128 KiB
    sub_key_mib = sub_key_kib / 1024.0  # 0.125 MiB
    t_sub_dump_ms = (sub_key_mib / dump_rate_mib_s) * 1000.0
    t_sub_wire_ms = (sub_key_mib / wire_mib_s) * 1000.0
    t_sub_restore_ms = (sub_key_mib / restore_rate_mib_s) * 1000.0
    t_sub_stall_ms = t_sub_dump_ms + t_sub_wire_ms + t_sub_restore_ms  # lazyfree ~0 ms

    throttle_mib_s = 20.0
    export_per_old_mib = export_per_old_gib * 1024.0  # 8,192 MiB
    mig_parallel_s = export_per_old_mib / throttle_mib_s  # 409.6 s
    mig_parallel_min = mig_parallel_s / 60.0
    mig_serial_2waves_min = (mig_parallel_s * 2.0) / 60.0

    # ASK redirection overhead on a migrating slot (assuming 50% keys moved -> 50% hit -ASK)
    ask_extra_rtt_ms = 0.8
    normal_rtt_ms = 0.4
    ask_latency_ms = normal_rtt_ms + ask_extra_rtt_ms

    return {
        "slots_migrated_total": slots_migrated_total,
        "slots_export_per_old": slots_export_per_old,
        "total_migrate_gib": round(total_migrate_gib, 1),
        "export_per_old_gib": round(export_per_old_gib, 1),
        "wire_mib_s": round(wire_mib_s, 2),
        "t_dump_ms": round(t_dump_ms, 2),
        "t_wire_ms": round(t_wire_ms, 2),
        "t_restore_ms": round(t_restore_ms, 2),
        "sync_del_ms": sync_del_ms,
        "t_stall_total_ms": round(t_stall_total_ms, 2),
        "queued_cmds_during_stall": int(round(queued_cmds_during_stall)),
        "pool_total": pool_total,
        "inflight_no_retry": int(inflight_no_retry),
        "inflight_with_1retry": int(inflight_with_1retry),
        "pool_overload_pct": round(pool_overload_pct, 2),
        "sub_keys": sub_keys,
        "sub_key_kib": round(sub_key_kib, 1),
        "t_sub_stall_ms": round(t_sub_stall_ms, 2),
        "stall_reduction_x": round(t_stall_total_ms / t_sub_stall_ms, 1),
        "throttle_mib_s": throttle_mib_s,
        "mig_parallel_s": round(mig_parallel_s, 1),
        "mig_parallel_min": round(mig_parallel_min, 2),
        "mig_serial_2waves_min": round(mig_serial_2waves_min, 2),
        "ask_latency_ms": round(ask_latency_ms, 2),
    }


def drill_3_kafka_rebalance_storm() -> dict:
    """Drill 3: Kafka consumer group rebalance storm duty-cycle collapse & static/cooperative fix."""
    partitions = 96
    n_pods = 48
    parts_per_pod = partitions // n_pods  # 2
    r_prod = 24_000.0  # msg/s total
    r_prod_per_part = r_prod / partitions  # 250 msg/s
    t_msg_norm_s = 0.0014  # 1.4 ms
    c_pod_norm = 1.0 / t_msg_norm_s  # 714.2857 msg/s
    c_fleet_norm = c_pod_norm * n_pods  # 34,285.71 msg/s
    util_norm_pct = (r_prod / c_fleet_norm) * 100.0

    # Misconfigured batch & timeout
    poll_records_bad = 1000
    max_poll_interval_bad_s = 60.0
    t_msg_slow_s = 0.075  # 75 ms under downstream DB lock/GC
    t_batch_slow_s = poll_records_bad * t_msg_slow_s  # 75 s > 60 s!

    # Eager Rebalance STW duty-cycle collapse
    t_cycle_s = 25.0  # mean interval between staggered member evictions
    t_reb_stw_s = 18.0  # Eager STW rebalance pause across all 48 pods
    duty_cycle = (t_cycle_s - t_reb_stw_s) / t_cycle_s  # 0.28
    r_eff_storm = c_fleet_norm * duty_cycle  # 9,600 msg/s
    lag_growth_per_s = r_prod - r_eff_storm  # 14,400 msg/s
    storm_dur_s = 600.0  # 10 min storm
    lag_after_10m = lag_growth_per_s * storm_dur_s  # 8,640,000 msgs

    # Post-storm catch-up time
    r_net_catchup = c_fleet_norm - r_prod  # 10,285.71 msg/s
    t_catchup_s = lag_after_10m / r_net_catchup  # 840.0 s = 14.0 min
    t_catchup_min = t_catchup_s / 60.0

    # Rolling deploy comparison: Eager dynamic vs Static Membership (KIP-345) + Cooperative (KIP-429)
    pod_restart_s = 20.0
    eager_deploy_rebs = n_pods  # 48 sequential rolling restarts
    eager_deploy_stw_s = eager_deploy_rebs * t_reb_stw_s  # 864 s
    eager_deploy_lag = r_prod * eager_deploy_stw_s  # 20,736,000 msgs

    # Static membership (session.timeout.ms=45s > 20s restart): 0 rebalances, only 2 partitions pause 20s each
    static_blast_pct = (parts_per_pod / partitions) * 100.0
    static_single_pod_lag = parts_per_pod * r_prod_per_part * pod_restart_s  # 10,000 msgs
    static_lag_reduction_x = eager_deploy_lag / static_single_pod_lag

    # CooperativeStickyAssignor unaffected ratio during real pod crash
    coop_unaffected_pct = ((partitions - parts_per_pod) / partitions) * 100.0

    # Tuned batch & poll budget: max.poll.records=50, max.poll.interval.ms=300s
    poll_records_good = 50
    max_poll_interval_good_s = 300.0
    t_batch_good_slow_s = poll_records_good * t_msg_slow_s  # 3.75 s
    safety_margin_x = max_poll_interval_good_s / t_batch_good_slow_s  # 80x
    max_tolerable_msg_ms = (max_poll_interval_good_s / poll_records_good) * 1000.0  # 6,000 ms

    return {
        "partitions": partitions,
        "n_pods": n_pods,
        "r_prod_msg_s": int(r_prod),
        "c_pod_norm_msg_s": round(c_pod_norm, 2),
        "c_fleet_norm_msg_s": round(c_fleet_norm, 2),
        "util_norm_pct": round(util_norm_pct, 2),
        "t_batch_slow_s": round(t_batch_slow_s, 1),
        "duty_cycle_pct": round(duty_cycle * 100.0, 2),
        "r_eff_storm_msg_s": round(r_eff_storm, 1),
        "lag_growth_per_s": round(lag_growth_per_s, 1),
        "lag_after_10m": int(round(lag_after_10m)),
        "r_net_catchup_msg_s": round(r_net_catchup, 2),
        "t_catchup_s": round(t_catchup_s, 1),
        "t_catchup_min": round(t_catchup_min, 2),
        "eager_deploy_stw_s": int(eager_deploy_stw_s),
        "eager_deploy_stw_min": round(eager_deploy_stw_s / 60.0, 1),
        "eager_deploy_lag": int(eager_deploy_lag),
        "static_blast_pct": round(static_blast_pct, 2),
        "static_single_pod_lag": int(static_single_pod_lag),
        "static_lag_reduction_x": round(static_lag_reduction_x, 1),
        "coop_unaffected_pct": round(coop_unaffected_pct, 2),
        "t_batch_good_slow_s": round(t_batch_good_slow_s, 2),
        "safety_margin_x": round(safety_margin_x, 1),
        "max_tolerable_msg_ms": int(max_tolerable_msg_ms),
    }


def drill_4_dlq_replay_secondary_outage() -> dict:
    """Drill 4: DLQ replay secondary DB outage, poison-pill pool capture & isolated token-bucket drain."""
    r_live_peak = 6_000.0  # TPS
    r_live_off = 2_000.0  # off-peak TPS
    c_db_max = 10_000.0  # physical DB TPS ceiling
    c_db_safe = 8_000.0  # 80% safe operating line
    spare_safe_peak = c_db_safe - r_live_peak  # 2,000 TPS

    # Backlog accumulated during 30 min (1800 s) partial outage (25% failure rate)
    outage_s = 1_800.0
    fail_ratio = 0.25
    b_dlq = r_live_peak * fail_ratio * outage_s  # 2,700,000 msgs

    # Poison pill ratio & retry amplification
    p_poison = 0.02
    n_poison_msgs = b_dlq * p_poison  # 54,000
    k_retry = 5
    retry_amp = 1.0 + p_poison * (k_retry - 1)  # 1.08

    # Unthrottled replay (20 workers * 400 TPS = 8,000 TPS raw)
    r_replay_raw = 8_000.0
    r_replay_eff = r_replay_raw * retry_amp  # 8,640 TPS
    total_db_demand = r_live_peak + r_replay_eff  # 14,640 TPS
    db_overload_pct = (total_db_demand / c_db_max) * 100.0
    db_backlog_slope = total_db_demand - c_db_max  # 4,640 TPS

    # Main-topic FIFO head-of-line blocking if DLQ injected back into live topic
    hol_delay_s = b_dlq / c_db_max  # 270.0 s
    slo_s = 5.0
    hol_slo_breach_x = hol_delay_s / slo_s  # 54x

    # Poison-pill Little's Law worker-pool capture at 2,000 TPS replay
    r_replay_check = 2_000.0
    l_norm_s = 0.005  # 5 ms
    l_poison_s = 0.500  # 500 ms lock-wait timeout
    poison_attempts_s = r_replay_check * p_poison * k_retry  # 200 attempts/s
    norm_attempts_s = r_replay_check * (1.0 - p_poison)  # 1,960 / s
    threads_poison = poison_attempts_s * l_poison_s  # 100.0
    threads_norm = norm_attempts_s * l_norm_s  # 9.8
    threads_total = threads_poison + threads_norm  # 109.8
    poison_pool_share_pct = (threads_poison / threads_total) * 100.0

    # Safe isolated token-bucket drain times
    r_bucket_peak = 1_500.0  # leaves 500 TPS safety buffer under 8,000 safe ceiling (75% DB util)
    t_drain_peak_s = b_dlq / r_bucket_peak  # 1,800 s = 30.0 min
    t_drain_peak_min = t_drain_peak_s / 60.0

    r_bucket_off = 5_500.0  # off-peak live 2,000 + 5,500 = 7,500 TPS (75% DB util)
    t_drain_off_s = b_dlq / r_bucket_off  # 490.91 s = 8.18 min
    t_drain_off_min = t_drain_off_s / 60.0

    # 7-day idempotency key storage estimate (average 50% of peak = 3,000 TPS * 7d * 32 B)
    avg_tps = r_live_peak * 0.5
    keys_7d = avg_tps * 86_400.0 * 7.0
    idemp_7d_gib = (keys_7d * 32.0) / (1024.0**3)

    return {
        "r_live_peak_tps": int(r_live_peak),
        "c_db_max_tps": int(c_db_max),
        "c_db_safe_tps": int(c_db_safe),
        "spare_safe_peak_tps": int(spare_safe_peak),
        "b_dlq_msgs": int(b_dlq),
        "n_poison_msgs": int(n_poison_msgs),
        "retry_amp": round(retry_amp, 4),
        "r_replay_eff_tps": int(r_replay_eff),
        "total_db_demand_tps": int(total_db_demand),
        "db_overload_pct": round(db_overload_pct, 2),
        "db_backlog_slope_tps": int(db_backlog_slope),
        "hol_delay_s": round(hol_delay_s, 1),
        "hol_slo_breach_x": round(hol_slo_breach_x, 1),
        "threads_poison": round(threads_poison, 1),
        "threads_norm": round(threads_norm, 1),
        "poison_pool_share_pct": round(poison_pool_share_pct, 2),
        "r_bucket_peak_tps": int(r_bucket_peak),
        "t_drain_peak_min": round(t_drain_peak_min, 2),
        "r_bucket_off_tps": int(r_bucket_off),
        "t_drain_off_s": round(t_drain_off_s, 1),
        "t_drain_off_min": round(t_drain_off_min, 2),
        "keys_7d_billions": round(keys_7d / 1e9, 3),
        "idemp_7d_gib": round(idemp_7d_gib, 2),
    }


def drill_5_stream_checkpoint_backpressure_rocksdb() -> dict:
    """Drill 5: Flink Aligned vs Unaligned Checkpoint under backpressure & RocksDB WA write stall."""
    parallelism = 64
    n_tm = 16
    slots_per_tm = parallelism // n_tm  # 4
    r_in_total = 320_000.0  # events/s
    r_in_sub = r_in_total / parallelism  # 5,000 events/s
    event_bytes = 512.0
    state_entry_bytes = 1024.0  # 1 KiB per device-ip state entry
    ckpt_interval_s = 60.0
    ckpt_timeout_s = 120.0

    # Unbounded state bloat (missing TTL)
    new_keys_day = 40_000_000.0
    daily_state_gib = (new_keys_day * state_entry_bytes) / (1024.0**3)  # 38.15 GiB/day
    state_14d_gib = daily_state_gib * 14.0  # 534.06 GiB
    state_14d_per_tm_gib = state_14d_gib / n_tm  # 33.38 GiB/TM

    # Aligned Checkpoint barrier alignment under backpressure
    # 3 buffered shuffle stages * 32 MiB/subtask = 96 MiB in-flight per subtask
    inflight_per_sub_mib = 96.0
    inflight_records_sub = (inflight_per_sub_mib * 1024.0 * 1024.0) / event_bytes  # 196,608
    inflight_records_total = inflight_records_sub * parallelism  # 12,582,912
    r_sink_bp_total = 200_000.0
    r_sink_bp_sub = r_sink_bp_total / parallelism  # 3,125 events/s
    r_skew_sub = 600.0  # hot skewed subtask under backpressure

    t_align_uniform_s = inflight_records_sub / r_sink_bp_sub  # 62.91 s
    t_align_skew_s = inflight_records_sub / r_skew_sub  # 327.68 s > 120 s timeout!

    # Replay cost if checkpoint fails for 3 hours before crash
    replay_3h_events = r_in_total * 3.0 * 3600.0  # 3.456B events

    # Unaligned Checkpoint snapshot overhead
    inflight_total_gib = (inflight_per_sub_mib * parallelism) / 1024.0  # 6.0 GiB
    # Incremental RocksDB delta per 60s (50% unique dirty ratio, 0.5x compression)
    dirty_updates_60s = r_in_total * ckpt_interval_s * 0.5
    sst_delta_gib = (dirty_updates_60s * state_entry_bytes * 0.5) / (1024.0**3)  # 4.58 GiB
    unaligned_total_gib = inflight_total_gib + sst_delta_gib  # 10.58 GiB
    unaligned_amp_x = unaligned_total_gib / sst_delta_gib
    upload_per_tm_mib = (unaligned_total_gib * 1024.0) / n_tm  # 677.0 MiB/TM
    s3_cap_tm_mib_s = 120.0
    t_unaligned_upload_s = upload_per_tm_mib / s3_cap_tm_mib_s  # 5.64 s

    # RocksDB Write Amplification & NVMe disk stall
    nvme_cap_mib_s = 500.0
    nvme_safe_mib_s = 350.0  # 70%
    updates_per_tm_s = slots_per_tm * r_in_sub  # 20,000 updates/s
    w_logical_steady_mib_s = (updates_per_tm_s * state_entry_bytes) / (1024.0**2)  # 19.53 MiB/s
    catchup_factor = 3.0
    w_logical_catchup_mib_s = w_logical_steady_mib_s * catchup_factor  # 58.59 MiB/s

    wa_bloated = 16.0  # L=4 bloated without TTL
    w_phys_bloated_steady = w_logical_steady_mib_s * wa_bloated  # 312.5 MiB/s
    w_phys_bloated_catchup = w_logical_catchup_mib_s * wa_bloated  # 937.5 MiB/s > 500 MiB/s!
    nvme_overload_pct = (w_phys_bloated_catchup / nvme_cap_mib_s) * 100.0

    wa_tuned = 7.0  # 7-day TTL compaction filter + tuned write_buffer (L=3)
    w_phys_tuned_steady = w_logical_steady_mib_s * wa_tuned  # 136.72 MiB/s
    w_phys_tuned_2x = (w_logical_steady_mib_s * 2.0) * wa_tuned  # 273.44 MiB/s < 350 MiB/s!
    nvme_tuned_2x_pct = (w_phys_tuned_2x / nvme_cap_mib_s) * 100.0

    return {
        "parallelism": parallelism,
        "n_tm": n_tm,
        "r_in_total": int(r_in_total),
        "daily_state_gib": round(daily_state_gib, 2),
        "state_14d_gib": round(state_14d_gib, 2),
        "state_14d_per_tm_gib": round(state_14d_per_tm_gib, 2),
        "inflight_records_sub": int(inflight_records_sub),
        "inflight_records_total": int(inflight_records_total),
        "t_align_uniform_s": round(t_align_uniform_s, 2),
        "t_align_skew_s": round(t_align_skew_s, 2),
        "replay_3h_billions": round(replay_3h_events / 1e9, 3),
        "inflight_total_gib": round(inflight_total_gib, 2),
        "sst_delta_gib": round(sst_delta_gib, 2),
        "unaligned_total_gib": round(unaligned_total_gib, 2),
        "unaligned_amp_x": round(unaligned_amp_x, 2),
        "upload_per_tm_mib": round(upload_per_tm_mib, 1),
        "t_unaligned_upload_s": round(t_unaligned_upload_s, 2),
        "w_logical_steady_mib_s": round(w_logical_steady_mib_s, 2),
        "w_logical_catchup_mib_s": round(w_logical_catchup_mib_s, 2),
        "w_phys_bloated_steady_mib_s": round(w_phys_bloated_steady, 2),
        "w_phys_bloated_catchup_mib_s": round(w_phys_bloated_catchup, 2),
        "nvme_overload_pct": round(nvme_overload_pct, 2),
        "w_phys_tuned_steady_mib_s": round(w_phys_tuned_steady, 2),
        "w_phys_tuned_2x_mib_s": round(w_phys_tuned_2x, 2),
        "nvme_tuned_2x_pct": round(nvme_tuned_2x_pct, 2),
    }


def compute_all() -> dict:
    return {
        "drill_1": drill_1_hotkey_stampede_singleflight(),
        "drill_2": drill_2_redis_slot_migration_bigkey(),
        "drill_3": drill_3_kafka_rebalance_storm(),
        "drill_4": drill_4_dlq_replay_secondary_outage(),
        "drill_5": drill_5_stream_checkpoint_backpressure_rocksdb(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DRILL-04 back-of-the-envelope arithmetic")
    ap.add_argument("--json", action="store_true", help="Print JSON output")
    args = ap.parse_args()
    data = compute_all()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    for k, v in data.items():
        print(f"=== {k} ===")
        print(json.dumps(v, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
