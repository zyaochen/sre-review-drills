#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-03 (Database HA, Online Migration & Cold PITR RTO).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def drill_1_replication_lag_failover() -> dict:
    """Drill 1: Semi-sync fallback, I/O receive lag (RPO) vs SQL apply lag (RTO), rescue cost."""
    w_tps = 6_400.0  # total DB write TPS
    order_share = 0.05  # 5% of writes are checkout orders
    order_tps = w_tps * order_share  # 320 orders/s
    avg_order_usd = 50.0
    gmv_per_sec_usd = order_tps * avg_order_usd  # $16,000/s
    gmv_per_min_usd = gmv_per_sec_usd * 60.0  # $960,000/min

    binlog_kib_per_tx = 4.0
    r_gen_mibs = (w_tps * binlog_kib_per_tx) / 1024.0  # 25.0 MiB/s

    # Semi-sync degraded to async for 120s when network throttled to 21.25 MiB/s
    t_deg_sec = 120.0
    r_net_eff_mibs = 21.25
    unshipped_mib = (r_gen_mibs - r_net_eff_mibs) * t_deg_sec  # 450.0 MiB
    t_io_lag_sec = unshipped_mib / r_gen_mibs  # 18.0 s (hard RPO gap)

    # Total replica lag observed via Seconds_Behind_Source = 96.0 s
    t_total_lag_sec = 96.0
    t_relay_backlog_sec = t_total_lag_sec - t_io_lag_sec  # 78.0 s safely on local NVMe
    relay_backlog_mib = t_relay_backlog_sec * r_gen_mibs  # 1,950.0 MiB

    # Data loss comparison: disciplined wait-for-relay vs reckless RESET REPLICA
    rpo_tx_disciplined = int(w_tps * t_io_lag_sec)  # 115,200
    rpo_orders_disciplined = int(order_tps * t_io_lag_sec)  # 5,760
    rpo_gmv_disciplined_usd = rpo_orders_disciplined * avg_order_usd  # $288,000

    rpo_tx_reckless = int(w_tps * t_total_lag_sec)  # 614,400
    rpo_orders_reckless = int(order_tps * t_total_lag_sec)  # 30,720
    rpo_gmv_reckless_usd = rpo_orders_reckless * avg_order_usd  # $1,536,000
    reckless_loss_multiplier = t_total_lag_sec / t_io_lag_sec  # 5.33x

    # RTO comparison for draining 1,950 MiB local relay log + 15s VIP/proxy switchover
    t_switch_sec = 15.0
    r_apply_single_mibs = 15.0
    r_apply_writeset_mibs = 65.0
    rto_single_sec = relay_backlog_mib / r_apply_single_mibs + t_switch_sec  # 145.0 s
    rto_writeset_sec = relay_backlog_mib / r_apply_writeset_mibs + t_switch_sec  # 45.0 s

    # Cost of waiting 30 min for AZ-A primary disk salvage
    slo_avail = 0.9995
    monthly_budget_min = 30.0 * 24.0 * 60.0 * (1.0 - slo_avail)  # 21.6 min
    t_salvage_min = 30.0
    salvage_budget_pct = (t_salvage_min / monthly_budget_min) * 100.0  # 138.89%
    salvage_blocked_gmv_usd = t_salvage_min * gmv_per_min_usd  # $28,800,000
    salvage_vs_rpo_ratio = salvage_blocked_gmv_usd / rpo_gmv_disciplined_usd  # 100.0x

    return {
        "w_tps": int(w_tps),
        "order_tps": int(order_tps),
        "r_gen_mibs": round(r_gen_mibs, 2),
        "gmv_per_min_usd": int(gmv_per_min_usd),
        "unshipped_mib": round(unshipped_mib, 1),
        "t_io_lag_sec": round(t_io_lag_sec, 1),
        "t_total_lag_sec": round(t_total_lag_sec, 1),
        "t_relay_backlog_sec": round(t_relay_backlog_sec, 1),
        "relay_backlog_mib": round(relay_backlog_mib, 1),
        "rpo_tx_disciplined": rpo_tx_disciplined,
        "rpo_orders_disciplined": rpo_orders_disciplined,
        "rpo_gmv_disciplined_usd": int(rpo_gmv_disciplined_usd),
        "rpo_tx_reckless": rpo_tx_reckless,
        "rpo_orders_reckless": rpo_orders_reckless,
        "rpo_gmv_reckless_usd": int(rpo_gmv_reckless_usd),
        "reckless_loss_multiplier": round(reckless_loss_multiplier, 2),
        "rto_single_sec": round(rto_single_sec, 1),
        "rto_writeset_sec": round(rto_writeset_sec, 1),
        "monthly_budget_min": round(monthly_budget_min, 2),
        "salvage_budget_pct": round(salvage_budget_pct, 2),
        "salvage_blocked_gmv_usd": int(salvage_blocked_gmv_usd),
        "salvage_vs_rpo_ratio": round(salvage_vs_rpo_ratio, 1),
    }


def drill_2_online_ddl_mdl_avalanche() -> dict:
    """Drill 2: 1.2B-row online DDL MDL queue cliff, replica apply bottleneck, cut-over burst."""
    q_total = 12_000.0
    orders_share = 0.80
    q_orders_peak = q_total * orders_share  # 9,600 QPS
    q_orders_offpeak = 2_000.0
    normal_lat_sec = 0.004  # 4 ms
    pool_max = 1_200.0  # 40 pods * 30 conns

    # Normal in-flight connections via Little's Law
    inflight_normal = q_total * normal_lat_sec  # 48.0
    pool_util_normal_pct = (inflight_normal / pool_max) * 100.0  # 4.0%

    # Time to exhaust entire connection pool once Exclusive MDL blocks incoming orders traffic
    t_pool_exhaust_sec = pool_max / q_orders_peak  # 0.125 s (125 ms)
    t_pool_exhaust_ms = t_pool_exhaust_sec * 1000.0

    # Shadow table (gh-ost) copy math
    table_gib = 960.0
    table_mib = table_gib * 1024.0  # 983,040 MiB
    write_amp = 3.0  # InnoDB pages + redo/undo + doublewrite + binlog
    primary_io_cap_mibs = 600.0
    primary_prod_io_mibs = 120.0
    primary_spare_phys_mibs = primary_io_cap_mibs - primary_prod_io_mibs  # 480 MiB/s
    primary_max_logical_mibs = primary_spare_phys_mibs / write_amp  # 160.0 MiB/s

    # Replica apply headroom is the real bottleneck
    replica_apply_cap_mibs = 60.0  # logical MiB/s
    prod_write_logical_mibs = 25.0
    replica_spare_logical_mibs = replica_apply_cap_mibs - prod_write_logical_mibs  # 35.0 MiB/s

    # Unthrottled copy at 100 MiB/s logical -> total primary binlog = 125 MiB/s vs replica cap 60 MiB/s
    # Wall-clock Seconds_Behind_Source grows at (125 - 60) / 125 = 0.52 s/s (causality requires <= 1.0 s/s)
    r_unthrottled_mibs = 100.0
    r_total_gen_unthrottled_mibs = prod_write_logical_mibs + r_unthrottled_mibs  # 125.0 MiB/s
    backlog_growth_mibs = r_total_gen_unthrottled_mibs - replica_apply_cap_mibs  # 65.0 MiB/s
    lag_growth_sec_per_sec = backlog_growth_mibs / r_total_gen_unthrottled_mibs  # 0.52 s/s
    lag_added_per_10min_min = (lag_growth_sec_per_sec * 600.0) / 60.0  # 5.2 min
    backlog_10min_gib = (backlog_growth_mibs * 600.0) / 1024.0  # 38.09 GiB
    drain_time_after_10min_min = ((backlog_growth_mibs * 600.0) / replica_spare_logical_mibs) / 60.0  # 18.57 min

    # Safe throttled copy at 80% of replica spare headroom = 28.0 MiB/s logical
    r_safe_logical_mibs = replica_spare_logical_mibs * 0.80  # 28.0 MiB/s
    r_safe_phys_mibs = r_safe_logical_mibs * write_amp  # 84.0 MiB/s
    primary_total_io_pct = ((primary_prod_io_mibs + r_safe_phys_mibs) / primary_io_cap_mibs) * 100.0  # 34.0%
    t_copy_sec = table_mib / r_safe_logical_mibs  # 35,108.57 s
    t_copy_hours = t_copy_sec / 3600.0  # 9.75 h

    # Cut-over burst queueing (t_cut = 0.25 s atomic RENAME pause)
    t_cut_sec = 0.25
    queued_peak = q_orders_peak * t_cut_sec  # 2,400 (200% of pool!)
    queued_peak_pct = (queued_peak / pool_max) * 100.0
    queued_offpeak = q_orders_offpeak * t_cut_sec  # 500 (41.67% of pool)
    queued_offpeak_pct = (queued_offpeak / pool_max) * 100.0

    return {
        "q_total": int(q_total),
        "q_orders_peak": int(q_orders_peak),
        "q_orders_offpeak": int(q_orders_offpeak),
        "pool_max": int(pool_max),
        "inflight_normal": round(inflight_normal, 1),
        "pool_util_normal_pct": round(pool_util_normal_pct, 2),
        "t_pool_exhaust_ms": round(t_pool_exhaust_ms, 1),
        "table_mib": int(table_mib),
        "primary_max_logical_mibs": round(primary_max_logical_mibs, 1),
        "replica_spare_logical_mibs": round(replica_spare_logical_mibs, 1),
        "backlog_growth_mibs": round(backlog_growth_mibs, 1),
        "lag_growth_sec_per_sec": round(lag_growth_sec_per_sec, 2),
        "lag_added_per_10min_min": round(lag_added_per_10min_min, 2),
        "backlog_10min_gib": round(backlog_10min_gib, 2),
        "drain_time_after_10min_min": round(drain_time_after_10min_min, 2),
        "r_safe_logical_mibs": round(r_safe_logical_mibs, 1),
        "r_safe_phys_mibs": round(r_safe_phys_mibs, 1),
        "primary_total_io_pct": round(primary_total_io_pct, 2),
        "t_copy_sec": round(t_copy_sec, 1),
        "t_copy_hours": round(t_copy_hours, 2),
        "queued_peak": int(queued_peak),
        "queued_peak_pct": round(queued_peak_pct, 2),
        "queued_offpeak": int(queued_offpeak),
        "queued_offpeak_pct": round(queued_offpeak_pct, 2),
    }


def drill_3_dual_write_silent_drift() -> dict:
    """Drill 3: Dual-write partial-failure drift, batch scan false-positive math, fencing & reverse CDC."""
    w_tps = 8_000.0
    writes_per_day = w_tps * 86_400.0  # 691,200,000
    p_err = 5e-5  # 0.005% partial failure / out-of-order race rate
    drift_per_day = writes_per_day * p_err  # 34,560 rows/day
    migration_days = 14
    drift_14d = drift_per_day * migration_days  # 483,840 rows

    # Single-shard 90s partial outage on 1 of 8 shards
    n_shards = 8
    shard_tps = w_tps / n_shards  # 1,000 TPS
    t_blip_sec = 90.0
    blip_drift_rows = shard_tps * t_blip_sec  # 90,000 rows

    # Offline batch checksum scan vs live mutation rate
    db_tib = 4.0
    db_mib = db_tib * 1024.0 * 1024.0  # 4,194,304 MiB
    scan_rate_mibs = 400.0  # 50 MiB/s * 8 shards
    t_scan_sec = db_mib / scan_rate_mibs  # 10,485.76 s
    t_scan_hours = t_scan_sec / 3600.0  # 2.91 h
    mutations_during_scan = w_tps * t_scan_sec  # 83,886,080

    # Naive unsnapshotted chunk diff false-positive probability on hot chunks
    # 2,000 active hot chunks sharing 8,000 TPS => 4 writes/s per chunk, 2s compare window
    chunk_rate = 4.0
    chunk_window_sec = 2.0
    p_chunk_false_pos_pct = (1.0 - math.exp(-chunk_rate * chunk_window_sec)) * 100.0  # 99.97%

    # Zombie app pods writing to old DB during cutover without DB-side fencing
    total_pods = 200
    zombie_pods = 2
    zombie_delay_sec = 30.0
    tps_per_pod = w_tps / total_pods  # 40 TPS/pod
    zombie_writes = zombie_pods * tps_per_pod * zombie_delay_sec  # 2,400 lost writes

    # Reverse CDC (New 8 Shards -> Old DB) bandwidth for RPO=0 rollback
    event_kib = 2.0
    reverse_cdc_mibs = (w_tps * event_kib) / 1024.0  # 15.625 MiB/s
    reverse_cdc_mbps = (w_tps * event_kib * 1024.0 * 8.0) / 1e6  # 131.072 Mbps

    return {
        "w_tps": int(w_tps),
        "writes_per_day": int(writes_per_day),
        "p_err": p_err,
        "drift_per_day": int(drift_per_day),
        "drift_14d": int(drift_14d),
        "blip_drift_rows": int(blip_drift_rows),
        "t_scan_sec": round(t_scan_sec, 2),
        "t_scan_hours": round(t_scan_hours, 2),
        "mutations_during_scan": int(round(mutations_during_scan)),
        "p_chunk_false_pos_pct": round(p_chunk_false_pos_pct, 2),
        "zombie_writes": int(zombie_writes),
        "reverse_cdc_mibs": round(reverse_cdc_mibs, 3),
        "reverse_cdc_mbps": round(reverse_cdc_mbps, 2),
    }


def drill_4_raft_slow_disk_jitter() -> dict:
    """Drill 4: 5-node Raft quorum fail-slow disk, Pre-Vote unavailability vs order statistics."""
    n_nodes = 5
    quorum = n_nodes // 2 + 1  # 3
    heartbeat_ms = 100.0
    election_timeout_ms = 1_000.0
    fsync_healthy_p99_ms = 8.0
    fsync_slow_p99_ms = 1_400.0

    # Without Pre-Vote: N5 stalls > 1,000 ms at 12 times/min, each forced election blacks out 1.8 s
    stalls_per_min = 12.0
    blackout_per_election_sec = 1.8
    unavail_sec_per_min = stalls_per_min * blackout_per_election_sec  # 21.6 s/min
    unavail_pct = (unavail_sec_per_min / 60.0) * 100.0  # 36.0%
    avail_pct = 100.0 - unavail_pct  # 64.0%

    # 99.99% monthly error budget (4.32 min) burn time
    monthly_budget_min = 30.0 * 24.0 * 60.0 * 0.0001  # 4.32 min
    budget_wipeout_min = monthly_budget_min / (unavail_pct / 100.0)  # 12.0 min

    # Order statistics with Pre-Vote enabled:
    # Leader slow (p_slow = 2% at 400 ms) vs Follower N5 100% slow while N2,N3,N4 have p_norm = 0.5% slow
    p_leader_slow_pct = 2.0
    p_healthy_tail = 0.005
    # Commit needs Leader + 2 of 4 followers. If N5 is always slow, commit is slow only if >=2 of {N2,N3,N4} are slow.
    p_quorum_slow_with_prevote = (
        math.comb(3, 2) * (p_healthy_tail**2) * (1.0 - p_healthy_tail)
        + math.comb(3, 3) * (p_healthy_tail**3)
    )
    p_quorum_slow_with_prevote_pct = p_quorum_slow_with_prevote * 100.0  # 0.007475%

    # Tuning margin & naive 10s election timeout RTO penalty
    healthy_margin_ratio = election_timeout_ms / fsync_healthy_p99_ms  # 125.0x
    naive_timeout_ms = 10_000.0
    naive_rto_worst_sec = (naive_timeout_ms * 2.0) / 1000.0  # 20.0 s

    return {
        "n_nodes": n_nodes,
        "quorum": quorum,
        "heartbeat_ms": int(heartbeat_ms),
        "election_timeout_ms": int(election_timeout_ms),
        "fsync_healthy_p99_ms": int(fsync_healthy_p99_ms),
        "fsync_slow_p99_ms": int(fsync_slow_p99_ms),
        "unavail_sec_per_min": round(unavail_sec_per_min, 1),
        "unavail_pct": round(unavail_pct, 2),
        "avail_pct": round(avail_pct, 2),
        "monthly_budget_min": round(monthly_budget_min, 2),
        "budget_wipeout_min": round(budget_wipeout_min, 2),
        "p_leader_slow_pct": p_leader_slow_pct,
        "p_quorum_slow_with_prevote_pct": round(p_quorum_slow_with_prevote_pct, 6),
        "healthy_margin_ratio": round(healthy_margin_ratio, 1),
        "naive_rto_worst_sec": round(naive_rto_worst_sec, 1),
    }


def drill_5_cold_pitr_rto_compression() -> dict:
    """Drill 5: Accidental DROP SCHEMA recovery — cold S3 PITR wall vs delayed standby vs CoW snapshots."""
    db_gib = 6_144.0  # 6.0 TiB raw
    db_mib = db_gib * 1024.0  # 6,291,456 MiB
    comp_ratio = 2.5
    compressed_gib = db_gib / comp_ratio  # 2,457.6 GiB

    wal_gen_mibs = 60.0  # 210.94 GiB/h (216,000 MiB/h / 1024)
    hours_since_base = 14.0
    wal_14h_sec = hours_since_base * 3600.0  # 50,400 s
    wal_14h_mib = wal_14h_sec * wal_gen_mibs  # 3,024,000 MiB
    wal_14h_gib = wal_14h_mib / 1024.0  # 2,953.125 GiB
    wal_14h_segments = int(wal_14h_mib / 16.0)  # 189,000 16-MiB segments

    rto_target_min = 30.0

    # Baseline naive single-stream cold PITR
    r_base_single_mibs = 150.0
    r_wal_single_mibs = 80.0
    t_base_single_h = (db_mib / r_base_single_mibs) / 3600.0  # 11.65 h
    t_wal_single_h = (wal_14h_mib / r_wal_single_mibs) / 3600.0  # 10.50 h
    t_total_single_h = t_base_single_h + t_wal_single_h  # 22.15 h
    naive_over_target_ratio = (t_total_single_h * 60.0) / rto_target_min  # 44.30x

    # Optimized parallel restore (16 workers, 1600 MiB/s raw) + async WAL prefetch (220 MiB/s replay cap)
    r_base_par_mibs = 1_600.0
    r_wal_opt_mibs = 220.0
    t_base_par_min = (db_mib / r_base_par_mibs) / 60.0  # 65.54 min
    t_wal_opt_min = (wal_14h_mib / r_wal_opt_mibs) / 60.0  # 229.09 min
    t_total_par_min = t_base_par_min + t_wal_opt_min  # 294.63 min
    t_total_par_h = t_total_par_min / 60.0  # 4.91 h
    par_over_target_ratio = t_total_par_min / rto_target_min  # 9.82x

    # Delayed standby RTO math: reserve 5 min ops/switchover -> 25 min (1,500 s) replay budget
    ops_overhead_min = 5.0
    replay_budget_sec = (rto_target_min - ops_overhead_min) * 60.0  # 1,500 s
    speedup_ratio = r_wal_opt_mibs / wal_gen_mibs  # 3.6667x
    d_max_sec = replay_budget_sec * speedup_ratio  # 5,500 s
    d_max_min = d_max_sec / 60.0  # 91.67 min

    # Configured 90-min delayed standby
    d_cfg_min = 90.0
    d_cfg_wal_gib = (d_cfg_min * 60.0 * wal_gen_mibs) / 1024.0  # 316.406 GiB
    t_replay_90m_min = ((d_cfg_min * 60.0 * wal_gen_mibs) / r_wal_opt_mibs) / 60.0  # 24.55 min
    rto_delayed_90m_min = t_replay_90m_min + ops_overhead_min  # 29.55 min

    # Hourly CoW storage snapshot (mount 2 min + max 60 min WAL replay + 5 min ops)
    t_mount_min = 2.0
    wal_1h_gib = (3600.0 * wal_gen_mibs) / 1024.0  # 210.9375 GiB
    t_replay_1h_min = ((3600.0 * wal_gen_mibs) / r_wal_opt_mibs) / 60.0  # 16.36 min
    rto_cow_1h_min = t_mount_min + t_replay_1h_min + ops_overhead_min  # 23.36 min

    return {
        "db_gib": int(db_gib),
        "compressed_gib": round(compressed_gib, 1),
        "wal_gen_mibs": int(wal_gen_mibs),
        "wal_14h_gib": round(wal_14h_gib, 3),
        "wal_14h_segments": wal_14h_segments,
        "t_base_single_h": round(t_base_single_h, 2),
        "t_wal_single_h": round(t_wal_single_h, 2),
        "t_total_single_h": round(t_total_single_h, 2),
        "naive_over_target_ratio": round(naive_over_target_ratio, 2),
        "t_base_par_min": round(t_base_par_min, 2),
        "t_wal_opt_min": round(t_wal_opt_min, 2),
        "t_total_par_min": round(t_total_par_min, 2),
        "t_total_par_h": round(t_total_par_h, 2),
        "par_over_target_ratio": round(par_over_target_ratio, 2),
        "speedup_ratio": round(speedup_ratio, 4),
        "d_max_min": round(d_max_min, 2),
        "d_cfg_wal_gib": round(d_cfg_wal_gib, 3),
        "t_replay_90m_min": round(t_replay_90m_min, 2),
        "rto_delayed_90m_min": round(rto_delayed_90m_min, 2),
        "wal_1h_gib": round(wal_1h_gib, 3),
        "t_replay_1h_min": round(t_replay_1h_min, 2),
        "rto_cow_1h_min": round(rto_cow_1h_min, 2),
    }


def compute_all() -> dict:
    return {
        "drill_1": drill_1_replication_lag_failover(),
        "drill_2": drill_2_online_ddl_mdl_avalanche(),
        "drill_3": drill_3_dual_write_silent_drift(),
        "drill_4": drill_4_raft_slow_disk_jitter(),
        "drill_5": drill_5_cold_pitr_rto_compression(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DRILL-03 back-of-the-envelope arithmetic")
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
