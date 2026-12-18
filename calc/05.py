#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-05 (Metastable Control Loops & Runtime).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _binom_tail_ge(n: int, k: int, p: float) -> float:
    """Exact P(X >= k) for X ~ Binomial(n, p)."""
    total = 0.0
    for i in range(k, n + 1):
        total += math.comb(n, i) * (p**i) * ((1.0 - p) ** (n - i))
    return total


def drill_1_retry_metastable() -> dict:
    """Drill 1: Multi-hop retry amplification, metastable lock-in, and recovery shedding depth."""
    q0 = 20_000.0  # external ingress RPS at Edge L1
    c4 = 30_000.0  # bottleneck L4 nominal saturation RPS
    s4_ms = 15.0  # L4 base service time (ms)
    rho0 = q0 / c4
    w0_ms = s4_ms / (1.0 - rho0)

    # 3 upstream hops (L1->L2, L2->L3, L3->L4), each with max_retries = 2 (3 attempts)
    hops = 3
    retries = 2
    max_amp = (1 + retries) ** hops  # 27x
    q_ceiling = q0 * max_amp

    # Trigger: L4 latency triples (15ms -> 45ms), pushing per-hop timeout rate to p = 0.45
    s4_trig_ms = 45.0
    p_trig = 0.45
    e1_trig = 1.0 + p_trig + (p_trig**2)
    amp_trig = e1_trig**hops
    q_eff_trig = q0 * amp_trig
    rho_trig = q_eff_trig / c4
    backlog_per_sec = q_eff_trig - c4
    backlog_20s = backlog_per_sec * 20.0

    # Metastable locked state after 20s trigger clears:
    # Overloaded thrashing cuts L4 useful throughput by 25% (C_over = 22,500 RPS)
    c4_over = c4 * 0.75
    p_lock = 0.35
    e1_lock = 1.0 + p_lock + (p_lock**2)
    amp_lock = e1_lock**hops
    q_eff_lock = q0 * amp_lock
    rho_lock_over = q_eff_lock / c4_over

    # Hysteresis recovery shedding depth: must push L4 arrival below 80% of overloaded goodput (18,000 RPS)
    safe_target_over = c4_over * 0.80
    q_in_max_over = safe_target_over / amp_lock
    shed_pct_over = (1.0 - q_in_max_over / q0) * 100.0

    # Even against 80% of nominal capacity (24,000 RPS) while retries remain active:
    safe_target_nom = c4 * 0.80
    q_in_max_nom = safe_target_nom / amp_lock
    shed_pct_nom = (1.0 - q_in_max_nom / q0) * 100.0

    # Single-layer retry at Edge only + 10% retry budget (A <= 1.10x)
    budget = 0.10
    q_eff_budget = q0 * (1.0 + budget)
    rho_budget = q_eff_budget / c4

    # Google SRE client-side adaptive throttling: P_rej = max(0, (req - K * acc) / (req + 1))
    k_sre = 2.0
    req_win = 20_000.0
    acc_win = 8_000.0
    p_reject_sre = max(0.0, (req_win - k_sre * acc_win) / (req_win + 1.0))
    forwarded_sre = req_win * (1.0 - p_reject_sre)

    return {
        "q0_rps": int(q0),
        "c4_rps": int(c4),
        "rho0": round(rho0, 4),
        "w0_ms": round(w0_ms, 2),
        "max_amp": max_amp,
        "q_ceiling_rps": int(q_ceiling),
        "s4_trig_ms": s4_trig_ms,
        "p_trig": p_trig,
        "e1_trig": round(e1_trig, 4),
        "amp_trig": round(amp_trig, 4),
        "q_eff_trig_rps": round(q_eff_trig, 1),
        "rho_trig": round(rho_trig, 4),
        "backlog_per_sec": round(backlog_per_sec, 1),
        "backlog_20s": round(backlog_20s, 1),
        "c4_over_rps": int(c4_over),
        "p_lock": p_lock,
        "e1_lock": round(e1_lock, 4),
        "amp_lock": round(amp_lock, 4),
        "q_eff_lock_rps": round(q_eff_lock, 1),
        "rho_lock_over": round(rho_lock_over, 4),
        "safe_target_over_rps": int(safe_target_over),
        "q_in_max_over_rps": round(q_in_max_over, 1),
        "shed_pct_over": round(shed_pct_over, 2),
        "q_in_max_nom_rps": round(q_in_max_nom, 1),
        "shed_pct_nom": round(shed_pct_nom, 2),
        "q_eff_budget_rps": int(q_eff_budget),
        "rho_budget": round(rho_budget, 4),
        "p_reject_sre": round(p_reject_sre, 4),
        "forwarded_sre_rps": round(forwarded_sre, 1),
    }


def drill_2_hpa_oscillation() -> dict:
    """Drill 2: Metrics lag + cold-start dead-time driving HPA sawtooth oscillation."""
    q0 = 12_000.0
    q1 = 24_000.0  # 2x burst for 8 minutes
    c_pod_sat = 200.0  # RPS at 100% of 1.0 core request (physical linear cap)
    u_target = 0.60  # target 60% of 1.0 core request -> 120 RPS/Pod
    c_pod_target = c_pod_sat * u_target
    n0 = int(q0 / c_pod_target)  # 100 Pods
    n_opt = int(q1 / c_pod_target)  # 200 Pods

    # Dead-time breakdown (seconds)
    tau_scrape = 30.0  # kubelet/cAdvisor + metrics-server scrape
    tau_sync = 30.0  # HPA sync + rate window lag
    tau_node = 90.0  # Cluster Autoscaler / Karpenter node boot + image pull
    tau_warm = 60.0  # Pod startup + JIT/cache warmup
    t_dead = tau_scrape + tau_sync + tau_node + tau_warm  # 210s (3.5 min)

    # Control-loop natural oscillation period bounds:
    # Integrator/proportional loop with phase lag omega * T_d = pi/2 -> T_osc = 4 * T_d
    # Fast bang-bang / high-gain limit -> T_osc_min = 2 * T_d
    t_osc_quarter_s = 4.0 * t_dead  # 840s (14.0 min)
    t_osc_min_s = 2.0 * t_dead  # 420s (7.0 min)

    # Backlog/dropped requests during 210s dead-time (100 Pods physical cap = 20,000 RPS vs 24,000 RPS)
    cap_n0_sat = n0 * c_pod_sat
    deficit_rps = q1 - cap_n0_sat
    dropped_deadtime = deficit_rps * t_dead

    # K8s HPA formula overshoot when cpu_request=1.0, cpu_limit=2.0:
    # Burst + retry pushes Pod CPU to 1.80 cores = 180% of request
    u_burst = 1.80
    n_hpa_burst = math.ceil(n0 * (u_burst / u_target))  # 300 Pods
    overshoot_pods = n_hpa_burst - n_opt
    overshoot_pct = (n_hpa_burst / n_opt - 1.0) * 100.0

    # Once 300 Pods land at 24k RPS -> 80 RPS/Pod -> 40% CPU
    u_after_land = (q1 / n_hpa_burst) / c_pod_sat
    # When burst ends and traffic returns to 12k RPS -> 40 RPS/Pod -> 20% CPU
    u_after_drop = (q0 / n_hpa_burst) / c_pod_sat

    # Aggressive scale-down bug: stabilizationWindow=30s while traffic dips transiently to 10k RPS
    # or during sawtooth trough at 40% CPU -> cuts down to 200 or 100 Pods right before next wave
    n_down_at_40pct = math.ceil(round(n_hpa_burst * (u_after_land / u_target), 9))

    # Optimized control loop:
    # 1) Warm node pool (pause containers) eliminates 90s node boot
    # 2) Faster 15s metrics pipeline + faster native/snapshot warmup (25s)
    t_dead_opt = 15.0 + 15.0 + 0.0 + 25.0  # 55s
    deadtime_reduction_pct = (1.0 - t_dead_opt / t_dead) * 100.0
    dropped_opt = deficit_rps * t_dead_opt

    # Buffer sizing to survive t_dead_opt without shedding: need 24k / 200 = 120 Pods on standby
    # (20% warm headroom over 100 Pods -> 20 extra Pods vs 100 overshot Pods = 80% less peak waste)
    warm_buffer_pods = math.ceil(q1 / c_pod_sat) - n0  # 120 - 100 = 20 Pods
    waste_saving_vs_overshoot_pct = (1.0 - warm_buffer_pods / overshoot_pods) * 100.0

    # Request-rate (RPS) metric scaling gives exact optimal replicas with 0% overshoot
    n_rps_metric = math.ceil(n0 * ((q1 / n0) / c_pod_target))  # 200 Pods

    # Safe scale-down stabilization window: >= 1.5 * T_dead = 315s (use 300s default + max 10%/60s)
    min_stab_window_s = int(math.ceil(1.5 * t_dead))
    scale_down_step_pods = int(n_hpa_burst * 0.10)  # 30 Pods/min max drain

    return {
        "q0_rps": int(q0),
        "q1_rps": int(q1),
        "n0_pods": n0,
        "n_opt_pods": n_opt,
        "t_dead_s": int(t_dead),
        "t_dead_min": round(t_dead / 60.0, 2),
        "t_osc_quarter_s": int(t_osc_quarter_s),
        "t_osc_quarter_min": round(t_osc_quarter_s / 60.0, 2),
        "t_osc_min_s": int(t_osc_min_s),
        "t_osc_min_min": round(t_osc_min_s / 60.0, 2),
        "cap_n0_sat_rps": int(cap_n0_sat),
        "deficit_rps": int(deficit_rps),
        "dropped_deadtime": int(dropped_deadtime),
        "u_burst": u_burst,
        "n_hpa_burst": n_hpa_burst,
        "overshoot_pods": overshoot_pods,
        "overshoot_pct": round(overshoot_pct, 2),
        "u_after_land": round(u_after_land, 4),
        "u_after_drop": round(u_after_drop, 4),
        "n_down_at_40pct": n_down_at_40pct,
        "t_dead_opt_s": int(t_dead_opt),
        "deadtime_reduction_pct": round(deadtime_reduction_pct, 2),
        "dropped_opt": int(dropped_opt),
        "warm_buffer_pods": warm_buffer_pods,
        "waste_saving_vs_overshoot_pct": round(waste_saving_vs_overshoot_pct, 2),
        "n_rps_metric": n_rps_metric,
        "min_stab_window_s": min_stab_window_s,
        "scale_down_step_pods": scale_down_step_pods,
    }


def drill_3_circuit_breaker_herd() -> dict:
    """Drill 3: Distributed circuit-breaker false trips and Half-Open thundering herd."""
    u_upstreams = 200  # upstream API Gateway instances
    q_per_up = 120.0
    q0 = u_upstreams * q_per_up  # 24,000 RPS
    m_down = 40  # downstream Risk Service instances
    c_down_warm = 40_000.0  # 1,000 RPS/instance warm
    c_down_cold = 8_000.0  # degraded / cold-cache recovery capacity (20% of warm)

    # Misconfigured local breaker: fixed waitDuration=30s (0 jitter), permittedHalfOpen=50
    probes_per_up_bad = 50
    sync_window_s = 1.0  # all 200 upstreams tripped within 1s
    q_probe_herd = (u_upstreams * probes_per_up_bad) / sync_window_s  # 10,000 RPS
    herd_overload_pct = (q_probe_herd / c_down_cold) * 100.0  # 125.0%

    # Worst case: snap-to-closed after 1st probe succeeds -> full 24k RPS into 8k cold downstream
    snap_overload_pct = (q0 / c_down_cold) * 100.0  # 300.0%

    # Binomial false-trip math on slowCallRateThreshold = 30% with baseline p_slow = 0.08
    p_slow_base = 0.08
    n_small = 10
    k_small = 3  # >= 30% of 10
    p_false_single_10 = _binom_tail_ge(n_small, k_small, p_slow_base)
    exp_false_fleet_10 = u_upstreams * p_false_single_10
    p_any_false_fleet_10 = 1.0 - (1.0 - p_false_single_10) ** u_upstreams

    n_large = 100
    k_large = 30  # >= 30% of 100
    p_false_single_100 = _binom_tail_ge(n_large, k_large, p_slow_base)
    p_any_false_fleet_100 = 1.0 - (1.0 - p_false_single_100) ** u_upstreams

    # Mitigated Half-Open: uniform jitter [20s, 40s] (spread=20s) + permittedHalfOpen=5
    jitter_spread_s = 20.0
    probes_per_up_good = 5
    q_probe_jitter = (u_upstreams * probes_per_up_good) / jitter_spread_s  # 50 RPS
    probe_reduction_factor = q_probe_herd / q_probe_jitter  # 200x
    probe_cold_share_pct = (q_probe_jitter / c_down_cold) * 100.0  # 0.625%

    # Slow-start linear ramp from 10% to 100% over 60s when transitioning to CLOSED
    q_ramp_start = q0 * 0.10  # 2,400 RPS (30% of cold capacity)
    ramp_start_cold_util_pct = (q_ramp_start / c_down_cold) * 100.0

    return {
        "u_upstreams": u_upstreams,
        "q0_rps": int(q0),
        "c_down_warm_rps": int(c_down_warm),
        "c_down_cold_rps": int(c_down_cold),
        "probes_per_up_bad": probes_per_up_bad,
        "q_probe_herd_rps": round(q_probe_herd, 1),
        "herd_overload_pct": round(herd_overload_pct, 2),
        "snap_overload_pct": round(snap_overload_pct, 2),
        "p_slow_base": p_slow_base,
        "p_false_single_10_pct": round(p_false_single_10 * 100.0, 2),
        "exp_false_fleet_10": round(exp_false_fleet_10, 2),
        "p_any_false_fleet_10_pct": round(p_any_false_fleet_10 * 100.0, 2),
        "p_false_single_100": f"{p_false_single_100:.2e}",
        "p_any_false_fleet_100": f"{p_any_false_fleet_100:.2e}",
        "jitter_spread_s": int(jitter_spread_s),
        "probes_per_up_good": probes_per_up_good,
        "q_probe_jitter_rps": round(q_probe_jitter, 1),
        "probe_reduction_factor": round(probe_reduction_factor, 1),
        "probe_cold_share_pct": round(probe_cold_share_pct, 3),
        "q_ramp_start_rps": int(q_ramp_start),
        "ramp_start_cold_util_pct": round(ramp_start_cold_util_pct, 2),
    }


def drill_4_deadline_propagation() -> dict:
    """Drill 4: Missing deadline propagation causing zombie-work livelock + fan-out tail amplification."""
    t_gw_ms = 200.0  # Gateway hard timeout
    t_b_to_c_ms = 1000.0  # Misconfigured static timeout B->C
    l_a_norm = 20.0
    l_b_norm = 30.0
    l_c_norm = 40.0
    l_total_norm = l_a_norm + l_b_norm + l_c_norm  # 90ms

    q0 = 10_000.0
    c_workers = 480  # Service C worker slots
    c_cap_rps = c_workers / (l_c_norm / 1000.0)  # 12,000 RPS

    # Degradation in Service A: 65% slow (180ms -> only 20ms left < 70ms B+C), 35% fast (30ms -> 170ms left)
    frac_slow = 0.65
    frac_fast = 1.0 - frac_slow
    l_a_slow = 180.0
    l_a_fast = 30.0
    rem_slow_ms = t_gw_ms - l_a_slow  # 20ms < 70ms
    rem_fast_ms = t_gw_ms - l_a_fast  # 170ms > 70ms

    # Gateway retries 50% of timed-out slow requests once
    gw_retry_frac = 0.50
    q_in_retry = q0 * (1.0 + frac_slow * gw_retry_frac)  # 13,250 RPS
    rho_c_no_prop = q_in_retry / c_cap_rps  # 110.42% -> queues diverge!
    zombie_rps_no_prop = q_in_retry * frac_slow  # 8,612.5 RPS zombie
    salvageable_rps_base = q0 * frac_fast  # 3,500 RPS good work
    # Under livelock saturation when C hits B->C 1000ms timeout:
    c_livelock_rps = c_workers / (t_b_to_c_ms / 1000.0)  # 480 RPS (all expired!)
    goodput_no_prop = 0.0

    # With Deadline Propagation + min-viable-budget gate (skip B->C when D_rem < 50ms):
    # Slow requests short-circuit at A; only 35% fast requests reach C
    q_c_prop_with_retry = q_in_retry * frac_fast  # 4,637.5 RPS
    rho_c_prop_with_retry = q_c_prop_with_retry / c_cap_rps  # 38.65%
    q_c_prop_no_retry = q0 * frac_fast  # 3,500 RPS
    rho_c_prop_no_retry = q_c_prop_no_retry / c_cap_rps  # 29.17%
    w_c_prop_ms = l_c_norm / (1.0 - rho_c_prop_with_retry)  # 65.2ms (30+30+65.2=125.2ms < 200ms)
    total_fast_e2e_ms = l_a_fast + l_b_norm + w_c_prop_ms

    # Fan-out tail-latency amplification (Dean & Barroso, The Tail at Scale)
    p_shard_p99 = 0.01
    p_fanout_20 = 1.0 - (1.0 - p_shard_p99) ** 20
    p_fanout_50 = 1.0 - (1.0 - p_shard_p99) ** 50
    # Hedged request triggered at P95 (adds 5% extra load, independent tail prob drops to p^2 = 0.0001)
    p_hedged_20 = 1.0 - (1.0 - p_shard_p99**2) ** 20
    hedged_improvement = p_fanout_20 / p_hedged_20

    return {
        "t_gw_ms": int(t_gw_ms),
        "l_total_norm_ms": int(l_total_norm),
        "q0_rps": int(q0),
        "c_workers": c_workers,
        "c_cap_rps": int(c_cap_rps),
        "rem_slow_ms": int(rem_slow_ms),
        "rem_fast_ms": int(rem_fast_ms),
        "q_in_retry_rps": round(q_in_retry, 1),
        "rho_c_no_prop": round(rho_c_no_prop, 4),
        "zombie_rps_no_prop": round(zombie_rps_no_prop, 1),
        "salvageable_rps_base": int(salvageable_rps_base),
        "c_livelock_rps": round(c_livelock_rps, 1),
        "goodput_no_prop_rps": goodput_no_prop,
        "q_c_prop_with_retry_rps": round(q_c_prop_with_retry, 1),
        "rho_c_prop_with_retry": round(rho_c_prop_with_retry, 4),
        "q_c_prop_no_retry_rps": round(q_c_prop_no_retry, 1),
        "rho_c_prop_no_retry": round(rho_c_prop_no_retry, 4),
        "w_c_prop_ms": round(w_c_prop_ms, 2),
        "total_fast_e2e_ms": round(total_fast_e2e_ms, 2),
        "p_fanout_20_pct": round(p_fanout_20 * 100.0, 2),
        "p_fanout_50_pct": round(p_fanout_50 * 100.0, 2),
        "p_hedged_20_pct": round(p_hedged_20 * 100.0, 3),
        "hedged_improvement_x": round(hedged_improvement, 1),
    }


def drill_5_canary_statistical_power() -> dict:
    """Drill 5: Canary statistical power, peeking FWER, per-Pod stress parity, and error budget."""
    q_prod = 10_000.0
    n_pods_prod = 100
    rps_per_pod_prod = q_prod / n_pods_prod  # 100 RPS/Pod

    # Misconfigured 1% canary across 2 Pods for 5 min
    canary_frac = 0.01
    n_pods_canary = 2
    q_canary = q_prod * canary_frac  # 100 RPS
    rps_per_pod_canary = q_canary / n_pods_canary  # 50 RPS/Pod (< 80 RPS mutex threshold!)
    window_s = 300.0  # 5 min
    n_samples_5m = int(q_canary * window_s)  # 30,000 requests

    # Defect A: baseline p0 = 0.10% (0.001) -> p1 = 0.15% (0.0015), delta = +0.05%
    p0 = 0.0010
    p1 = 0.0015
    delta = p1 - p0
    exp_err_h0 = n_samples_5m * p0  # 30.0
    exp_err_h1 = n_samples_5m * p1  # 45.0

    z_alpha2 = 1.959963984540054  # two-sided alpha = 0.05
    z_beta = 0.8416212335729143  # power = 80%

    # 1) One-sample vs known baseline p0
    n_req_1s = math.ceil(
        (
            (
                z_alpha2 * math.sqrt(p0 * (1.0 - p0))
                + z_beta * math.sqrt(p1 * (1.0 - p1))
            )
            / delta
        )
        ** 2
    )

    # 2) Equal two-sample Canary vs Baseline-Canary (1:1 comparison)
    p_bar = 0.5 * (p0 + p1)
    n_req_2s = math.ceil(
        (
            (
                z_alpha2 * math.sqrt(2.0 * p_bar * (1.0 - p_bar))
                + z_beta * math.sqrt(p0 * (1.0 - p0) + p1 * (1.0 - p1))
            )
            / delta
        )
        ** 2
    )

    # Actual statistical power of 1:1 test at n = 30,000
    se0_30k = math.sqrt(2.0 * p_bar * (1.0 - p_bar) / n_samples_5m)
    se1_30k = math.sqrt((p0 * (1.0 - p0) + p1 * (1.0 - p1)) / n_samples_5m)
    crit_diff = z_alpha2 * se0_30k
    power_30k = 1.0 - _norm_cdf((crit_diff - delta) / se1_30k)
    miss_prob_30k = 1.0 - power_30k

    # Multiple metrics testing inflation: 10 independent metrics at alpha = 0.05 without correction
    m_metrics = 10
    fwer_10 = 1.0 - (1.0 - 0.05) ** m_metrics  # 40.13%

    # Load-proportional stressed single-Pod canary: 1.3% traffic (130 RPS) to 1 Canary Pod (>80 RPS lock!)
    q_stress_canary = 130.0  # 1.3x prod RPS/Pod
    t_req_2s_at_130_s = n_req_2s / q_stress_canary  # 603.0s (~10.05 min)
    # Ring-1 5% canary (500 RPS across 5 Pods at 100 RPS/Pod):
    q_ring1 = 500.0
    t_req_2s_at_500_s = n_req_2s / q_ring1  # 156.8s (~2.61 min)

    # Blast radius comparison if Defect B (20% 5xx above 80 RPS/Pod) hits 100% prod for 10 min
    # against a 99.85% monthly SLO (0.15% total - 0.10% steady baseline = 0.05% remaining change error budget)
    monthly_reqs = q_prod * 30.0 * 86_400.0  # 25.92B
    monthly_budget_rem = monthly_reqs * 0.0005  # 12,960,000 remaining change bad requests
    bad_prod_10m = q_prod * 600.0 * 0.20  # 1,200,000 bad requests
    budget_burn_prod_pct = (bad_prod_10m / monthly_budget_rem) * 100.0  # 9.26%
    # Versus caught in 30s on 1 stressed Canary Pod (130 RPS, 20% 5xx):
    bad_canary_30s = q_stress_canary * 30.0 * 0.20  # 780 bad requests
    budget_burn_canary_pct = (bad_canary_30s / monthly_budget_rem) * 100.0  # 0.006%
    blast_reduction_x = bad_prod_10m / bad_canary_30s  # 1538.5x

    return {
        "q_prod_rps": int(q_prod),
        "rps_per_pod_prod": int(rps_per_pod_prod),
        "q_canary_rps": int(q_canary),
        "rps_per_pod_canary": int(rps_per_pod_canary),
        "n_samples_5m": n_samples_5m,
        "exp_err_h0": round(exp_err_h0, 1),
        "exp_err_h1": round(exp_err_h1, 1),
        "n_req_1s": n_req_1s,
        "n_req_2s": n_req_2s,
        "power_30k_pct": round(power_30k * 100.0, 2),
        "miss_prob_30k_pct": round(miss_prob_30k * 100.0, 2),
        "fwer_10_pct": round(fwer_10 * 100.0, 2),
        "q_stress_canary_rps": int(q_stress_canary),
        "t_req_2s_at_130_s": round(t_req_2s_at_130_s, 1),
        "t_req_2s_at_130_min": round(t_req_2s_at_130_s / 60.0, 2),
        "t_req_2s_at_500_s": round(t_req_2s_at_500_s, 1),
        "t_req_2s_at_500_min": round(t_req_2s_at_500_s / 60.0, 2),
        "bad_prod_10m": int(bad_prod_10m),
        "budget_burn_prod_pct": round(budget_burn_prod_pct, 2),
        "bad_canary_30s": int(bad_canary_30s),
        "budget_burn_canary_pct": round(budget_burn_canary_pct, 4),
        "blast_reduction_x": round(blast_reduction_x, 1),
    }


def compute_all() -> dict:
    return {
        "drill_1": drill_1_retry_metastable(),
        "drill_2": drill_2_hpa_oscillation(),
        "drill_3": drill_3_circuit_breaker_herd(),
        "drill_4": drill_4_deadline_propagation(),
        "drill_5": drill_5_canary_statistical_power(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="DRILL-05 back-of-the-envelope calculations.")
    parser.add_argument("--json", action="store_true", help="Output structured JSON.")
    args = parser.parse_args()
    data = compute_all()
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    for key, vals in data.items():
        print(f"=== {key} ===")
        for k, v in vals.items():
            print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
