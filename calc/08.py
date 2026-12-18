#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-08 (Security Lockout, Clean-Room Recovery & Observability Blindness).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def drill_1_mtls_root_rotation() -> dict:
    """Drill 1: Short-lived mTLS & internal root CA rotation overlap, premature cutover failure & CSR/CPU storm."""
    n_workloads = 120_000
    leaf_ttl_h = 24.0
    max_sync_h = 6.0  # legacy workloads / cron bundle reload upper bound
    max_clock_skew_min = 5.0  # worst-case drifted VM clock skew
    skew_h = max_clock_skew_min / 60.0

    # Mandatory dual-root coexistence windows
    w_dist_min_h = max_sync_h + 2.0 * skew_h
    w_drain_min_h = leaf_ttl_h + max_sync_h + 2.0 * skew_h
    w_dual_min_h = w_dist_min_h + w_drain_min_h
    w_dual_safe_h = 72.0  # engineering target with ~2x safety margin

    # Premature single-root cutover at t=15 min:
    # 65% pods already hold Root-V2-only trust bundle; 35% still hold Root-V1-only bundle.
    # 40% pods already hold Root-V2 leaf cert; 60% still hold Root-V1 leaf cert.
    p_b2 = 0.65
    p_c2 = 0.40
    p_one_way_ok = p_b2 * p_c2 + (1.0 - p_b2) * (1.0 - p_c2)
    p_mtls_ok = p_one_way_ok**2
    p_mtls_fail = 1.0 - p_mtls_ok
    p_chain4_ok = p_mtls_ok**4

    # CA / HSM signing storm without jitter
    ca_limit_csr_s = 1_500.0
    ca_safe_csr_s = 1_200.0  # 80% safe ceiling
    ca_rotation_budget_s = 600.0  # 50% of safe ceiling reserved for emergency wave
    storm_window_s = 30.0
    retry_mult = 3.0
    raw_csr_s = n_workloads / storm_window_s
    storm_csr_s = raw_csr_s * retry_mult
    storm_overload_x = storm_csr_s / ca_limit_csr_s

    min_renew_window_s = n_workloads / ca_safe_csr_s
    safe_renew_window_s = n_workloads / ca_rotation_budget_s
    steady_window_s = 4.0 * 3600.0  # 4h jittered renewal window on 24h TTL
    steady_csr_s = n_workloads / steady_window_s
    steady_ca_util_pct = (steady_csr_s / ca_limit_csr_s) * 100.0

    # Full mTLS connection reset CPU wall
    active_conns = 2_400_000
    cpu_per_hs_both_sides_s = 0.0028  # 1.4 ms client + 1.4 ms server (ECDHE-P256 + ECDSA)
    reset_window_s = 10.0
    reset_hs_s = active_conns / reset_window_s
    reset_vcpu_burn = reset_hs_s * cpu_per_hs_both_sides_s
    stagger_window_s = 180.0
    stagger_hs_s = active_conns / stagger_window_s
    stagger_vcpu_burn = stagger_hs_s * cpu_per_hs_both_sides_s

    return {
        "n_workloads": n_workloads,
        "leaf_ttl_h": leaf_ttl_h,
        "max_sync_h": max_sync_h,
        "w_dist_min_h": round(w_dist_min_h, 2),
        "w_drain_min_h": round(w_drain_min_h, 2),
        "w_dual_min_h": round(w_dual_min_h, 2),
        "w_dual_safe_h": w_dual_safe_h,
        "p_one_way_ok_pct": round(p_one_way_ok * 100.0, 2),
        "p_mtls_ok_pct": round(p_mtls_ok * 100.0, 2),
        "p_mtls_fail_pct": round(p_mtls_fail * 100.0, 2),
        "p_chain4_ok_pct": round(p_chain4_ok * 100.0, 2),
        "ca_limit_csr_s": int(ca_limit_csr_s),
        "ca_safe_csr_s": int(ca_safe_csr_s),
        "raw_csr_s": round(raw_csr_s, 1),
        "storm_csr_s": round(storm_csr_s, 1),
        "storm_overload_x": round(storm_overload_x, 2),
        "min_renew_window_s": round(min_renew_window_s, 1),
        "safe_renew_window_s": round(safe_renew_window_s, 1),
        "steady_csr_s": round(steady_csr_s, 2),
        "steady_ca_util_pct": round(steady_ca_util_pct, 2),
        "active_conns": active_conns,
        "reset_hs_s": int(reset_hs_s),
        "reset_vcpu_burn": round(reset_vcpu_burn, 1),
        "stagger_hs_s": round(stagger_hs_s, 1),
        "stagger_vcpu_burn": round(stagger_vcpu_burn, 2),
    }


def drill_2_admission_webhook_deadlock() -> dict:
    """Drill 2: K8s Admission Webhook timeout saturating API Server mutating seats & CEL comparison."""
    nodes = 350
    pods = 14_000
    apiserver_replicas = 3
    mut_limit_per_replica = 200
    total_mut_seats = apiserver_replicas * mut_limit_per_replica  # 600
    apf_workload_share = 0.75
    apf_workload_seats = int(total_mut_seats * apf_workload_share)  # 450

    lam_norm = 45.0  # normal mutating req/s
    lam_storm = 120.0  # retry-amplified mutating req/s during self-healing storm
    t_normal_s = 0.015  # 15 ms normal mutating latency
    t_timeout_s = 10.0  # misconfigured webhook timeoutSeconds=10

    # Little's Law concurrency demand
    l_norm = lam_norm * t_normal_s
    l_norm_hang = lam_norm * t_timeout_s
    l_storm_hang = lam_storm * t_timeout_s
    storm_seat_pct = (l_storm_hang / total_mut_seats) * 100.0
    time_to_saturate_s = total_mut_seats / lam_storm
    max_throughput_at_10s = total_mut_seats / t_timeout_s
    reject_ratio_storm_pct = (1.0 - max_throughput_at_10s / lam_storm) * 100.0

    # Maximum safe timeoutSeconds keeping seat util <= 50% (300 seats) during 120 req/s storm
    safe_seat_target = total_mut_seats * 0.50
    t_safe_max_s = safe_seat_target / lam_storm
    max_throughput_at_2s = total_mut_seats / 2.0

    # Native ValidatingAdmissionPolicy (CEL in-process, 0.5 ms)
    t_cel_s = 0.0005
    l_cel_storm = lam_storm * t_cel_s
    cel_seat_reduction_x = l_storm_hang / l_cel_storm

    # Node lease / eviction countdown and recovery pod recreation window
    node_grace_s = 40.0
    not_ready_toleration_s = 300.0
    eviction_start_s = node_grace_s + not_ready_toleration_s
    pods_per_node = pods / nodes
    eviction_rate_nodes_s = 0.1  # K8s default --node-eviction-rate
    extra_pod_mut_s = eviction_rate_nodes_s * pods_per_node
    recovery_create_rate_s = 20.0
    full_recovery_s = pods / recovery_create_rate_s
    full_recovery_min = full_recovery_s / 60.0

    return {
        "nodes": nodes,
        "pods": pods,
        "total_mut_seats": total_mut_seats,
        "apf_workload_seats": apf_workload_seats,
        "l_norm": round(l_norm, 3),
        "l_norm_hang": round(l_norm_hang, 1),
        "l_storm_hang": round(l_storm_hang, 1),
        "storm_seat_pct": round(storm_seat_pct, 1),
        "time_to_saturate_s": round(time_to_saturate_s, 1),
        "max_throughput_at_10s": round(max_throughput_at_10s, 1),
        "reject_ratio_storm_pct": round(reject_ratio_storm_pct, 1),
        "t_safe_max_s": round(t_safe_max_s, 2),
        "max_throughput_at_2s": round(max_throughput_at_2s, 1),
        "l_cel_storm": round(l_cel_storm, 3),
        "cel_seat_reduction_x": int(round(cel_seat_reduction_x)),
        "eviction_start_s": int(eviction_start_s),
        "pods_per_node": int(pods_per_node),
        "extra_pod_mut_s": round(extra_pod_mut_s, 1),
        "full_recovery_min": round(full_recovery_min, 2),
    }


def drill_3_clean_room_recovery() -> dict:
    """Drill 3: Immutable WORM vault Clean-Room RTO, binary search LKG & retention sizing."""
    rto_sla_h = 12.0
    tier0_bootstrap_h = 1.5

    # Tier-1 DB backup transfer from WORM vault
    comp_tib = 24.0
    comp_gib = comp_tib * 1024.0  # 24,576 GiB
    uncomp_tib = 48.0
    uncomp_gib = uncomp_tib * 1024.0  # 49,152 GiB
    vault_link_gbps = 40.0
    tcp_eff = 0.75
    eff_gbps = vault_link_gbps * tcp_eff  # 30.0 Gbps
    eff_gib_s = (eff_gbps * 1e9 / 8.0) / (1024.0**3)  # GiB/s

    t_xfer_s = comp_gib / eff_gib_s
    t_xfer_h = t_xfer_s / 3600.0

    # Malware / integrity scanning in Clean Room
    scan_1_gib_s = 1.5
    t_scan_serial_h = (uncomp_gib / scan_1_gib_s) / 3600.0
    scan_4_gib_s = 6.0  # 4 parallel scanner clusters
    t_scan_parallel_h = (uncomp_gib / scan_4_gib_s) / 3600.0
    pipeline_fill_h = 0.25
    t_pipelined_stage_h = max(t_xfer_h, t_scan_parallel_h) + pipeline_fill_h

    # WAL replay across 4 DB clusters in parallel
    wal_tib = 1.2
    wal_gib = wal_tib * 1024.0  # 1,228.8 GiB
    wal_rate_mib_s_total = 4 * 150.0  # 600 MiB/s
    wal_rate_gib_s = wal_rate_mib_s_total / 1024.0
    t_wal_s = wal_gib / wal_rate_gib_s
    t_wal_h = t_wal_s / 3600.0

    t_verify_cutover_h = 1.5

    rto_serial_h = tier0_bootstrap_h + t_xfer_h + t_scan_serial_h + t_wal_h + t_verify_cutover_h
    rto_pipelined_h = tier0_bootstrap_h + t_pipelined_stage_h + t_wal_h + t_verify_cutover_h
    rto_margin_h = rto_sla_h - rto_pipelined_h

    # Binary search over 72-hour dwell window hourly snapshots
    dwell_snaps = 72
    binary_probes = math.ceil(math.log2(dwell_snaps))

    # 30-day WORM Vault retention footprint & illustrative monthly storage cost ($0.023/GB-mo)
    daily_churn_ratio = 0.05
    retention_days = 30
    vault_total_tib = comp_tib + retention_days * (comp_tib * daily_churn_ratio)  # 60 TiB
    vault_total_gb = vault_total_tib * (1024.0**4) / 1e9
    vault_monthly_usd = vault_total_gb * 0.023

    return {
        "rto_sla_h": rto_sla_h,
        "comp_gib": int(comp_gib),
        "uncomp_gib": int(uncomp_gib),
        "eff_gbps": eff_gbps,
        "eff_gib_s": round(eff_gib_s, 4),
        "t_xfer_h": round(t_xfer_h, 2),
        "t_scan_serial_h": round(t_scan_serial_h, 2),
        "t_scan_parallel_h": round(t_scan_parallel_h, 2),
        "t_pipelined_stage_h": round(t_pipelined_stage_h, 2),
        "wal_gib": round(wal_gib, 1),
        "wal_rate_gib_s": round(wal_rate_gib_s, 4),
        "t_wal_h": round(t_wal_h, 2),
        "rto_serial_h": round(rto_serial_h, 2),
        "rto_pipelined_h": round(rto_pipelined_h, 2),
        "rto_margin_h": round(rto_margin_h, 2),
        "dwell_snaps": dwell_snaps,
        "binary_probes": binary_probes,
        "vault_total_tib": round(vault_total_tib, 1),
        "vault_monthly_usd": round(vault_monthly_usd, 2),
    }


def drill_4_tsdb_cardinality_oom() -> dict:
    """Drill 4: High-cardinality label explosion, TSDB Head-block OOM countdown & WAL replay CrashLoop."""
    baseline_logical_series = 8_000_000
    rf = 3
    shards = 8
    shard_ram_gib = 64.0
    safe_ram_ratio = 0.80
    safe_ram_gib = shard_ram_gib * safe_ram_ratio  # 51.2 GiB
    mem_per_series_kib = 10.0  # Head chunk + inverted postings + Go GC headroom

    baseline_per_shard = (baseline_logical_series * rf) / shards  # 3,000,000
    baseline_ram_gib = (baseline_per_shard * mem_per_series_kib) / (1024.0**2)
    baseline_ram_pct = (baseline_ram_gib / shard_ram_gib) * 100.0

    # Cardinality bomb: 10,000 unique order_id/min * 15 histogram series * 2 HTTP methods
    new_ids_per_min = 10_000
    hist_series_per_combo = 15  # 13 buckets + _sum + _count
    methods = 2
    new_logical_per_min = new_ids_per_min * hist_series_per_combo * methods  # 300,000 / min
    new_logical_per_s = new_logical_per_min / 60.0
    new_per_shard_per_min = (new_logical_per_min * rf) / shards  # 112,500 / min
    ram_growth_gib_min = (new_per_shard_per_min * mem_per_series_kib) / (1024.0**2)

    time_to_warn_min = (safe_ram_gib - baseline_ram_gib) / ram_growth_gib_min
    time_to_oom_min = (shard_ram_gib - baseline_ram_gib) / ram_growth_gib_min

    # WAL replay OOM trap at time of crash (1.4x replay memory multiplier)
    series_at_oom_per_shard = baseline_per_shard + new_per_shard_per_min * time_to_oom_min
    wal_replay_mult = 1.4
    wal_replay_peak_gib = (
        series_at_oom_per_shard * mem_per_series_kib * wal_replay_mult
    ) / (1024.0**2)

    # 2-hour unchecked explosion
    junk_logical_2h = new_logical_per_min * 120
    junk_ratio_to_base = junk_logical_2h / baseline_logical_series

    # Isolated Tier-0 SLO Golden-Signal ring
    tier0_logical_series = 120_000
    tier0_per_shard = (tier0_logical_series * rf) / shards
    tier0_ram_gib = (tier0_per_shard * mem_per_series_kib) / (1024.0**2)
    tier0_share_pct = (tier0_logical_series / baseline_logical_series) * 100.0

    return {
        "baseline_logical_series": baseline_logical_series,
        "baseline_per_shard": int(baseline_per_shard),
        "baseline_ram_gib": round(baseline_ram_gib, 2),
        "baseline_ram_pct": round(baseline_ram_pct, 2),
        "safe_ram_gib": round(safe_ram_gib, 2),
        "new_logical_per_min": new_logical_per_min,
        "new_logical_per_s": int(new_logical_per_s),
        "new_per_shard_per_min": int(new_per_shard_per_min),
        "ram_growth_gib_min": round(ram_growth_gib_min, 4),
        "time_to_warn_min": round(time_to_warn_min, 2),
        "time_to_oom_min": round(time_to_oom_min, 2),
        "series_at_oom_per_shard": int(round(series_at_oom_per_shard)),
        "wal_replay_peak_gib": round(wal_replay_peak_gib, 2),
        "junk_logical_2h": junk_logical_2h,
        "junk_ratio_to_base": round(junk_ratio_to_base, 2),
        "tier0_logical_series": tier0_logical_series,
        "tier0_ram_gib": round(tier0_ram_gib, 2),
        "tier0_share_pct": round(tier0_share_pct, 2),
    }


def drill_5_obs_fault_domain_decoupling() -> dict:
    """Drill 5: Shared fault-domain blindness probability, Watchdog DMS false-page & Tier-0 egress FinOps."""
    hours_per_year = 8760.0
    p_a = 1e-3  # Region-A unavailability (99.9% = 8.76 h/yr)
    p_b = 1e-3  # Independent Region-B / Cloud-B unavailability
    beta_cmf = 0.05  # 5% cross-cloud common-mode factor (e.g. shared bad config push)

    # Simultaneous business outage & monitoring blindness
    p_blind_coupled = p_a * 1.0
    blind_coupled_h_yr = p_blind_coupled * hours_per_year

    p_blind_indep = p_a * p_b
    blind_indep_s_yr = p_blind_indep * hours_per_year * 3600.0
    risk_reduction_indep_x = p_blind_coupled / p_blind_indep

    p_blind_cmf = beta_cmf * p_a + (1.0 - beta_cmf) * p_a * p_b
    blind_cmf_min_yr = p_blind_cmf * hours_per_year * 60.0
    risk_reduction_cmf_x = p_blind_coupled / p_blind_cmf

    # Dead Man's Switch (Watchdog) MTTD & false page rate
    t_hb_s = 30.0
    q_drop = 0.01  # 1% single-heartbeat transient network drop
    intervals_per_day = 86400.0 / t_hb_s  # 2,880
    intervals_per_year = intervals_per_day * 365.0  # 1,051,200

    fp_k1_day = (q_drop**1) * intervals_per_day
    fp_k3_yr = (q_drop**3) * intervals_per_year
    fp_k4_yr = (q_drop**4) * intervals_per_year

    manual_mttd_min = 22.0
    dms_mttd_min = 2.0  # 3 * 30s + 30s jitter = 120s
    saved_mttd_min = manual_mttd_min - dms_mttd_min
    slo_9999_budget_30d_min = 30.0 * 1440.0 * 1e-4  # 4.32 min
    saved_vs_budget_x = saved_mttd_min / slo_9999_budget_30d_min

    # Out-of-band cross-cloud egress FinOps: full 12 Gbps firehose vs 5 Mbps Tier-0 summary
    full_gbps = 12.0
    tier0_mbps = 5.0
    sec_per_month = 30.0 * 86400.0  # 2,592,000 s
    egress_usd_per_gb = 0.09

    full_gb_mo = (full_gbps * 1e9 / 8.0) * sec_per_month / 1e9  # decimal GB
    full_usd_mo = full_gb_mo * egress_usd_per_gb

    tier0_gb_mo = (tier0_mbps * 1e6 / 8.0) * sec_per_month / 1e9
    tier0_usd_mo = tier0_gb_mo * egress_usd_per_gb

    cost_saving_pct = (1.0 - tier0_usd_mo / full_usd_mo) * 100.0
    bw_ratio_x = (full_gbps * 1000.0) / tier0_mbps

    return {
        "blind_coupled_h_yr": round(blind_coupled_h_yr, 2),
        "p_blind_indep": p_blind_indep,
        "blind_indep_s_yr": round(blind_indep_s_yr, 2),
        "risk_reduction_indep_x": int(risk_reduction_indep_x),
        "p_blind_cmf": round(p_blind_cmf, 8),
        "blind_cmf_min_yr": round(blind_cmf_min_yr, 2),
        "risk_reduction_cmf_x": round(risk_reduction_cmf_x, 2),
        "fp_k1_day": round(fp_k1_day, 2),
        "fp_k3_yr": round(fp_k3_yr, 2),
        "fp_k4_yr": round(fp_k4_yr, 4),
        "saved_mttd_min": saved_mttd_min,
        "slo_9999_budget_30d_min": round(slo_9999_budget_30d_min, 2),
        "saved_vs_budget_x": round(saved_vs_budget_x, 2),
        "full_gb_mo": int(full_gb_mo),
        "full_usd_mo": round(full_usd_mo, 2),
        "tier0_gb_mo": int(tier0_gb_mo),
        "tier0_usd_mo": round(tier0_usd_mo, 2),
        "cost_saving_pct": round(cost_saving_pct, 2),
        "bw_ratio_x": int(bw_ratio_x),
    }


def compute_all() -> dict:
    return {
        "drill_1": drill_1_mtls_root_rotation(),
        "drill_2": drill_2_admission_webhook_deadlock(),
        "drill_3": drill_3_clean_room_recovery(),
        "drill_4": drill_4_tsdb_cardinality_oom(),
        "drill_5": drill_5_obs_fault_domain_decoupling(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DRILL-08 back-of-the-envelope arithmetic")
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
