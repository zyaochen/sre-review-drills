#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-01 (Multi-Region, Cell Routing & Gray Failure).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def drill_1_tri_az_headroom() -> dict:
    """Drill 1: Tri-AZ active-active failover headroom, retry + cold-cache wall, N+1 vs N+2."""
    q0 = 180_000.0  # total peak RPS across 3 AZs
    n_az = 3
    c_az = 100_000.0  # per-AZ physical saturation RPS
    rho_safe = 0.80  # steady-state safe utilization ceiling
    service_ms = 8.0  # base service time per request

    q_daily_az = q0 / n_az
    rho_daily = q_daily_az / c_az
    w_daily_ms = service_ms / (1.0 - rho_daily)

    # Ideal single-AZ failover (no retry amplification, no cache cold-start)
    q_fail_ideal = q0 / (n_az - 1)
    rho_fail_ideal = q_fail_ideal / c_az
    w_fail_ideal_ms = service_ms / (1.0 - rho_fail_ideal)

    # Realistic failover transient: 1.18x retry amplification * 1.12x cache cold-start CPU cost
    retry_factor = 1.18
    cold_factor = 1.12
    k_amp = retry_factor * cold_factor
    q_eff_az = q_fail_ideal * k_amp
    rho_eff = q_eff_az / c_az
    backlog_per_sec = q_eff_az - c_az
    backlog_30s = backlog_per_sec * 30.0

    # Required per-AZ capacity for N+1 at rho_safe with transient amplification K
    c_az_req_n1 = (q0 * k_amp) / ((n_az - 1) * rho_safe)
    total_cap_req_n1 = c_az_req_n1 * n_az
    max_daily_util_n1 = q_daily_az / c_az_req_n1
    cap_expansion_pct = (total_cap_req_n1 / (c_az * n_az) - 1.0) * 100.0

    # Mitigated failover: retry budget capped at 1.05x + 20% low-priority load shedding (alpha=0.80)
    retry_capped = 1.05
    keep_ratio = 0.80
    q_eff_mitigated = (q0 * keep_ratio / (n_az - 1)) * retry_capped * cold_factor
    rho_eff_mitigated = q_eff_mitigated / c_az
    rho_warm_mitigated = (q0 * keep_ratio / (n_az - 1)) * retry_capped / c_az
    saved_cap_rps = total_cap_req_n1 - (c_az * n_az)

    # N+2 comparison: 3 AZs (1 survives) vs 5 AZs (3 survive), steady-state K=1.0
    c_az_n2_3az = q0 / (1 * rho_safe)
    total_n2_3az = c_az_n2_3az * 3
    daily_util_n2_3az = (q0 / 3.0) / c_az_n2_3az

    c_az_n2_5az = q0 / (3 * rho_safe)
    total_n2_5az = c_az_n2_5az * 5
    daily_util_n2_5az = (q0 / 5.0) / c_az_n2_5az
    n2_5az_saving_pct = (1.0 - total_n2_5az / total_n2_3az) * 100.0

    return {
        "q0_rps": int(q0),
        "c_az_rps": int(c_az),
        "rho_daily": round(rho_daily, 4),
        "w_daily_ms": round(w_daily_ms, 2),
        "q_fail_ideal_az_rps": int(q_fail_ideal),
        "rho_fail_ideal": round(rho_fail_ideal, 4),
        "w_fail_ideal_ms": round(w_fail_ideal_ms, 2),
        "k_amp": round(k_amp, 4),
        "q_eff_az_rps": round(q_eff_az, 1),
        "rho_eff": round(rho_eff, 4),
        "backlog_per_sec": round(backlog_per_sec, 1),
        "backlog_30s": round(backlog_30s, 1),
        "c_az_req_n1_rps": round(c_az_req_n1, 1),
        "total_cap_req_n1_rps": round(total_cap_req_n1, 1),
        "max_daily_util_n1": round(max_daily_util_n1, 4),
        "cap_expansion_pct": round(cap_expansion_pct, 2),
        "q_eff_mitigated_az_rps": round(q_eff_mitigated, 1),
        "rho_eff_mitigated": round(rho_eff_mitigated, 4),
        "rho_warm_mitigated": round(rho_warm_mitigated, 4),
        "saved_cap_rps": round(saved_cap_rps, 1),
        "c_az_n2_3az_rps": round(c_az_n2_3az, 1),
        "total_n2_3az_rps": round(total_n2_3az, 1),
        "daily_util_n2_3az": round(daily_util_n2_3az, 4),
        "c_az_n2_5az_rps": round(c_az_n2_5az, 1),
        "total_n2_5az_rps": round(total_n2_5az, 1),
        "daily_util_n2_5az": round(daily_util_n2_5az, 4),
        "n2_5az_saving_pct": round(n2_5az_saving_pct, 2),
    }


def drill_2_cell_shuffle_sharding() -> dict:
    """Drill 2: Cell skew, Shuffle Sharding overlap math, and cross-continent read amplification."""
    n_cells = 16
    cell_cap_rps = 20_000.0
    cell_safe_rps = 16_000.0
    total_tenants = 10_000
    base_total_rps = 160_000.0
    base_cell_rps = base_total_rps / n_cells  # 10,000

    # Hot tenant spike on Cell-03
    t_big_normal = 2_000.0
    t_big_spike = 24_000.0
    cell03_spike_rps = (base_cell_rps - t_big_normal) + t_big_spike  # 32,000
    cell03_overload_ratio = cell03_spike_rps / cell_cap_rps
    single_cell_collateral = total_tenants // n_cells - 1  # 624

    # Static 4-cluster sharding (each cluster = 4 cells)
    static_overlap_prob = 1.0 / 4.0
    static_collateral = int(total_tenants * static_overlap_prob)

    # Shuffle Sharding N=16, k=2
    comb_16_2 = math.comb(16, 2)
    p_full_16_2 = 1.0 / comb_16_2
    p_ge1_16_2 = 1.0 - math.comb(14, 2) / comb_16_2
    p_eq1_16_2 = (math.comb(2, 1) * math.comb(14, 1)) / comb_16_2
    exp_full_16_2 = total_tenants * p_full_16_2

    # Shuffle Sharding N=32, k=4
    comb_32_4 = math.comb(32, 4)
    p_full_32_4 = 1.0 / comb_32_4
    p_ge2_32_4 = (
        math.comb(4, 2) * math.comb(28, 2)
        + math.comb(4, 3) * math.comb(28, 1)
        + math.comb(4, 4)
    ) / comb_32_4
    exp_full_32_4 = total_tenants * p_full_32_4

    # Cross-continent fanout read amplification
    fanout_m = 4
    p_cross = 0.25
    p_any_cross = 1.0 - (1.0 - p_cross) ** fanout_m
    cross_subreq_rps = t_big_spike * fanout_m * p_cross
    resp_bytes = 16 * 1024  # 16 KiB
    cross_bw_gbps = (cross_subreq_rps * resp_bytes * 8.0) / 1e9
    local_p99_ms = 15.0
    wan_rtt_ms = 95.0
    cross_p99_floor_ms = local_p99_ms + wan_rtt_ms

    return {
        "n_cells": n_cells,
        "cell_cap_rps": int(cell_cap_rps),
        "cell_safe_rps": int(cell_safe_rps),
        "cell03_spike_rps": int(cell03_spike_rps),
        "cell03_overload_ratio": round(cell03_overload_ratio, 2),
        "single_cell_collateral_tenants": single_cell_collateral,
        "static_overlap_prob": round(static_overlap_prob, 4),
        "static_collateral_tenants": static_collateral,
        "comb_16_2": comb_16_2,
        "p_full_16_2_pct": round(p_full_16_2 * 100.0, 4),
        "p_ge1_16_2_pct": round(p_ge1_16_2 * 100.0, 2),
        "p_eq1_16_2_pct": round(p_eq1_16_2 * 100.0, 2),
        "exp_full_16_2_tenants": round(exp_full_16_2, 2),
        "comb_32_4": comb_32_4,
        "p_full_32_4_pct": round(p_full_32_4 * 100.0, 5),
        "p_ge2_32_4_pct": round(p_ge2_32_4 * 100.0, 2),
        "exp_full_32_4_tenants": round(exp_full_32_4, 2),
        "p_any_cross_pct": round(p_any_cross * 100.0, 2),
        "cross_subreq_rps": int(cross_subreq_rps),
        "cross_bw_gbps": round(cross_bw_gbps, 4),
        "cross_p99_floor_ms": int(cross_p99_floor_ms),
    }


def drill_3_dns_drain_stickiness() -> dict:
    """Drill 3: Global DNS drain failure due to TTL clamping + HTTP/2 long-connection stickiness."""
    q0 = 100_000.0
    # DNS resolver cohorts: (weight, effective_ttl_sec)
    cohorts = [
        (0.60, 60.0),
        (0.25, 300.0),
        (0.15, 1800.0),
    ]
    beta_long = 0.70  # share of requests on persistent HTTP/2 / gRPC connections
    tau_conn = (
        600.0  # mean connection lifetime (sec) without GOAWAY / max_connection_age
    )

    def r_dns(t: float) -> float:
        return sum(w * max(0.0, 1.0 - t / ttl) for w, ttl in cohorts)

    def r_conn(t: float) -> float:
        return math.exp(-t / tau_conn)

    def r_total(t: float) -> float:
        # Active long-lived connections stay pinned (beta_long * r_conn); both short-lived
        # traffic and naturally closed long-lived connections re-resolve via DNS cache.
        pinned = beta_long * r_conn(t)
        return pinned + (1.0 - pinned) * r_dns(t)

    checkpoints = {}
    for t in (60, 300, 900):
        rd = r_dns(t)
        rc = r_conn(t)
        rt = r_total(t)
        checkpoints[f"t_{t}s"] = {
            "dns_residual_pct": round(rd * 100.0, 2),
            "conn_residual_pct": round(rc * 100.0, 2),
            "total_residual_pct": round(rt * 100.0, 2),
            "total_residual_rps": round(q0 * rt, 1),
            "dns_only_after_goaway_rps": round(q0 * rd, 1),
        }

    # Residual forwarding bandwidth at t=300s after GOAWAY (12.5% = 12,500 RPS, 8 KiB/req)
    residual_300s_rps = q0 * r_dns(300.0)
    proxy_bw_gbps = (residual_300s_rps * 8 * 1024 * 8.0) / 1e9

    return {
        "q0_rps": int(q0),
        "beta_long": beta_long,
        "tau_conn_sec": int(tau_conn),
        "checkpoints": checkpoints,
        "proxy_bw_300s_gbps": round(proxy_bw_gbps, 4),
    }


def drill_4_split_brain_reconcile() -> dict:
    """Drill 4: Cross-region active-active dual-write split-brain conflict & CDC catch-up window."""
    w_total = 40_000.0
    w_side = 20_000.0
    t_part = 120.0  # 2-minute ocean cable partition
    clock_skew_ms = 40.0

    writes_per_side = w_side * t_part  # 2,400,000
    writes_both_sides = w_total * t_part  # 4,800,000

    # Hot key collision model: 20% of writes hit 500,000 hot keys
    k_hot = 500_000.0
    hot_share = 0.20
    hot_writes_per_side = writes_per_side * hot_share  # 480,000
    lam = hot_writes_per_side / k_hot  # 0.96
    p_hit_one_side = 1.0 - math.exp(-lam)
    p_conflict_both = p_hit_one_side**2
    n_conflict_keys = k_hot * p_conflict_both

    # Entity mix: Class A (10% strong), Class B (30% CRDT), Class C (60% LWW)
    conflict_a = n_conflict_keys * 0.10
    conflict_b = n_conflict_keys * 0.30
    conflict_c = n_conflict_keys * 0.60
    avg_order_usd = 50.0
    class_a_exposure_usd = conflict_a * avg_order_usd

    # LWW causality inversion risk inside 40 ms clock skew window on Class C hot keys
    # Rate of Class C hot writes per side: 20,000 * 0.20 * 0.60 = 2,400 / s
    w_c_hot_side = w_side * hot_share * 0.60
    k_c_hot = k_hot * 0.60  # 300,000 Class C hot keys
    # Probability a Class C hot write in Region 1 has a counterpart in Region 2 within +/- 40 ms (80 ms window)
    p_within_skew = 1.0 - math.exp(
        -(w_c_hot_side * (2.0 * clock_skew_ms / 1000.0)) / k_c_hot
    )
    lww_skew_collisions_per_min = (w_c_hot_side * 60.0) * p_within_skew

    # CDC catch-up window after partition heals
    r_cdc_safe = 35_000.0
    r_net_safe = r_cdc_safe - w_side
    t_catchup_sec = writes_per_side / r_net_safe

    r_cdc_throttled = 18_000.0
    r_net_throttled = r_cdc_throttled - w_side

    # Cross-ocean synchronous quorum latency impact for Class A
    local_p99_ms = 12.0
    ocean_rtt_ms = 90.0
    sync_p99_ms = local_p99_ms + ocean_rtt_ms

    return {
        "writes_per_side": int(writes_per_side),
        "writes_both_sides": int(writes_both_sides),
        "lambda_hot": round(lam, 4),
        "p_hit_one_side_pct": round(p_hit_one_side * 100.0, 2),
        "p_conflict_both_pct": round(p_conflict_both * 100.0, 2),
        "n_conflict_keys": round(n_conflict_keys, 1),
        "conflict_class_a_keys": round(conflict_a, 1),
        "conflict_class_b_keys": round(conflict_b, 1),
        "conflict_class_c_keys": round(conflict_c, 1),
        "class_a_exposure_usd": round(class_a_exposure_usd, 1),
        "lww_skew_collisions_per_min": round(lww_skew_collisions_per_min, 2),
        "r_cdc_safe_rps": int(r_cdc_safe),
        "r_net_safe_rps": int(r_net_safe),
        "t_catchup_sec": round(t_catchup_sec, 1),
        "r_net_throttled_rps": int(r_net_throttled),
        "sync_p99_ms": int(sync_p99_ms),
    }


def drill_5_gray_failure_blackhole() -> dict:
    """Drill 5: Single-AZ gray failure (200 OK but 8x slower), Little's Law exhaustion & outlier cap."""
    n_az = 3
    nodes_per_az = 40
    total_nodes = n_az * nodes_per_az  # 120
    q_total = 36_000.0
    q_per_az = q_total / n_az  # 12,000
    q_per_node = q_per_az / nodes_per_az  # 300
    node_cap_rps = 600.0

    l_normal_ms = 25.0
    l_gray_ms = 200.0  # 8x slower
    pool_limit = 2_500  # upstream gateway total connection/worker pool

    # Global mean latency diluted across 3 AZs
    l_global_mean_ms = (2.0 / 3.0) * l_normal_ms + (1.0 / 3.0) * l_gray_ms

    # Little's Law in-flight concurrency
    inflight_normal = q_total * (l_normal_ms / 1000.0)
    inflight_healthy_azs = (2.0 * q_per_az) * (l_normal_ms / 1000.0)
    inflight_gray_az = q_per_az * (l_gray_ms / 1000.0)
    inflight_total_gray = inflight_healthy_azs + inflight_gray_az
    inflight_ratio = inflight_total_gray / inflight_normal
    gray_pool_share_pct = (inflight_gray_az / inflight_total_gray) * 100.0
    pool_overload_pct = (inflight_total_gray / pool_limit) * 100.0

    # Outlier detection max_ejection_percent math
    single_az_pct = (nodes_per_az / total_nodes) * 100.0
    default_cap_pct = 10.0
    ejected_at_default = int(total_nodes * default_cap_pct / 100.0)
    remaining_gray_at_default = nodes_per_az - ejected_at_default

    # After full AZ-3 ejection (e.g. max_ejection_percent = 35% + AZ differential check)
    healthy_nodes = total_nodes - nodes_per_az  # 80
    q_per_healthy_node_after = q_total / healthy_nodes
    util_after_eject = q_per_healthy_node_after / node_cap_rps
    inflight_after_eject = q_total * (l_normal_ms / 1000.0)

    # Catastrophic over-ejection if max_ejection_percent = 80% during global downstream slowdown
    survivors_80 = int(total_nodes * 0.20)  # 24
    rps_per_survivor_80 = q_total / survivors_80
    util_survivor_80 = rps_per_survivor_80 / node_cap_rps

    return {
        "total_nodes": total_nodes,
        "nodes_per_az": nodes_per_az,
        "q_total_rps": int(q_total),
        "q_per_node_rps": int(q_per_node),
        "l_global_mean_ms": round(l_global_mean_ms, 2),
        "inflight_normal": round(inflight_normal, 1),
        "inflight_healthy_azs": round(inflight_healthy_azs, 1),
        "inflight_gray_az": round(inflight_gray_az, 1),
        "inflight_total_gray": round(inflight_total_gray, 1),
        "inflight_ratio": round(inflight_ratio, 2),
        "gray_pool_share_pct": round(gray_pool_share_pct, 2),
        "pool_limit": pool_limit,
        "pool_overload_pct": round(pool_overload_pct, 2),
        "single_az_pct": round(single_az_pct, 2),
        "ejected_at_default_10pct": ejected_at_default,
        "remaining_gray_at_default": remaining_gray_at_default,
        "q_per_healthy_node_after_rps": round(q_per_healthy_node_after, 1),
        "util_after_eject": round(util_after_eject, 4),
        "inflight_after_eject": round(inflight_after_eject, 1),
        "survivors_at_80pct_eject": survivors_80,
        "rps_per_survivor_80": round(rps_per_survivor_80, 1),
        "util_survivor_80": round(util_survivor_80, 2),
    }


def compute_all() -> dict:
    return {
        "drill_1": drill_1_tri_az_headroom(),
        "drill_2": drill_2_cell_shuffle_sharding(),
        "drill_3": drill_3_dns_drain_stickiness(),
        "drill_4": drill_4_split_brain_reconcile(),
        "drill_5": drill_5_gray_failure_blackhole(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DRILL-01 back-of-the-envelope arithmetic")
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
