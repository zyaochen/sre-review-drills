#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-09 (Facility Power, Thermal & Physical Common-Cause).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def drill_1_2n_rack_power_shed() -> dict:
    """Drill 1: 2N single-feed loss, NEC 80% ceiling, PSU efficiency drop, breaker trip & shedding."""
    n_racks = 40
    p_breaker_kw = 20.0  # per-PDU branch breaker nominal active rating
    nec_ratio = 0.80  # NEC continuous load limit
    p_cont_kw = p_breaker_kw * nec_ratio  # 16.0 kW
    safe_2n_per_feed_kw = p_cont_kw / 2.0  # 8.0 kW (40% of breaker nameplate)
    safe_2n_pct = (safe_2n_per_feed_kw / p_breaker_kw) * 100.0  # 40.0%

    # Rack workload mix (nominal AC draw under balanced 2N dual-PSU operation)
    tier0_kw = 6 * 1.35  # 8.10 kW (6 stateful/gateway nodes)
    tier1_kw = 6 * 1.25  # 7.50 kW (6 stateless compute nodes)
    tier2_kw = 4 * 1.60  # 6.40 kW (4 batch/offline nodes)
    p_rack_normal_kw = tier0_kw + tier1_kw + tier2_kw  # 22.00 kW
    p_feed_normal_kw = p_rack_normal_kw / 2.0  # 11.00 kW
    feed_normal_pct = (p_feed_normal_kw / p_breaker_kw) * 100.0  # 55.0%

    # Single-feed takeover with PSU efficiency drop from 94% (50% load) to 91% (100% load)
    eta_dual = 0.94
    eta_single = 0.91
    psu_factor = eta_dual / eta_single  # 1.032967...
    p_dc_kw = p_rack_normal_kw * eta_dual  # 20.68 kW
    p_b_takeover_kw = p_dc_kw / eta_single  # 22.7253 kW
    b_overload_pct = (p_b_takeover_kw / p_breaker_kw) * 100.0  # 113.63%
    b_vs_nec_pct = (p_b_takeover_kw / p_cont_kw) * 100.0  # 142.03%
    excess_over_nec_kw = p_b_takeover_kw - p_cont_kw  # 6.7253 kW

    # Illustrative inverse-time thermal breaker trip curve: t_trip = K_cb / ((I/I_n)^2 - 1)
    k_cb = 120.0
    ratio_steady = p_b_takeover_kw / p_breaker_kw
    t_trip_steady_sec = k_cb / (ratio_steady**2 - 1.0)
    ratio_spike = 1.35  # 27.0 kW transient workload / fan surge
    t_trip_spike_sec = k_cb / (ratio_spike**2 - 1.0)

    # Option A: Shed Tier-2 batch nodes only
    p_b_after_tier2_kw = (tier0_kw + tier1_kw) * psu_factor  # 16.1143 kW
    b_after_tier2_pct = (p_b_after_tier2_kw / p_breaker_kw) * 100.0  # 80.57%

    # Option B: Shed Tier-2 + 20% RAPL power cap on Tier-1 stateless nodes
    tier1_capped_kw = tier1_kw * 0.80  # 6.00 kW
    p_b_after_opt_b_kw = (tier0_kw + tier1_capped_kw) * psu_factor  # 14.5648 kW
    b_after_opt_b_pct = (p_b_after_opt_b_kw / p_breaker_kw) * 100.0  # 72.82%
    opt_b_headroom_kw = p_cont_kw - p_b_after_opt_b_kw  # 1.4352 kW

    # Hall-wide totals (40 racks)
    hall_normal_kw = n_racks * p_rack_normal_kw
    hall_b_takeover_kw = n_racks * p_b_takeover_kw
    hall_nec_limit_kw = n_racks * p_cont_kw
    hall_opt_b_kw = n_racks * p_b_after_opt_b_kw

    return {
        "n_racks": n_racks,
        "p_breaker_kw": p_breaker_kw,
        "p_cont_kw": p_cont_kw,
        "safe_2n_per_feed_kw": safe_2n_per_feed_kw,
        "safe_2n_pct": round(safe_2n_pct, 2),
        "p_rack_normal_kw": round(p_rack_normal_kw, 2),
        "p_feed_normal_kw": round(p_feed_normal_kw, 2),
        "feed_normal_pct": round(feed_normal_pct, 2),
        "psu_factor": round(psu_factor, 4),
        "p_dc_kw": round(p_dc_kw, 2),
        "p_b_takeover_kw": round(p_b_takeover_kw, 2),
        "b_overload_pct": round(b_overload_pct, 2),
        "b_vs_nec_pct": round(b_vs_nec_pct, 2),
        "excess_over_nec_kw": round(excess_over_nec_kw, 2),
        "t_trip_steady_sec": round(t_trip_steady_sec, 1),
        "t_trip_steady_min": round(t_trip_steady_sec / 60.0, 2),
        "t_trip_spike_sec": round(t_trip_spike_sec, 1),
        "t_trip_spike_min": round(t_trip_spike_sec / 60.0, 2),
        "p_b_after_tier2_kw": round(p_b_after_tier2_kw, 2),
        "b_after_tier2_pct": round(b_after_tier2_pct, 2),
        "p_b_after_opt_b_kw": round(p_b_after_opt_b_kw, 2),
        "b_after_opt_b_pct": round(b_after_opt_b_pct, 2),
        "opt_b_headroom_kw": round(opt_b_headroom_kw, 2),
        "hall_normal_kw": round(hall_normal_kw, 1),
        "hall_b_takeover_kw": round(hall_b_takeover_kw, 1),
        "hall_nec_limit_kw": round(hall_nec_limit_kw, 1),
        "hall_opt_b_kw": round(hall_opt_b_kw, 1),
    }


def drill_2_ups_peukert_countdown() -> dict:
    """Drill 2: Utility loss + generator paralleling failure, Peukert battery derating & PONR."""
    p_rated_kw = 1_000.0
    t_nom_min = 15.0  # nominal VRLA runtime at rated load, SOH=100%
    peukert_k = 1.25  # typical VRLA Peukert exponent
    eta_inv_nom = 0.95
    eta_inv_act = 0.94
    soh = 0.80  # 3.5-year-old VRLA bank State of Health
    lvd_margin = 0.90  # retain 10% safety margin before hard LVD cliff

    p_actual_kw = 1_150.0  # 115% load creep
    p_dc_nom_kw = p_rated_kw / eta_inv_nom
    p_dc_act_kw = p_actual_kw / eta_inv_act
    i_ratio = p_dc_act_kw / p_dc_nom_kw  # 1.1622

    # Linear naive estimate vs Peukert nonlinear estimate
    t_linear_new_min = t_nom_min / i_ratio
    t_peukert_new_min = t_nom_min * ((1.0 / i_ratio) ** peukert_k)
    t_hard_lvd_min = t_peukert_new_min * soh
    t_safe_lvd_min = t_hard_lvd_min * lvd_margin

    # Orderly shutdown budget (sec)
    t_drain_sec = 60.0
    dirty_gib = 48.0
    flush_gib_s = 0.80
    t_flush_sec = dirty_gib / flush_gib_s + 30.0  # 60s flush + 30s quorum freeze = 90s
    t_compute_halt_sec = 90.0
    t_storage_halt_sec = 90.0
    t_shutdown_sec = t_drain_sec + t_flush_sec + t_compute_halt_sec + t_storage_halt_sec  # 330s
    t_shutdown_min = t_shutdown_sec / 60.0  # 5.50 min

    # Decision at t = 3.0 min (180 s) after Gen-2 crank failure + Gen-3 sync failures
    t_decision_min = 3.0
    ponr_no_shed_min = t_safe_lvd_min - t_shutdown_min
    slack_at_3min_sec = (ponr_no_shed_min - t_decision_min) * 60.0
    rem_if_wait_5min_hard_min = t_hard_lvd_min - (t_decision_min + 5.0)
    rem_if_wait_5min_safe_min = t_safe_lvd_min - (t_decision_min + 5.0)

    # Proactive shedding at t = 2.0 min: cut 45% non-critical IT load
    t_shed_min = 2.0
    shed_frac = 0.45
    p_shed_kw = p_actual_kw * (1.0 - shed_frac)  # 632.5 kW
    p_dc_shed_kw = p_shed_kw / eta_inv_nom  # inverter back to 95% efficiency
    i_ratio_shed = p_dc_shed_kw / p_dc_nom_kw  # 0.6325

    cap_used_frac = t_shed_min / t_hard_lvd_min
    cap_rem_frac = 1.0 - cap_used_frac
    t_full_shed_hard_min = t_nom_min * ((1.0 / i_ratio_shed) ** peukert_k) * soh
    t_rem_shed_hard_min = cap_rem_frac * t_full_shed_hard_min
    t_total_shed_hard_min = t_shed_min + t_rem_shed_hard_min
    t_total_shed_safe_min = t_shed_min + (lvd_margin - cap_used_frac) * t_full_shed_hard_min
    ponr_with_shed_min = t_total_shed_safe_min - t_shutdown_min
    extra_hard_time_min = t_total_shed_hard_min - t_hard_lvd_min
    peukert_boost_ratio = (i_ratio / i_ratio_shed) ** peukert_k

    return {
        "p_rated_kw": p_rated_kw,
        "p_actual_kw": p_actual_kw,
        "i_ratio": round(i_ratio, 4),
        "t_linear_new_min": round(t_linear_new_min, 2),
        "t_peukert_new_min": round(t_peukert_new_min, 2),
        "t_hard_lvd_min": round(t_hard_lvd_min, 2),
        "t_hard_lvd_sec": round(t_hard_lvd_min * 60.0, 1),
        "t_safe_lvd_min": round(t_safe_lvd_min, 2),
        "t_safe_lvd_sec": round(t_safe_lvd_min * 60.0, 1),
        "t_shutdown_sec": int(t_shutdown_sec),
        "t_shutdown_min": round(t_shutdown_min, 2),
        "ponr_no_shed_min": round(ponr_no_shed_min, 2),
        "slack_at_3min_sec": round(slack_at_3min_sec, 1),
        "rem_if_wait_5min_hard_min": round(rem_if_wait_5min_hard_min, 2),
        "rem_if_wait_5min_safe_min": round(rem_if_wait_5min_safe_min, 2),
        "p_shed_kw": round(p_shed_kw, 1),
        "i_ratio_shed": round(i_ratio_shed, 4),
        "cap_used_at_2min_pct": round(cap_used_frac * 100.0, 2),
        "t_full_shed_hard_min": round(t_full_shed_hard_min, 2),
        "t_total_shed_hard_min": round(t_total_shed_hard_min, 2),
        "t_total_shed_safe_min": round(t_total_shed_safe_min, 2),
        "ponr_with_shed_min": round(ponr_with_shed_min, 2),
        "extra_hard_time_min": round(extra_hard_time_min, 2),
        "peukert_boost_ratio": round(peukert_boost_ratio, 2),
    }


def drill_3_thermal_ride_through() -> dict:
    """Drill 3: Cooling loss thermal time constant, air vs liquid GPU pod, power cap & buffer tank."""
    # Zone A: Air-cooled hall (100 racks x 12 kW = 1,200 kW)
    p_air_hall_kw = 1_200.0
    v_air_m3 = 3_000.0
    rho_air = 1.18  # kg/m^3
    cp_air = 1.005  # kJ/(kg*K)
    c_air_kj_k = v_air_m3 * rho_air * cp_air  # 3,557.7 kJ/K

    v_water_a_m3 = 25.0  # chilled-water secondary loop + buffer
    rho_water = 997.0
    cp_water = 4.184
    c_water_a_kj_k = v_water_a_m3 * rho_water * cp_water  # 104,286.2 kJ/K
    c_total_a_kj_k = c_air_kj_k + c_water_a_kj_k  # 107,843.9 kJ/K

    slope_a_pump_k_s = p_air_hall_kw / c_total_a_kj_k
    slope_a_pump_c_min = slope_a_pump_k_s * 60.0
    t_a_to_27_min = (27.0 - 22.0) / slope_a_pump_c_min  # ASHRAE A1 max
    t_a_to_32_min = (32.0 - 22.0) / slope_a_pump_c_min  # ASHRAE A2 max
    t_a_to_38_min = (38.0 - 22.0) / slope_a_pump_c_min  # hardware trip

    # Zone A if secondary pumps NOT on UPS (air-only adiabatic rise)
    slope_a_nopump_k_s = p_air_hall_kw / c_air_kj_k
    slope_a_nopump_c_min = slope_a_nopump_k_s * 60.0
    t_a_nopump_to_38_sec = (38.0 - 22.0) / slope_a_nopump_k_s

    # Zone B: Direct-to-chip liquid-cooled AI GPU pod (16 racks x 80 kW = 1,280 kW; 75% liquid = 960 kW)
    p_gpu_total_kw = 1_280.0
    p_liq_kw = p_gpu_total_kw * 0.75  # 960.0 kW
    v_cdu_m3 = 0.60  # 600 L PG25 secondary loop without buffer tank
    rho_pg25 = 1_020.0
    cp_pg25 = 3.90
    c_cdu_kj_k = v_cdu_m3 * rho_pg25 * cp_pg25  # 2,386.8 kJ/K

    slope_b_k_s = p_liq_kw / c_cdu_kj_k  # 0.4022 K/s
    slope_b_c_min = slope_b_k_s * 60.0  # 24.13 C/min
    t_b_base_c = 32.0
    t_b_throttle_c = 45.0
    t_b_trip_c = 52.0
    t_b_to_throttle_sec = (t_b_throttle_c - t_b_base_c) / slope_b_k_s
    t_b_to_trip_sec = (t_b_trip_c - t_b_base_c) / slope_b_k_s

    # Stagnant cold-plate failure (CDU pump stops): 32 L coolant in cold plates + 128 kg copper
    c_stagnant_kj_k = 0.032 * rho_pg25 * cp_pg25 + 128.0 * 0.385  # 176.57 kJ/K
    slope_stagnant_k_s = p_liq_kw / c_stagnant_kj_k
    t_stagnant_to_trip_sec = (t_b_trip_c - t_b_base_c) / slope_stagnant_k_s

    # Mitigation 1: 50% GPU Power Cap (700 W -> 350 W, P ~ f^2.4)
    gamma = 2.4
    cap_ratio = 0.50
    perf_retained_pct = (cap_ratio ** (1.0 / gamma)) * 100.0  # 74.92%
    t_b_cap50_throttle_sec = t_b_to_throttle_sec / cap_ratio
    t_b_cap50_trip_sec = t_b_to_trip_sec / cap_ratio

    # Mitigation 2: Pause training within 15 s -> idle floor 12% TDP (115.2 kW)
    t_react_sec = 15.0
    temp_at_15s_c = t_b_base_c + slope_b_k_s * t_react_sec
    p_idle_kw = p_liq_kw * 0.12  # 115.2 kW
    slope_idle_k_s = p_idle_kw / c_cdu_kj_k
    t_rem_idle_sec = (t_b_trip_c - temp_at_15s_c) / slope_idle_k_s
    t_total_idle_min = (t_react_sec + t_rem_idle_sec) / 60.0

    # Long-term buffer tank sizing for 6-min (360 s) full-load ride-through (Delta T = 15 C)
    t_target_sec = 360.0
    dt_target_c = 15.0
    v_buf_total_m3 = (p_liq_kw * t_target_sec) / (rho_pg25 * cp_pg25 * dt_target_c)
    v_buf_add_m3 = v_buf_total_m3 - v_cdu_m3

    return {
        "c_air_kj_k": round(c_air_kj_k, 1),
        "c_water_a_kj_k": round(c_water_a_kj_k, 1),
        "c_total_a_kj_k": round(c_total_a_kj_k, 1),
        "slope_a_pump_c_min": round(slope_a_pump_c_min, 3),
        "t_a_to_27_min": round(t_a_to_27_min, 2),
        "t_a_to_32_min": round(t_a_to_32_min, 2),
        "t_a_to_38_min": round(t_a_to_38_min, 2),
        "slope_a_nopump_c_min": round(slope_a_nopump_c_min, 2),
        "t_a_nopump_to_38_sec": round(t_a_nopump_to_38_sec, 1),
        "p_liq_kw": round(p_liq_kw, 1),
        "c_cdu_kj_k": round(c_cdu_kj_k, 1),
        "slope_b_k_s": round(slope_b_k_s, 4),
        "slope_b_c_min": round(slope_b_c_min, 2),
        "t_b_to_throttle_sec": round(t_b_to_throttle_sec, 1),
        "t_b_to_trip_sec": round(t_b_to_trip_sec, 1),
        "c_stagnant_kj_k": round(c_stagnant_kj_k, 1),
        "slope_stagnant_k_s": round(slope_stagnant_k_s, 2),
        "t_stagnant_to_trip_sec": round(t_stagnant_to_trip_sec, 1),
        "perf_retained_at_50pct_cap_pct": round(perf_retained_pct, 2),
        "t_b_cap50_throttle_sec": round(t_b_cap50_throttle_sec, 1),
        "t_b_cap50_trip_sec": round(t_b_cap50_trip_sec, 1),
        "temp_at_15s_c": round(temp_at_15s_c, 2),
        "p_idle_kw": round(p_idle_kw, 1),
        "t_rem_idle_sec": round(t_rem_idle_sec, 1),
        "t_total_idle_min": round(t_total_idle_min, 2),
        "v_buf_total_m3": round(v_buf_total_m3, 2),
        "v_buf_add_m3": round(v_buf_add_m3, 2),
        "v_buf_add_liters": int(round(v_buf_add_m3 * 1000.0)),
    }


def drill_4_physical_common_cause() -> dict:
    """Drill 4: Metro active-active shared substation & fiber conduit Beta-Factor CCF collapse."""
    mins_per_year = 365.0 * 24.0 * 60.0  # 525,600 min/yr
    slo_avail = 0.99995  # 99.995% -> 26.28 min/yr
    slo_budget_min = (1.0 - slo_avail) * mins_per_year

    # Single Tier-III DC unavailability and metro DCI fiber path unavailability
    q_dc = 1.8e-4  # 99.982% -> 94.61 min/yr
    q_link = 1.0e-3  # 99.900% -> 525.60 min/yr

    # Naive independence calculations
    u_dc_indep = q_dc**2
    u_link_indep = q_link**2
    u_total_indep = u_dc_indep + u_link_indep

    # Beta-Factor CCF model: shared 220kV substation (beta_pwr=0.12), shared bridge conduit (beta_fiber=0.35)
    beta_pwr = 0.12
    beta_fiber = 0.35
    u_dc_ccf = beta_pwr * q_dc + ((1.0 - beta_pwr) * q_dc) ** 2
    u_link_ccf = beta_fiber * q_link + ((1.0 - beta_fiber) * q_link) ** 2
    u_total_ccf = u_dc_ccf + u_link_ccf

    dc_amp_ratio = u_dc_ccf / u_dc_indep
    link_amp_ratio = u_link_ccf / u_link_indep
    budget_overrun_ratio = (u_total_ccf * mins_per_year) / slo_budget_min

    # Remediated architecture: true physical diversity (beta_pwr=0.005, beta_fiber=0.005) + 3rd witness
    beta_fixed = 0.005
    u_dc_fixed = beta_fixed * q_dc + ((1.0 - beta_fixed) * q_dc) ** 2
    u_link_fixed = beta_fixed * q_link + ((1.0 - beta_fixed) * q_link) ** 2
    u_total_fixed = u_dc_fixed + u_link_fixed
    fixed_margin_ratio = slo_budget_min / (u_total_fixed * mins_per_year)

    # OTDR optical propagation check (n = 1.468, c = 299,792.458 km/s)
    v_fiber_km_s = 299_792.458 / 1.468  # 204,218.3 km/s
    len_a_km = 19.0
    len_b_km = 26.0
    rtt_a_ms = (2.0 * len_a_km / v_fiber_km_s) * 1000.0
    rtt_b_ms = (2.0 * len_b_km / v_fiber_km_s) * 1000.0

    return {
        "slo_budget_min": round(slo_budget_min, 2),
        "single_dc_down_min": round(q_dc * mins_per_year, 2),
        "single_link_down_min": round(q_link * mins_per_year, 2),
        "u_dc_indep": round(u_dc_indep, 12),
        "dc_indep_down_sec": round(u_dc_indep * mins_per_year * 60.0, 4),
        "u_link_indep": round(u_link_indep, 9),
        "link_indep_down_min": round(u_link_indep * mins_per_year, 3),
        "u_dc_ccf": round(u_dc_ccf, 9),
        "dc_ccf_down_min": round(u_dc_ccf * mins_per_year, 2),
        "dc_amp_ratio": round(dc_amp_ratio, 1),
        "u_link_ccf": round(u_link_ccf, 8),
        "link_ccf_down_min": round(u_link_ccf * mins_per_year, 2),
        "link_amp_ratio": round(link_amp_ratio, 1),
        "u_total_ccf": round(u_total_ccf, 8),
        "total_ccf_down_min": round(u_total_ccf * mins_per_year, 2),
        "total_ccf_avail_pct": round((1.0 - u_total_ccf) * 100.0, 4),
        "budget_overrun_ratio": round(budget_overrun_ratio, 2),
        "u_dc_fixed": round(u_dc_fixed, 9),
        "dc_fixed_down_min": round(u_dc_fixed * mins_per_year, 2),
        "u_link_fixed": round(u_link_fixed, 8),
        "link_fixed_down_min": round(u_link_fixed * mins_per_year, 2),
        "u_total_fixed": round(u_total_fixed, 8),
        "total_fixed_down_min": round(u_total_fixed * mins_per_year, 2),
        "total_fixed_avail_pct": round((1.0 - u_total_fixed) * 100.0, 5),
        "fixed_margin_ratio": round(fixed_margin_ratio, 2),
        "v_fiber_km_s": round(v_fiber_km_s, 1),
        "rtt_a_ms": round(rtt_a_ms, 3),
        "rtt_b_ms": round(rtt_b_ms, 3),
    }


def drill_5_ssd_batch_cliff() -> dict:
    """Drill 5: Single-batch 32,768h SSD firmware brick cliff, rebuild saturation & rolling wave."""
    n_nodes = 120
    drives_per_node = 12
    n_drives = n_nodes * drives_per_node  # 1,440
    n_racks = 10
    nodes_per_rack = n_nodes // n_racks  # 12
    drive_tb = 7.68
    fill_ratio = 0.65
    data_per_drive_tb = drive_tb * fill_ratio  # 4.992 TB (approx 5.0 TB)
    total_raw_data_tb = n_drives * data_per_drive_tb  # 7,188.48 TB
    unique_data_tb = total_raw_data_tb / 3.0  # 2,396.16 TB (3-way replication)
    n_pgs = 16_384

    # 32,768h firmware cliff parameters
    cliff_hours = 32_768
    oldest_hours = 32_520
    lead_time_h = cliff_hours - oldest_hours  # 248 h (10.33 days)
    wave_window_h = 72.0  # commissioning spread across all 1,440 drives
    arrival_drives_h = n_drives / wave_window_h  # 20.0 drives/h
    arrival_tb_h = arrival_drives_h * data_per_drive_tb  # 99.84 TB/h

    # Single-drive and cluster safe rebuild ceilings
    r_drive_mb_s = 250.0  # per-drive safe rebuild cap
    r_drive_tb_h = (r_drive_mb_s * 3600.0) / 1e6  # 0.90 TB/h (decimal TB)
    t_rebuild_1drive_h = data_per_drive_tb / r_drive_tb_h  # 5.55 h

    r_cluster_safe_tb_h = 40.0  # 8.01 drives/h cluster-wide safe rebuild ceiling
    rebuild_drives_h = r_cluster_safe_tb_h / data_per_drive_tb
    net_accum_drives_h = arrival_drives_h - rebuild_drives_h  # ~11.99 drives/h

    def pg_loss_stats(hours_into_cliff: float) -> dict:
        down_drives = min(n_drives, net_accum_drives_h * hours_into_cliff)
        p_down = down_drives / n_drives
        p_pg_lost = p_down**3
        exp_lost_pgs = n_pgs * p_pg_lost
        p_any_loss = 1.0 - (1.0 - p_pg_lost) ** n_pgs
        return {
            "hours": hours_into_cliff,
            "unrebuilt_drives": round(down_drives, 1),
            "p_down_pct": round(p_down * 100.0, 2),
            "exp_lost_pgs": round(exp_lost_pgs, 2),
            "p_any_loss_pct": round(p_any_loss * 100.0, 4),
        }

    cliff_4h = pg_loss_stats(4.0)
    cliff_12h = pg_loss_stats(12.0)
    cliff_24h = pg_loss_stats(24.0)

    # Online rolling firmware upgrade schedule (with noout, 20 min/batch)
    # Canary: 1 node + 24h soak; then rack-by-rack (2 nodes/batch within same rack -> 6 batches/rack x 20 min = 2.0h/rack)
    canary_soak_h = 24.0
    batch_min = 20.0
    batches_per_rack = nodes_per_rack // 2  # 6
    hours_per_rack = (batches_per_rack * batch_min) / 60.0  # 2.0 h
    validation_buffer_h = 12.0
    total_upgrade_h = canary_soak_h + n_racks * hours_per_rack + validation_buffer_h  # 56.0 h
    safety_margin_h = lead_time_h - total_upgrade_h  # 192.0 h (8.0 days)

    # Fallback: Unpatchable hardware cliff -> continuous cluster evacuation over 248h
    evac_unique_tb_h = unique_data_tb / lead_time_h  # 9.66 TB/h
    evac_unique_gb_s = (evac_unique_tb_h * 1000.0) / 3600.0  # 2.68 GB/s
    evac_raw_gb_s = evac_unique_gb_s * 3.0  # 8.05 GB/s

    return {
        "n_nodes": n_nodes,
        "n_drives": n_drives,
        "data_per_drive_tb": round(data_per_drive_tb, 3),
        "total_raw_data_tb": round(total_raw_data_tb, 2),
        "unique_data_tb": round(unique_data_tb, 2),
        "lead_time_h": lead_time_h,
        "lead_time_days": round(lead_time_h / 24.0, 2),
        "arrival_drives_h": round(arrival_drives_h, 2),
        "arrival_tb_h": round(arrival_tb_h, 2),
        "t_rebuild_1drive_h": round(t_rebuild_1drive_h, 2),
        "rebuild_drives_h": round(rebuild_drives_h, 2),
        "net_accum_drives_h": round(net_accum_drives_h, 2),
        "cliff_4h": cliff_4h,
        "cliff_12h": cliff_12h,
        "cliff_24h": cliff_24h,
        "hours_per_rack": round(hours_per_rack, 2),
        "total_upgrade_h": round(total_upgrade_h, 1),
        "total_upgrade_days": round(total_upgrade_h / 24.0, 2),
        "safety_margin_h": round(safety_margin_h, 1),
        "safety_margin_days": round(safety_margin_h / 24.0, 2),
        "evac_unique_tb_h": round(evac_unique_tb_h, 2),
        "evac_unique_gb_s": round(evac_unique_gb_s, 2),
        "evac_raw_gb_s": round(evac_raw_gb_s, 2),
    }


def compute_all() -> dict:
    return {
        "drill_1": drill_1_2n_rack_power_shed(),
        "drill_2": drill_2_ups_peukert_countdown(),
        "drill_3": drill_3_thermal_ride_through(),
        "drill_4": drill_4_physical_common_cause(),
        "drill_5": drill_5_ssd_batch_cliff(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DRILL-09 back-of-the-envelope arithmetic")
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
