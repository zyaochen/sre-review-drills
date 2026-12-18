#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-06 (Runtime, Kernel Colocation & Graceful Shutdown).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def drill_1_gc_probe_cascade() -> dict:
    """Drill 1: JVM/Go GC STW pause triggering L7 health-check cascade & panic threshold math."""
    n_pods = 20
    q0 = 24_000.0  # total peak RPS
    c_safe = 1_800.0  # per-pod safe RPS (80% CPU redline)
    c_sat = 2_250.0  # per-pod physical saturation RPS (100% CPU)
    alloc_kib = 180.0  # allocation per request (KiB)
    young_mib = 6_144.0  # effective young gen size (MiB, 6 GiB)

    # Probe windows
    bad_interval = 2.0
    bad_timeout = 0.5
    bad_threshold = 2
    bad_probe_window_s = (bad_threshold - 1) * bad_interval + bad_timeout  # 2.5s
    stw_pause_s = 3.2  # Full GC / Humongous promotion failure pause

    safe_interval = 5.0
    safe_timeout = 2.0
    safe_threshold = 3
    safe_probe_window_s = (safe_threshold - 1) * safe_interval + safe_timeout  # 12.0s

    def state_at_ejected(k: int) -> dict:
        alive = n_pods - k
        q_pod = q0 / alive
        alloc_mib_s = (q_pod * alloc_kib) / 1024.0
        ygc_period_s = young_mib / alloc_mib_s
        util_safe_pct = (q_pod / c_safe) * 100.0
        util_sat_pct = (q_pod / c_sat) * 100.0
        return {
            "ejected": k,
            "alive": alive,
            "q_pod_rps": round(q_pod, 1),
            "alloc_mib_s": round(alloc_mib_s, 1),
            "ygc_period_s": round(ygc_period_s, 2),
            "util_safe_pct": round(util_safe_pct, 2),
            "util_sat_pct": round(util_sat_pct, 2),
        }

    cascade = {
        "k0_healthy": state_at_ejected(0),
        "k4_initial_wave": state_at_ejected(4),
        "k7_cross_safe": state_at_ejected(7),
        "k10_collapse": state_at_ejected(10),
    }

    # Anti-cascade minimum healthy pods (Envoy Panic Threshold)
    n_min_sat = math.ceil(q0 / c_sat)  # 11 pods (55%)
    n_min_safe = math.ceil(q0 / c_safe)  # 14 pods (70%)
    panic_sat_pct = (n_min_sat / n_pods) * 100.0
    panic_safe_pct = (n_min_safe / n_pods) * 100.0

    # Generational ZGC trade-off (15% CPU overhead -> 0.85x safe RPS, <1ms STW)
    zgc_c_safe = c_safe * 0.85  # 1,530 RPS
    zgc_total_safe = zgc_c_safe * n_pods  # 30,600 RPS
    zgc_min_pods = math.ceil(q0 / zgc_c_safe)  # 16 pods

    # Go GOMEMLIMIT & GOGC comparison
    go_live_gib = 2.4
    go_limit_gib = 6.4  # soft limit inside 8 GiB container
    go_alloc_mib_s = 320.0
    # GOGC=100 -> target heap = 4.8 GiB, new alloc space = 2.4 GiB = 2457.6 MiB
    go_cycle_100_s = (go_live_gib * 1024.0) / go_alloc_mib_s  # 7.68s
    # GOGC=200 capped by GOMEMLIMIT=6.4 GiB -> new alloc space = 4.0 GiB = 4096.0 MiB
    go_cycle_200_s = ((go_limit_gib - go_live_gib) * 1024.0) / go_alloc_mib_s  # 12.80s
    go_gc_freq_reduction_pct = (1.0 - go_cycle_100_s / go_cycle_200_s) * 100.0  # 40.0%

    return {
        "n_pods": n_pods,
        "q0_rps": int(q0),
        "c_safe_rps": int(c_safe),
        "c_sat_rps": int(c_sat),
        "stw_pause_s": stw_pause_s,
        "bad_probe_window_s": bad_probe_window_s,
        "safe_probe_window_s": safe_probe_window_s,
        "cascade": cascade,
        "n_min_sat": n_min_sat,
        "panic_sat_pct": round(panic_sat_pct, 2),
        "n_min_safe": n_min_safe,
        "panic_safe_pct": round(panic_safe_pct, 2),
        "zgc_c_safe_rps": round(zgc_c_safe, 1),
        "zgc_total_safe_rps": round(zgc_total_safe, 1),
        "zgc_min_pods": zgc_min_pods,
        "go_cycle_gogc100_s": round(go_cycle_100_s, 2),
        "go_cycle_gomemlimit_s": round(go_cycle_200_s, 2),
        "go_gc_freq_reduction_pct": round(go_gc_freq_reduction_pct, 2),
    }


def drill_2_http2_hol_sharding() -> dict:
    """Drill 2: HTTP/2 single-connection TCP HOL blocking, stream exhaustion & connection sharding."""
    q_cli = 2_000.0  # client RPS to upstream VIP
    s_ms = 15.0  # backend service time
    rtt_ms = 20.0  # cross-DC RTT
    l0_ms = rtt_ms + s_ms  # 35.0 ms normal latency
    resp_kib = 32.0
    mss_bytes = 1_460.0
    pkts_per_req = math.ceil((resp_kib * 1024.0) / mss_bytes)  # 23 segments
    max_streams = 100
    wait_timeout_ms = 500.0

    # Normal steady-state streams on 1 connection
    n_streams_normal = q_cli * (l0_ms / 1000.0)  # 70.0
    req_bw_mbps = (q_cli * resp_kib * 1024.0 * 8.0) / 1e6  # 524.288 Mbps
    pkt_rate_single = q_cli * pkts_per_req  # 46,000 pkt/s

    # Mathis TCP throughput ceiling (CUBIC/Reno reference)
    def mathis_mbps(loss: float) -> float:
        return (1.22 * mss_bytes * 8.0) / ((rtt_ms / 1000.0) * math.sqrt(loss)) / 1e6

    mathis_p05_mbps = mathis_mbps(0.005)  # 0.5% loss -> 10.08 Mbps
    mathis_p005_mbps = mathis_mbps(0.0005)  # 0.05% loss -> 31.86 Mbps
    mathis_p005_rps = (mathis_p005_mbps * 1e6) / (resp_kib * 1024.0 * 8.0)

    # BBR / recovery-only HOL model under p = 0.1% (0.001) mild packet loss
    p_loss = 0.001
    # Expected TCP reassembly stall per loss event: 90% fast retransmit (1 RTT=20ms) + 10% RTO (200ms)
    e_stall_ms = 0.90 * rtt_ms + 0.10 * 200.0  # 38.0 ms

    # Single connection: packets in flight during one L0 cycle (35ms)
    pkts_in_cycle_single = n_streams_normal * pkts_per_req  # 1,610 pkts
    p_conn_stall_single = 1.0 - (1.0 - p_loss) ** pkts_in_cycle_single  # 80.03%
    l_hol_single_ms = l0_ms + p_conn_stall_single * e_stall_ms  # 65.41 ms
    streams_needed_single = q_cli * (l_hol_single_ms / 1000.0)  # 130.82 > 100
    cap_rps_single = max_streams / (l_hol_single_ms / 1000.0)  # 1,528.8 RPS
    backlog_per_sec_single = q_cli - cap_rps_single  # 471.2 req/s

    # Connection sharding: M = 16 parallel HTTP/2 connections
    m_shards = 16
    q_per_shard = q_cli / m_shards  # 125 RPS
    n_streams_shard_normal = q_per_shard * (l0_ms / 1000.0)  # 4.375
    pkts_in_cycle_shard = n_streams_shard_normal * pkts_per_req  # 100.625
    p_conn_stall_shard = 1.0 - (1.0 - p_loss) ** pkts_in_cycle_shard  # 9.58%
    l_hol_shard_ms = l0_ms + p_conn_stall_shard * e_stall_ms  # 38.64 ms
    streams_needed_shard = q_per_shard * (l_hol_shard_ms / 1000.0)  # 4.83 << 100
    total_stream_slots_shard = m_shards * max_streams  # 1,600
    mathis_16_p005_mbps = m_shards * mathis_p005_mbps  # 509.81 Mbps

    # HTTP/3 (QUIC) per-stream independent retransmission (no cross-stream HOL)
    p_req_loss_quic = 1.0 - (1.0 - p_loss) ** pkts_per_req  # 2.27%
    l_quic_ms = l0_ms + p_req_loss_quic * e_stall_ms  # 35.86 ms

    return {
        "q_cli_rps": int(q_cli),
        "l0_ms": l0_ms,
        "pkts_per_req": pkts_per_req,
        "n_streams_normal": round(n_streams_normal, 2),
        "req_bw_mbps": round(req_bw_mbps, 2),
        "pkt_rate_single": int(pkt_rate_single),
        "mathis_p05_mbps": round(mathis_p05_mbps, 2),
        "mathis_p005_mbps": round(mathis_p005_mbps, 2),
        "mathis_p005_rps": round(mathis_p005_rps, 1),
        "p_loss_mild": p_loss,
        "e_stall_ms": round(e_stall_ms, 2),
        "pkts_in_cycle_single": int(pkts_in_cycle_single),
        "p_conn_stall_single_pct": round(p_conn_stall_single * 100.0, 2),
        "l_hol_single_ms": round(l_hol_single_ms, 2),
        "streams_needed_single": round(streams_needed_single, 2),
        "cap_rps_single": round(cap_rps_single, 1),
        "backlog_per_sec_single": round(backlog_per_sec_single, 1),
        "wait_timeout_ms": wait_timeout_ms,
        "m_shards": m_shards,
        "q_per_shard_rps": round(q_per_shard, 1),
        "p_conn_stall_shard_pct": round(p_conn_stall_shard * 100.0, 2),
        "l_hol_shard_ms": round(l_hol_shard_ms, 2),
        "streams_needed_shard": round(streams_needed_shard, 2),
        "total_stream_slots_shard": total_stream_slots_shard,
        "mathis_16_p005_mbps": round(mathis_16_p005_mbps, 2),
        "p_req_loss_quic_pct": round(p_req_loss_quic * 100.0, 2),
        "l_quic_ms": round(l_quic_ms, 2),
    }


def drill_3_cgroup_cpu_throttling() -> dict:
    """Drill 3: cgroups v2 CFS quota throttling under multi-threaded micro-bursts & PSI."""
    period_ms = 100.0
    quota_ms = 200.0  # limits.cpu = 2
    threads = 16  # unaligned runtime worker threads on 64-core host

    # Single-period burn and freeze
    burn_ms = quota_ms / threads  # 12.5 ms
    freeze_ms = period_ms - burn_ms  # 87.5 ms

    def wall_time_ms(cpu_work_ms: float, period: float, quota: float, burst: float = 0.0) -> dict:
        pure_wall = cpu_work_ms / threads
        first_budget = quota + burst
        if cpu_work_ms <= first_budget:
            return {
                "cpu_work_ms": cpu_work_ms,
                "pure_wall_ms": round(pure_wall, 2),
                "total_wall_ms": round(pure_wall, 2),
                "periods_crossed": 1,
                "freezes": 0,
                "amp_ratio": 1.0,
            }
        rem = cpu_work_ms - first_budget
        # Full extra periods needed for remainder
        extra_full = int(rem // quota)
        tail_cpu = rem - extra_full * quota
        if tail_cpu == 0:
            # Finished right at the end of the last full quota
            total_wall = period + (extra_full - 1) * period + (quota / threads)
            freezes = extra_full
            periods = 1 + extra_full
        else:
            total_wall = period + extra_full * period + (tail_cpu / threads)
            freezes = 1 + extra_full
            periods = 2 + extra_full
        return {
            "cpu_work_ms": cpu_work_ms,
            "pure_wall_ms": round(pure_wall, 2),
            "total_wall_ms": round(total_wall, 2),
            "periods_crossed": periods,
            "freezes": freezes,
            "amp_ratio": round(total_wall / pure_wall, 2),
        }

    # Burst A: 300ms CPU work (2 bursts/sec -> 0.60 core avg = 30% of 2-core limit)
    task_300_default = wall_time_ms(300.0, 100.0, 200.0, burst=0.0)
    # Burst B: 450ms CPU work
    task_450_default = wall_time_ms(450.0, 100.0, 200.0, burst=0.0)
    avg_util_pct = (2.0 * 300.0 / 1000.0) / 2.0 * 100.0  # 30.0%

    # Mitigation A: cpu.max.burst = 200ms (Linux 5.14+)
    task_300_burst = wall_time_ms(300.0, 100.0, 200.0, burst=200.0)
    burst_latency_drop_pct = (
        1.0 - task_300_burst["total_wall_ms"] / task_300_default["total_wall_ms"]
    ) * 100.0

    # Mitigation B: shrink period to 20ms (quota=40ms) -> worse for 300ms heavy burst
    task_300_short_period = wall_time_ms(300.0, 20.0, 40.0, burst=0.0)
    short_period_burn_ms = 40.0 / threads  # 2.5 ms
    short_period_freeze_ms = 20.0 - short_period_burn_ms  # 17.5 ms

    # Mitigation C: align threads to 4 (GOMAXPROCS=4) with burst=200ms vs no burst
    burn_4t_ms = quota_ms / 4.0  # 50.0 ms
    freeze_4t_ms = period_ms - burn_4t_ms  # 50.0 ms
    # 300ms work on 4 threads without burst: 50ms burn + 50ms freeze + 25ms tail = 125ms
    wall_300_4t_noburst = 100.0 + (100.0 / 4.0)  # 125.0 ms

    return {
        "period_ms": period_ms,
        "quota_ms": quota_ms,
        "threads": threads,
        "burn_ms": round(burn_ms, 2),
        "freeze_ms": round(freeze_ms, 2),
        "avg_util_pct": round(avg_util_pct, 2),
        "task_300_default": task_300_default,
        "task_450_default": task_450_default,
        "task_300_burst_200ms": task_300_burst,
        "burst_latency_drop_pct": round(burst_latency_drop_pct, 2),
        "task_300_short_period_20ms": task_300_short_period,
        "short_period_burn_ms": round(short_period_burn_ms, 2),
        "short_period_freeze_ms": round(short_period_freeze_ms, 2),
        "burn_4t_ms": round(burn_4t_ms, 2),
        "freeze_4t_ms": round(freeze_4t_ms, 2),
        "wall_300_4t_noburst_ms": round(wall_300_4t_noburst, 2),
    }


def drill_4_colocation_dirty_oom() -> dict:
    """Drill 4: Colocation dirty-page wall, Direct Reclaim thrashing & online OOM eviction."""
    ram_gib = 256.0
    nvme_bw_mib_s = 1_200.0
    batch_write_mib_s = 3_200.0
    dirty_bg_ratio = 0.10
    dirty_ratio = 0.20

    dirty_bg_gib = ram_gib * dirty_bg_ratio  # 25.6 GiB
    dirty_wall_gib = ram_gib * dirty_ratio  # 51.2 GiB
    dirty_bg_mib = dirty_bg_gib * 1024.0  # 26,214.4 MiB
    dirty_wall_mib = dirty_wall_gib * 1024.0  # 52,428.8 MiB

    # Time to hit background ratio (almost no writeback yet)
    t_bg_s = dirty_bg_mib / batch_write_mib_s  # 8.19s
    # Net accumulation rate once writeback runs at full NVMe speed
    net_accum_mib_s = batch_write_mib_s - nvme_bw_mib_s  # 2,000 MiB/s
    t_bg_to_wall_s = (dirty_wall_mib - dirty_bg_mib) / net_accum_mib_s  # 13.11s
    t_hit_wall_total_s = t_bg_s + t_bg_to_wall_s  # 21.30s
    # Time to flush full 51.2 GiB dirty wall even after killing batch job
    t_flush_wall_s = dirty_wall_mib / nvme_bw_mib_s  # 43.69s

    # Memory accounting leading to Direct Reclaim / Eviction
    online_mem_gib = 120.0  # 96 GiB anon + 24 GiB hot file cache across 4 pods
    batch_anon_gib = 80.0
    sys_reserved_gib = 6.0
    total_claimed_gib = online_mem_gib + batch_anon_gib + dirty_wall_gib + sys_reserved_gib  # 257.2 GiB

    # Major page fault penalty when NVMe queue is saturated by dirty writeback
    nvme_read_normal_ms = 0.15
    nvme_read_saturated_ms = 45.0
    major_faults_per_req = 3
    refault_penalty_ms = major_faults_per_req * nvme_read_saturated_ms  # 135.0 ms

    # Mitigated parameters: vm.dirty_bytes = 2 GiB, io.max wbps = 400 MiB/s, memory.low = 120 GiB
    dirty_bytes_cap_mib = 2_048.0  # 2 GiB
    t_flush_capped_s = dirty_bytes_cap_mib / nvme_bw_mib_s  # 1.71s
    flush_reduction_pct = (1.0 - t_flush_capped_s / t_flush_wall_s) * 100.0  # 96.09%
    batch_io_cap_mib_s = 400.0
    online_io_headroom_mib_s = nvme_bw_mib_s - batch_io_cap_mib_s  # 800 MiB/s
    online_io_headroom_pct = (online_io_headroom_mib_s / nvme_bw_mib_s) * 100.0  # 66.67%
    batch_mem_high_gib = 96.0
    node_mem_buffer_gib = ram_gib - online_mem_gib - batch_mem_high_gib - sys_reserved_gib  # 34.0 GiB

    return {
        "ram_gib": ram_gib,
        "nvme_bw_mib_s": nvme_bw_mib_s,
        "batch_write_mib_s": batch_write_mib_s,
        "dirty_bg_gib": round(dirty_bg_gib, 1),
        "dirty_wall_gib": round(dirty_wall_gib, 1),
        "t_bg_s": round(t_bg_s, 2),
        "net_accum_mib_s": net_accum_mib_s,
        "t_bg_to_wall_s": round(t_bg_to_wall_s, 2),
        "t_hit_wall_total_s": round(t_hit_wall_total_s, 2),
        "t_flush_wall_s": round(t_flush_wall_s, 2),
        "total_claimed_gib": round(total_claimed_gib, 1),
        "nvme_read_normal_ms": nvme_read_normal_ms,
        "nvme_read_saturated_ms": nvme_read_saturated_ms,
        "refault_penalty_ms": round(refault_penalty_ms, 1),
        "dirty_bytes_cap_mib": int(dirty_bytes_cap_mib),
        "t_flush_capped_s": round(t_flush_capped_s, 2),
        "flush_reduction_pct": round(flush_reduction_pct, 2),
        "batch_io_cap_mib_s": batch_io_cap_mib_s,
        "online_io_headroom_mib_s": online_io_headroom_mib_s,
        "online_io_headroom_pct": round(online_io_headroom_pct, 2),
        "batch_mem_high_gib": batch_mem_high_gib,
        "node_mem_buffer_gib": round(node_mem_buffer_gib, 1),
    }


def drill_5_k8s_graceful_shutdown() -> dict:
    """Drill 5: K8s rolling update 502 spikes from EndpointSlice propagation race & drain budget."""
    n_pods = 60
    q0 = 30_000.0
    q_pod = q0 / n_pods  # 500 RPS
    wave_size = 6  # maxUnavailable=10%
    n_waves = n_pods // wave_size  # 10 waves

    l_avg_s = 0.04  # 40 ms
    l_p999_s = 3.5
    l_max_s = 8.0

    # Current broken behavior
    app_close_s = 0.2  # closes listener 0.2s after SIGTERM
    prop_p50_s = 1.2
    prop_p99_s = 4.5
    prop_eff_mean_s = 2.25  # effective stale traffic duration mean across data planes
    worst_blackhole_s = prop_p99_s - app_close_s  # 4.3s
    eff_blackhole_s = prop_eff_mean_s - app_close_s  # 2.05s

    err_502_per_pod = q_pod * eff_blackhole_s  # 1,025
    err_502_per_wave = err_502_per_pod * wave_size  # 6,150
    err_502_total_rollout = err_502_per_pod * n_pods  # 61,500

    # In-flight requests abruptly severed at t=0.2s (Little's Law)
    inflight_per_pod = q_pod * l_avg_s  # 20
    inflight_severed_total = inflight_per_pod * n_pods  # 1,200

    # SLO burn rate impact during 10-minute rollout window (99.99% SLO -> 1e-4 allowed error rate)
    rollout_window_s = 600.0
    rollout_total_reqs = q0 * rollout_window_s  # 18,000,000
    rollout_err_rate_pct = (err_502_total_rollout / rollout_total_reqs) * 100.0  # 0.3417%
    slo_allowed_err_rate_pct = 0.01  # 99.99%
    burn_rate_rollout = rollout_err_rate_pct / slo_allowed_err_rate_pct  # 34.17x

    monthly_reqs = q0 * 86_400.0 * 30.0
    monthly_err_budget = monthly_reqs * 1e-4  # 7,776,000
    monthly_budget_pct_per_rollout = (err_502_total_rollout / monthly_err_budget) * 100.0  # 0.79%

    # Safe graceful shutdown timing budget
    prestop_s = 10.0  # >= prop_p99 (4.5s) + 5.5s safety margin (2.22x P99)
    drain_s = l_max_s + 2.0  # 10.0s (>= 8.0s max tail + 2s flush/cleanup)
    sigkill_buf_s = 10.0
    min_grace_period_s = prestop_s + drain_s + sigkill_buf_s  # 30.0s (recommend 45s)
    recommended_grace_s = 45.0

    # Extra rollout wall time across 10 waves
    extra_rollout_s = n_waves * (prestop_s + drain_s)  # 200s = 3.33 min

    return {
        "n_pods": n_pods,
        "q0_rps": int(q0),
        "q_pod_rps": int(q_pod),
        "wave_size": wave_size,
        "n_waves": n_waves,
        "prop_p50_s": prop_p50_s,
        "prop_p99_s": prop_p99_s,
        "worst_blackhole_s": round(worst_blackhole_s, 2),
        "eff_blackhole_s": round(eff_blackhole_s, 2),
        "err_502_per_pod": int(round(err_502_per_pod)),
        "err_502_per_wave": int(round(err_502_per_wave)),
        "err_502_total_rollout": int(round(err_502_total_rollout)),
        "inflight_per_pod": int(round(inflight_per_pod)),
        "inflight_severed_total": int(round(inflight_severed_total)),
        "rollout_total_reqs": int(rollout_total_reqs),
        "rollout_err_rate_pct": round(rollout_err_rate_pct, 4),
        "burn_rate_rollout": round(burn_rate_rollout, 2),
        "monthly_err_budget": int(monthly_err_budget),
        "monthly_budget_pct_per_rollout": round(monthly_budget_pct_per_rollout, 2),
        "prestop_s": int(prestop_s),
        "drain_s": int(drain_s),
        "min_grace_period_s": int(min_grace_period_s),
        "recommended_grace_s": int(recommended_grace_s),
        "extra_rollout_s": int(extra_rollout_s),
        "extra_rollout_min": round(extra_rollout_s / 60.0, 2),
    }


def compute_all() -> dict:
    return {
        "drill_1": drill_1_gc_probe_cascade(),
        "drill_2": drill_2_http2_hol_sharding(),
        "drill_3": drill_3_cgroup_cpu_throttling(),
        "drill_4": drill_4_colocation_dirty_oom(),
        "drill_5": drill_5_k8s_graceful_shutdown(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DRILL-06 back-of-the-envelope arithmetic")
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
