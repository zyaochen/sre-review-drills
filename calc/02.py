#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-02 (Global Edge, Multi-CDN Escape & Weak-Network Retries).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def drill_1_cdn_failover_origin() -> dict:
    """Drill 1: Primary CDN outage cutover, cache-miss amplification, Origin Shield & Zipf warm-up."""
    q_total = 400_000.0  # global edge RPS (CDN-A 75% = 300k, CDN-B 25% = 100k)
    share_a = 0.75
    share_b = 0.25
    c_origin = 45_000.0  # origin cluster physical saturation RPS
    rho_safe = 0.80
    c_origin_safe = c_origin * rho_safe

    chr_warm = 0.96
    miss_warm = 1.0 - chr_warm
    q_origin_norm = q_total * miss_warm
    rho_origin_norm = q_origin_norm / c_origin

    # Sensitivity: 12 percentage points CHR drop (96% -> 84%)
    chr_mild_drop = 0.84
    miss_mild = 1.0 - chr_mild_drop
    amp_mild = miss_mild / miss_warm
    q_origin_mild = q_total * miss_mild
    rho_origin_mild = q_origin_mild / c_origin

    # One-shot cutover to CDN-B (180 edge POPs): cold-start CHR drops to 72% (miss 28%)
    n_pops = 180
    chr_cold = 0.72
    miss_cold = 1.0 - chr_cold
    amp_cold = miss_cold / miss_warm
    q_origin_cold = q_total * miss_cold
    rho_origin_cold = q_origin_cold / c_origin
    backlog_per_sec = q_origin_cold - c_origin
    backlog_10s = backlog_per_sec * 10.0

    # Hot-key fan-out across 180 POPs vs 4 regional Origin Shields with Request Collapsing
    k_hot_keys = 200
    n_shields = 4
    fanout_raw = k_hot_keys * n_pops
    fanout_shielded = k_hot_keys * n_shields
    fanout_reduction_x = n_pops / n_shields
    fanout_reduction_pct = (1.0 - fanout_shielded / fanout_raw) * 100.0

    # 4-Region Origin Shield absorbing 75% of edge cold misses
    shield_hit = 0.75
    miss_shielded = miss_cold * (1.0 - shield_hit)
    q_origin_shielded = q_total * miss_shielded
    rho_origin_shielded = q_origin_shielded / c_origin

    # Emergency wave-1 shift without Shield: shift 60% total traffic (240k RPS) + edge origin rate-cap 32k
    wave1_edge_rps = q_total * 0.60
    wave1_raw_origin = wave1_edge_rps * miss_cold
    edge_origin_cap = 32_000.0
    rho_origin_capped = edge_origin_cap / c_origin
    stale_served_rps = wave1_raw_origin - edge_origin_cap

    # Zipf (s=1.0) over N=100,000 objects: top 1% (1,000) and top 5% (5,000) share of requests
    n_catalog = 100_000
    h_total = sum(1.0 / i for i in range(1, n_catalog + 1))
    h_top1 = sum(1.0 / i for i in range(1, 1_001))
    h_top5 = sum(1.0 / i for i in range(1, 5_001))
    zipf_top1_pct = (h_top1 / h_total) * 100.0
    zipf_top5_pct = (h_top5 / h_total) * 100.0

    return {
        "q_total_rps": int(q_total),
        "q_cdn_a_rps": int(q_total * share_a),
        "q_cdn_b_rps": int(q_total * share_b),
        "c_origin_rps": int(c_origin),
        "c_origin_safe_rps": int(c_origin_safe),
        "q_origin_norm_rps": round(q_origin_norm, 1),
        "rho_origin_norm": round(rho_origin_norm, 4),
        "amp_mild_96_to_84": round(amp_mild, 2),
        "q_origin_mild_rps": round(q_origin_mild, 1),
        "rho_origin_mild": round(rho_origin_mild, 4),
        "amp_cold_96_to_72": round(amp_cold, 2),
        "q_origin_cold_rps": round(q_origin_cold, 1),
        "rho_origin_cold": round(rho_origin_cold, 4),
        "backlog_per_sec": round(backlog_per_sec, 1),
        "backlog_10s": round(backlog_10s, 1),
        "fanout_raw_reqs": fanout_raw,
        "fanout_shielded_reqs": fanout_shielded,
        "fanout_reduction_x": round(fanout_reduction_x, 1),
        "fanout_reduction_pct": round(fanout_reduction_pct, 2),
        "miss_shielded": round(miss_shielded, 4),
        "q_origin_shielded_rps": round(q_origin_shielded, 1),
        "rho_origin_shielded": round(rho_origin_shielded, 4),
        "wave1_raw_origin_rps": round(wave1_raw_origin, 1),
        "edge_origin_cap_rps": int(edge_origin_cap),
        "rho_origin_capped": round(rho_origin_capped, 4),
        "stale_served_rps": round(stale_served_rps, 1),
        "zipf_top1_pct": round(zipf_top1_pct, 2),
        "zipf_top5_pct": round(zipf_top5_pct, 2),
    }


def drill_2_cache_poison_purge() -> dict:
    """Drill 2: Cache poisoning & Web Cache Deception blast radius, Global Purge vs Surrogate-Key."""
    n_pops = 200
    q_total = 120_000.0
    chr_warm = 0.92
    miss_warm = 1.0 - chr_warm
    c_origin = 30_000.0
    c_origin_safe = c_origin * 0.80
    q_origin_norm = q_total * miss_warm
    rho_origin_norm = q_origin_norm / c_origin

    # Poisoned route exposure
    q_poison_route = 500.0  # RPS hitting the poisoned path
    ttl_sec = 3600
    manual_delay_sec = 720  # 12 minutes
    exposed_1h = int(q_poison_route * ttl_sec)
    exposed_12m = int(q_poison_route * manual_delay_sec)

    # Anti-pattern 1: Global Purge-All (/*) -> CHR crashes from 92% to 15%
    chr_purge_all = 0.15
    q_origin_purge_all = q_total * (1.0 - chr_purge_all)
    rho_origin_purge_all = q_origin_purge_all / c_origin
    surge_purge_all_x = q_origin_purge_all / q_origin_norm

    # Anti-pattern 2: Vary: User-Agent (4,000 raw strings) + 25 UTM variants -> CHR crashes to 12%
    ua_raw = 4_000
    utm_variants = 25
    key_cardinality_mult = ua_raw * utm_variants
    chr_vary_ua = 0.12
    q_origin_vary_ua = q_total * (1.0 - chr_vary_ua)
    rho_origin_vary_ua = q_origin_vary_ua / c_origin

    # Normalized key (3 device buckets, allowlisted query) + Hard Surrogate-Key purge on 3% affected slice
    slice_ratio = 0.03
    q_slice = q_total * slice_ratio
    delta_origin_surgical = q_slice * chr_warm  # 3,600 * 0.92 extra misses over baseline 8%
    q_origin_surgical = q_origin_norm + delta_origin_surgical
    rho_origin_surgical = q_origin_surgical / c_origin

    # Purge broadcast straggler POPs: 2/200 POPs (1% of route traffic = 5 RPS) lag 180s
    straggler_pops = 2
    straggler_share = straggler_pops / n_pops
    straggler_lag_sec = 180
    residual_leaked_reqs = int(q_poison_route * straggler_share * straggler_lag_sec)

    return {
        "n_pops": n_pops,
        "q_total_rps": int(q_total),
        "c_origin_rps": int(c_origin),
        "c_origin_safe_rps": int(c_origin_safe),
        "q_origin_norm_rps": round(q_origin_norm, 1),
        "rho_origin_norm": round(rho_origin_norm, 4),
        "exposed_1h_reqs": exposed_1h,
        "exposed_12m_reqs": exposed_12m,
        "q_origin_purge_all_rps": round(q_origin_purge_all, 1),
        "rho_origin_purge_all": round(rho_origin_purge_all, 4),
        "surge_purge_all_x": round(surge_purge_all_x, 3),
        "key_cardinality_mult": key_cardinality_mult,
        "q_origin_vary_ua_rps": round(q_origin_vary_ua, 1),
        "rho_origin_vary_ua": round(rho_origin_vary_ua, 4),
        "q_slice_rps": round(q_slice, 1),
        "delta_origin_surgical_rps": round(delta_origin_surgical, 1),
        "q_origin_surgical_rps": round(q_origin_surgical, 1),
        "rho_origin_surgical": round(rho_origin_surgical, 4),
        "straggler_pops": straggler_pops,
        "straggler_lag_sec": straggler_lag_sec,
        "residual_leaked_reqs": residual_leaked_reqs,
    }


def _binom_tail_ge(n: int, k_min: int, p: float) -> float:
    """Exact binomial upper tail P(X >= k_min) for X ~ Binomial(n, p)."""
    total = 0.0
    for k in range(k_min, n + 1):
        total += math.comb(n, k) * (p**k) * ((1.0 - p) ** (n - k))
    return total


def drill_3_isp_blackhole_rum() -> dict:
    """Drill 3: Single-country ISP blackhole masked by denominator dilution & survivor bias."""
    q_global = 500_000.0
    country_share = 0.02  # Country-X = 2.0% = 10,000 RPS
    isp_in_country = 0.40  # ISP-M = 40% of Country-X = 4,000 RPS
    q_country = q_global * country_share
    q_isp = q_country * isp_in_country
    isp_global_share = q_isp / q_global  # 0.80%

    e_base = 0.0015  # 0.15% baseline end-to-end failure
    e_isp = 0.95  # 95% blackhole drop on ISP-M

    # Survivor bias: packets dropped before edge -> server 5xx delta = 0; global QPS drop = 0.76%
    q_dropped_rps = q_isp * e_isp
    global_qps_drop_pct = (q_dropped_rps / q_global) * 100.0

    # Denominator dilution if aggregated globally without ASN slicing
    e_global_mixed = e_base * (1.0 - isp_global_share) + e_isp * isp_global_share

    # Cohort 99.9% SLO error budget burn rate
    slo_budget = 0.001
    budget_30d_min = 30 * 24 * 60 * slo_budget  # 43.2 min
    burn_rate = e_isp / slo_budget
    exhaust_30d_min = budget_30d_min / e_isp
    fast_burn_2pct_sec = (budget_30d_min * 0.02 / e_isp) * 60.0

    # Statistical power for sliced RUM alerting: n=200/min, alarm if >=10 failures (5%)
    n_rum = 200
    k_alarm = 10
    p0_healthy = 0.005
    p1_degraded = 0.10
    rum_fpr = _binom_tail_ge(n_rum, k_alarm, p0_healthy)
    rum_power = _binom_tail_ge(n_rum, k_alarm, p1_degraded)

    # Synthetic multi-probe quorum (5 probes, single-probe false-positive 2%)
    p_probe_fp = 0.02
    fp_1_of_5 = _binom_tail_ge(5, 1, p_probe_fp)
    fp_3_of_5 = _binom_tail_ge(5, 3, p_probe_fp)
    quorum_noise_reduction_x = fp_1_of_5 / fp_3_of_5

    # Localized ASN escape vs Global panic failover impact on 45,000 RPS origin (cold miss 28%)
    c_origin = 45_000.0
    miss_cold = 0.28
    origin_isp_escape = q_isp * miss_cold
    origin_isp_escape_pct = (origin_isp_escape / c_origin) * 100.0
    origin_country_escape = q_country * miss_cold
    origin_country_escape_pct = (origin_country_escape / c_origin) * 100.0
    origin_global_panic = q_global * miss_cold
    origin_global_panic_pct = (origin_global_panic / c_origin) * 100.0

    return {
        "q_global_rps": int(q_global),
        "q_country_rps": int(q_country),
        "q_isp_rps": int(q_isp),
        "isp_global_share_pct": round(isp_global_share * 100.0, 2),
        "q_dropped_rps": round(q_dropped_rps, 1),
        "global_qps_drop_pct": round(global_qps_drop_pct, 2),
        "e_base_pct": round(e_base * 100.0, 2),
        "e_global_mixed_pct": round(e_global_mixed * 100.0, 4),
        "budget_30d_min": round(budget_30d_min, 2),
        "cohort_burn_rate_x": round(burn_rate, 1),
        "exhaust_30d_min": round(exhaust_30d_min, 2),
        "fast_burn_2pct_sec": round(fast_burn_2pct_sec, 1),
        "rum_n_min": n_rum,
        "rum_k_alarm": k_alarm,
        "rum_fpr": float(f"{rum_fpr:.3e}"),
        "rum_power_pct": round(rum_power * 100.0, 2),
        "fp_1_of_5_pct": round(fp_1_of_5 * 100.0, 2),
        "fp_3_of_5_pct": round(fp_3_of_5 * 100.0, 5),
        "quorum_noise_reduction_x": round(quorum_noise_reduction_x, 1),
        "origin_isp_escape_rps": round(origin_isp_escape, 1),
        "origin_isp_escape_pct": round(origin_isp_escape_pct, 2),
        "origin_country_escape_rps": round(origin_country_escape, 1),
        "origin_country_escape_pct": round(origin_country_escape_pct, 2),
        "origin_global_panic_rps": round(origin_global_panic, 1),
        "origin_global_panic_pct": round(origin_global_panic_pct, 2),
    }


def _expected_attempts(p: float, retries: int) -> float:
    return (1.0 - p ** (retries + 1)) / (1.0 - p)


def drill_4_mobile_retry_storm() -> dict:
    """Drill 4: Multi-layer mobile retry storm, thundering herd jitter & client adaptive throttling."""
    q0 = 100_000.0
    c_gw = 160_000.0
    c_gw_safe = c_gw * 0.80
    c_be = 140_000.0
    c_be_safe = c_be * 0.80

    r_cli = 4  # 5 total attempts
    r_gw = 2  # 3 total attempts
    u_refresh = 1.25

    # Blip phase: misaligned timeouts + weak-network loss -> per-hop observed failure/timeout p = 0.35
    p_blip = 0.35
    e_cli_blip = _expected_attempts(p_blip, r_cli)
    e_gw_blip = _expected_attempts(p_blip, r_gw)
    amp_blip_total = e_cli_blip * e_gw_blip * u_refresh
    q_be_blip = q0 * amp_blip_total
    rho_be_blip = q_be_blip / c_be

    # Metastable lock-in phase: p = 0.80 (even without manual user refresh)
    p_lock = 0.80
    e_cli_lock = _expected_attempts(p_lock, r_cli)
    e_gw_lock = _expected_attempts(p_lock, r_gw)
    amp_lock_machine = e_cli_lock * e_gw_lock
    q_be_lock = q0 * amp_lock_machine
    rho_be_lock = q_be_lock / c_be

    # Synchronized thundering herd: 200,000 devices retry in 50ms window vs Full Jitter over 2.0s
    n_devices_burst = 200_000.0
    sync_window_s = 0.05
    jitter_window_s = 2.0
    peak_sync_rps = n_devices_burst / sync_window_s
    peak_sync_gw_x = peak_sync_rps / c_gw
    peak_jitter_rps = n_devices_burst / jitter_window_s
    jitter_reduction_x = peak_sync_rps / peak_jitter_rps

    # Google SRE Ch.21 Client-Side Adaptive Throttling: P_reject = max(0, (req - K*acc)/(req + 1))
    k_sre = 2.0
    n_win = 1000.0
    p_rej_50 = max(0.0, (n_win - k_sre * (0.50 * n_win)) / (n_win + 1.0))
    p_rej_30 = max(0.0, (n_win - k_sre * (0.30 * n_win)) / (n_win + 1.0))
    p_rej_15 = max(0.0, (n_win - k_sre * (0.15 * n_win)) / (n_win + 1.0))

    # Mitigated steady state: single-layer 10% retry budget (r_gw = 0, client budget = 10%)
    budget_amp = 1.10
    q_be_budget = q0 * budget_amp
    rho_be_budget = q_be_budget / c_be

    # Recovery shedding depth required once locked in at p=0.80 to re-enter 80% safe zone
    shed_exit_pct = (1.0 - c_be_safe / q_be_lock) * 100.0
    retry_kill_drop_pct = (1.0 - q0 / q_be_lock) * 100.0

    return {
        "q0_rps": int(q0),
        "c_gw_rps": int(c_gw),
        "c_gw_safe_rps": int(c_gw_safe),
        "c_be_rps": int(c_be),
        "c_be_safe_rps": int(c_be_safe),
        "e_cli_blip": round(e_cli_blip, 4),
        "e_gw_blip": round(e_gw_blip, 4),
        "amp_blip_total": round(amp_blip_total, 4),
        "q_be_blip_rps": round(q_be_blip, 1),
        "rho_be_blip": round(rho_be_blip, 4),
        "e_cli_lock": round(e_cli_lock, 4),
        "e_gw_lock": round(e_gw_lock, 4),
        "amp_lock_machine": round(amp_lock_machine, 4),
        "q_be_lock_rps": round(q_be_lock, 1),
        "rho_be_lock": round(rho_be_lock, 4),
        "peak_sync_rps": int(peak_sync_rps),
        "peak_sync_gw_x": round(peak_sync_gw_x, 1),
        "peak_jitter_rps": int(peak_jitter_rps),
        "jitter_reduction_x": round(jitter_reduction_x, 1),
        "p_rej_acc50_pct": round(p_rej_50 * 100.0, 2),
        "p_rej_acc30_pct": round(p_rej_30 * 100.0, 2),
        "p_rej_acc15_pct": round(p_rej_15 * 100.0, 2),
        "q_be_budget_rps": round(q_be_budget, 1),
        "rho_be_budget": round(rho_be_budget, 4),
        "shed_exit_pct": round(shed_exit_pct, 2),
        "retry_kill_drop_pct": round(retry_kill_drop_pct, 2),
    }


def drill_5_95th_billing_shaving() -> dict:
    """Drill 5: 95th-percentile 5-min billing cliff, 3-tier QoE peak shaving & cloud egress tax."""
    days = 30
    windows_per_hour = 12  # 5-minute intervals
    total_windows = days * 24 * windows_per_hour  # 8,640
    free_windows = int(total_windows * 0.05)  # 432
    free_hours = free_windows / windows_per_hour  # 36.0 h
    billing_rank = free_windows + 1  # 433rd highest window

    b_base_gbps = 800.0
    b_spike_gbps = 1_600.0
    unit_usd_per_gbps = 450.0  # USD 0.45 / Mbps / month

    bill_base_usd = b_base_gbps * unit_usd_per_gbps
    bill_30h_usd = bill_base_usd  # 360 windows <= 432
    bill_37h_usd = b_spike_gbps * unit_usd_per_gbps  # 444 windows > 432
    cliff_penalty_usd = bill_37h_usd - bill_base_usd

    # Traffic breakdown during 1,600 Gbps spike
    b_live = 960.0  # 1080p60/4K @ 4.5 Mbps
    b_vod_prefetch = 400.0  # VOD preload @ 2.5 Mbps
    b_ota = 240.0  # background OTA asset updates

    # 3-tier QoE-aware shaving (triggered at hour 34 watermark)
    shave_ota = b_ota  # defer 100% to off-peak 02:00-06:00 (250 + 240 = 490 < 800 Gbps)
    offpeak_base_gbps = 250.0
    offpeak_with_ota_gbps = offpeak_base_gbps + shave_ota
    shave_prefetch = b_vod_prefetch * 0.40  # trim preload depth 3 -> 1 video (-40%)
    br_1080p = 4.5
    br_720p = 2.625
    abr_drop_ratio = 1.0 - (br_720p / br_1080p)
    shave_live = b_live * abr_drop_ratio
    total_shaved_gbps = shave_ota + shave_prefetch + shave_live
    b_after_shave_gbps = b_spike_gbps - total_shaved_gbps

    # Hidden Cloud Origin Egress Tax when spilling 800 Gbps excess to cold vs warm CDN-B for 35h
    spill_gbps = 800.0
    spill_hours = 35.0
    egress_usd_per_gb = 0.08  # decimal SI GB (1 Gbps = 0.125 GB/s = 450 GB/h)
    gb_per_gbps_hour = 3600.0 / 8.0  # 450.0 GB per Gbps-hour

    miss_cold_b = 0.20
    origin_cold_gbps = spill_gbps * miss_cold_b
    origin_cold_gb_per_h = origin_cold_gbps * gb_per_gbps_hour
    egress_cold_per_h_usd = origin_cold_gb_per_h * egress_usd_per_gb
    egress_cold_35h_usd = egress_cold_per_h_usd * spill_hours

    miss_warm_b = 0.04
    origin_warm_gbps = spill_gbps * miss_warm_b
    origin_warm_gb_per_h = origin_warm_gbps * gb_per_gbps_hour
    egress_warm_per_h_usd = origin_warm_gb_per_h * egress_usd_per_gb
    egress_warm_35h_usd = egress_warm_per_h_usd * spill_hours
    egress_saving_usd = egress_cold_35h_usd - egress_warm_35h_usd

    return {
        "total_windows": total_windows,
        "free_windows": free_windows,
        "free_hours": round(free_hours, 1),
        "billing_rank": billing_rank,
        "b_base_gbps": round(b_base_gbps, 1),
        "b_spike_gbps": round(b_spike_gbps, 1),
        "unit_usd_per_gbps": round(unit_usd_per_gbps, 1),
        "bill_base_usd": int(bill_base_usd),
        "bill_30h_usd": int(bill_30h_usd),
        "bill_37h_usd": int(bill_37h_usd),
        "cliff_penalty_usd": int(cliff_penalty_usd),
        "shave_ota_gbps": round(shave_ota, 1),
        "offpeak_with_ota_gbps": round(offpeak_with_ota_gbps, 1),
        "shave_prefetch_gbps": round(shave_prefetch, 1),
        "abr_drop_pct": round(abr_drop_ratio * 100.0, 2),
        "shave_live_gbps": round(shave_live, 1),
        "total_shaved_gbps": round(total_shaved_gbps, 1),
        "b_after_shave_gbps": round(b_after_shave_gbps, 1),
        "origin_cold_gbps": round(origin_cold_gbps, 1),
        "origin_cold_gb_per_h": round(origin_cold_gb_per_h, 1),
        "egress_cold_per_h_usd": round(egress_cold_per_h_usd, 1),
        "egress_cold_35h_usd": round(egress_cold_35h_usd, 1),
        "origin_warm_gbps": round(origin_warm_gbps, 1),
        "origin_warm_gb_per_h": round(origin_warm_gb_per_h, 1),
        "egress_warm_per_h_usd": round(egress_warm_per_h_usd, 1),
        "egress_warm_35h_usd": round(egress_warm_35h_usd, 1),
        "egress_saving_usd": round(egress_saving_usd, 1),
    }


def compute_all() -> dict:
    return {
        "chapter": "DRILL-02",
        "drill_1": drill_1_cdn_failover_origin(),
        "drill_2": drill_2_cache_poison_purge(),
        "drill_3": drill_3_isp_blackhole_rum(),
        "drill_4": drill_4_mobile_retry_storm(),
        "drill_5": drill_5_95th_billing_shaving(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="DRILL-02 back-of-the-envelope calculations")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args()
    data = compute_all()
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return
    for key in ("drill_1", "drill_2", "drill_3", "drill_4", "drill_5"):
        print(f"=== {key} ===")
        for k, v in data[key].items():
            print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
