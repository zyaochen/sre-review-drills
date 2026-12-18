#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic models for SRE Architecture Review & Failure Drills.

Pure Python 3 standard library. Use as a library or CLI:

  python3 tools/arith.py --all
  python3 tools/arith.py --all --json
  python3 tools/arith.py az_failover_headroom [--json]
  python3 tools/arith.py shuffle_sharding [--json]
  python3 tools/arith.py cdn_cold_origin [--json]
  python3 tools/arith.py db_ddl_lag [--json]
  python3 tools/arith.py cold_backup_rto [--json]
  python3 tools/arith.py cache_hot_key [--json]
  python3 tools/arith.py retry_metastable [--json]
  python3 tools/arith.py canary_sample_size [--json]
  python3 tools/arith.py graceful_502_window [--json]
  python3 tools/arith.py tsdb_cardinality_oom [--json]
  python3 tools/arith.py ups_peukert_ponr [--json]
  python3 tools/arith.py gpu_checkpoint_ettr [--json]
  python3 tools/arith.py run 01 [--json]
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from statistics import NormalDist
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
Z = NormalDist()


def _check_positive(name: str, val: float) -> None:
    if val <= 0.0:
        raise ValueError(f"{name} must be > 0, got {val}")


def _check_non_negative(name: str, val: float) -> None:
    if val < 0.0:
        raise ValueError(f"{name} must be >= 0, got {val}")


def _check_prob(name: str, val: float, *, strict_open: bool = False) -> None:
    lo_ok = val > 0.0 if strict_open else val >= 0.0
    hi_ok = val < 1.0 if strict_open else val <= 1.0
    if not (lo_ok and hi_ok):
        bounds = "(0, 1)" if strict_open else "[0, 1]"
        raise ValueError(f"{name} must be in {bounds}, got {val}")


def _expected_attempts(p: float, max_retries: int) -> float:
    """Expected total attempts per hop for failure probability p and max_retries."""
    return sum(p**i for i in range(max_retries + 1))


def _ettr(tau: float, delta: float, restart: float, mtbf: float) -> float:
    """Effective Training Time Ratio under periodic checkpointing."""
    useful = (tau / (tau + delta)) * mtbf - (tau / 2.0)
    return useful / (mtbf + restart)


# 1. DRILL-01 Drill 1: Tri-AZ failover headroom, retry+cold-cache amp & 5-AZ N+2 saving
def az_failover_headroom(
    q0_rps: float = 180_000.0,
    n_az: int = 3,
    c_az_rps: float = 100_000.0,
    rho_safe: float = 0.80,
    service_ms: float = 8.0,
    retry_factor: float = 1.18,
    cold_factor: float = 1.12,
    retry_capped: float = 1.05,
    keep_ratio: float = 0.80,
    n_az_n2: int = 5,
) -> dict[str, Any]:
    """Tri-AZ active-active failover capacity wall, retry+cold amp & 5-AZ N+2 saving."""
    _check_positive("q0_rps", q0_rps)
    _check_positive("c_az_rps", c_az_rps)
    _check_positive("service_ms", service_ms)
    _check_prob("rho_safe", rho_safe, strict_open=True)
    if n_az < 2:
        raise ValueError(f"n_az must be >= 2, got {n_az}")
    if n_az_n2 < 3:
        raise ValueError(f"n_az_n2 must be >= 3, got {n_az_n2}")
    if retry_factor < 1.0:
        raise ValueError(f"retry_factor must be >= 1.0, got {retry_factor}")
    if cold_factor < 1.0:
        raise ValueError(f"cold_factor must be >= 1.0, got {cold_factor}")
    if retry_capped < 1.0:
        raise ValueError(f"retry_capped must be >= 1.0, got {retry_capped}")
    if not (0.0 < keep_ratio <= 1.0):
        raise ValueError(f"keep_ratio must be in (0, 1], got {keep_ratio}")

    q_daily_az = q0_rps / n_az
    rho_daily = q_daily_az / c_az_rps
    w_daily_ms = round(service_ms / (1.0 - rho_daily), 2) if rho_daily < 1.0 else None

    q_fail_ideal = q0_rps / (n_az - 1)
    rho_fail_ideal = q_fail_ideal / c_az_rps
    w_fail_ideal_ms = (
        round(service_ms / (1.0 - rho_fail_ideal), 2) if rho_fail_ideal < 1.0 else None
    )

    k_amp = retry_factor * cold_factor
    q_eff_az = q_fail_ideal * k_amp
    rho_eff = q_eff_az / c_az_rps
    backlog_per_sec = max(0.0, q_eff_az - c_az_rps)
    backlog_30s = backlog_per_sec * 30.0

    c_az_req_n1 = (q0_rps * k_amp) / ((n_az - 1) * rho_safe)
    total_cap_req_n1 = c_az_req_n1 * n_az
    max_daily_util_n1 = q_daily_az / c_az_req_n1
    cap_expansion_pct = (total_cap_req_n1 / (c_az_rps * n_az) - 1.0) * 100.0

    q_eff_mitigated = (q0_rps * keep_ratio / (n_az - 1)) * retry_capped * cold_factor
    rho_eff_mitigated = q_eff_mitigated / c_az_rps
    rho_warm_mitigated = (q0_rps * keep_ratio / (n_az - 1)) * retry_capped / c_az_rps
    saved_cap_rps = total_cap_req_n1 - (c_az_rps * n_az)

    # N+2 comparison: 3-AZ (1 survives) vs n_az_n2-AZ (n_az_n2 - 2 survive)
    c_az_n2_3az = q0_rps / (1.0 * rho_safe)
    total_n2_3az = c_az_n2_3az * 3.0
    daily_util_n2_3az = (q0_rps / 3.0) / c_az_n2_3az

    c_az_n2_multi = q0_rps / ((n_az_n2 - 2) * rho_safe)
    total_n2_multi = c_az_n2_multi * n_az_n2
    daily_util_n2_multi = (q0_rps / n_az_n2) / c_az_n2_multi
    n2_saving_pct = (1.0 - total_n2_multi / total_n2_3az) * 100.0

    return {
        "model": "az_failover_headroom",
        "chapter": "DRILL-01",
        "drill": 1,
        "q0_rps": round(q0_rps, 1),
        "c_az_rps": round(c_az_rps, 1),
        "rho_daily": round(rho_daily, 4),
        "w_daily_ms": w_daily_ms,
        "q_fail_ideal_az_rps": round(q_fail_ideal, 1),
        "rho_fail_ideal": round(rho_fail_ideal, 4),
        "w_fail_ideal_ms": w_fail_ideal_ms,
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
        "c_az_n2_5az_rps": round(c_az_n2_multi, 1),
        "total_n2_5az_rps": round(total_n2_multi, 1),
        "daily_util_n2_5az": round(daily_util_n2_multi, 4),
        "n2_5az_saving_pct": round(n2_saving_pct, 2),
    }


# 2. DRILL-01 Drill 2: Shuffle Sharding C(N, k) full-overlap probability & collateral tenants
def shuffle_sharding(
    n_cells: int = 16,
    k_shard: int = 2,
    total_tenants: int = 10_000,
    static_clusters: int = 4,
    n_cells_large: int = 32,
    k_shard_large: int = 4,
) -> dict[str, Any]:
    """Shuffle Sharding C(N, k) exact overlap probabilities and collateral tenant counts."""
    if n_cells < 2:
        raise ValueError(f"n_cells must be >= 2, got {n_cells}")
    if not (1 <= k_shard < n_cells):
        raise ValueError(f"k_shard must be in [1, n_cells), got {k_shard}")
    if total_tenants < 1:
        raise ValueError(f"total_tenants must be >= 1, got {total_tenants}")
    if not (1 <= static_clusters <= n_cells):
        raise ValueError(
            f"static_clusters must be in [1, n_cells], got {static_clusters}"
        )
    if n_cells_large < 2:
        raise ValueError(f"n_cells_large must be >= 2, got {n_cells_large}")
    if not (1 <= k_shard_large < n_cells_large):
        raise ValueError(
            f"k_shard_large must be in [1, n_cells_large), got {k_shard_large}"
        )

    single_cell_collateral = max(0, total_tenants // n_cells - 1)
    static_overlap_prob = 1.0 / static_clusters
    static_collateral = int(total_tenants * static_overlap_prob)

    comb_nk = math.comb(n_cells, k_shard)
    p_full = 1.0 / comb_nk
    disjoint = math.comb(n_cells - k_shard, k_shard) if n_cells >= 2 * k_shard else 0
    p_ge1 = 1.0 - disjoint / comb_nk
    eq1_ways = (
        math.comb(k_shard, 1) * math.comb(n_cells - k_shard, k_shard - 1)
        if n_cells - k_shard >= k_shard - 1
        else 0
    )
    p_eq1 = eq1_ways / comb_nk
    exp_full_tenants = total_tenants * p_full

    comb_large = math.comb(n_cells_large, k_shard_large)
    p_full_large = 1.0 / comb_large
    ge2_ways = sum(
        math.comb(k_shard_large, j)
        * math.comb(n_cells_large - k_shard_large, k_shard_large - j)
        for j in range(2, k_shard_large + 1)
        if n_cells_large - k_shard_large >= k_shard_large - j
    )
    p_ge2_large = ge2_ways / comb_large
    exp_full_large_tenants = total_tenants * p_full_large

    return {
        "model": "shuffle_sharding",
        "chapter": "DRILL-01",
        "drill": 2,
        "n_cells": n_cells,
        "k_shard": k_shard,
        "total_tenants": total_tenants,
        "single_cell_collateral_tenants": single_cell_collateral,
        "static_overlap_prob": round(static_overlap_prob, 4),
        "static_collateral_tenants": static_collateral,
        "comb_nk": comb_nk,
        "p_full_overlap_pct": round(p_full * 100.0, 4),
        "p_ge1_overlap_pct": round(p_ge1 * 100.0, 2),
        "p_eq1_overlap_pct": round(p_eq1 * 100.0, 2),
        "exp_full_overlap_tenants": round(exp_full_tenants, 2),
        "comb_large": comb_large,
        "p_full_large_pct": round(p_full_large * 100.0, 5),
        "p_ge2_large_pct": round(p_ge2_large * 100.0, 2),
        "exp_full_large_tenants": round(exp_full_large_tenants, 2),
        "blast_reduction_vs_static_x": round(static_collateral / exp_full_tenants, 2),
    }


# 3. DRILL-02 Drill 1: Primary CDN cutover origin amplification & Origin Shield hit boundary
def cdn_cold_origin(
    q_total_rps: float = 400_000.0,
    c_origin_rps: float = 45_000.0,
    rho_safe: float = 0.80,
    chr_warm: float = 0.96,
    chr_cold: float = 0.72,
    n_pops: int = 180,
    n_shields: int = 4,
    k_hot_keys: int = 200,
    shield_hit: float = 0.75,
) -> dict[str, Any]:
    """Primary CDN failover origin amplification, POP fan-out & Origin Shield hit boundary."""
    _check_positive("q_total_rps", q_total_rps)
    _check_positive("c_origin_rps", c_origin_rps)
    if not (0.0 < rho_safe <= 1.0):
        raise ValueError(f"rho_safe must be in (0, 1], got {rho_safe}")
    _check_prob("chr_warm", chr_warm, strict_open=True)
    _check_prob("chr_cold", chr_cold)
    if chr_cold > chr_warm:
        raise ValueError(f"chr_cold ({chr_cold}) cannot exceed chr_warm ({chr_warm})")
    if n_pops < 1:
        raise ValueError(f"n_pops must be >= 1, got {n_pops}")
    if not (1 <= n_shields <= n_pops):
        raise ValueError(f"n_shields must be in [1, n_pops], got {n_shields}")
    if k_hot_keys < 1:
        raise ValueError(f"k_hot_keys must be >= 1, got {k_hot_keys}")
    _check_prob("shield_hit", shield_hit)

    c_origin_safe = c_origin_rps * rho_safe
    miss_warm = 1.0 - chr_warm
    miss_cold = 1.0 - chr_cold
    q_origin_norm = q_total_rps * miss_warm
    rho_origin_norm = q_origin_norm / c_origin_rps

    amp_cold = miss_cold / miss_warm
    q_origin_cold = q_total_rps * miss_cold
    rho_origin_cold = q_origin_cold / c_origin_rps
    backlog_per_sec = max(0.0, q_origin_cold - c_origin_rps)
    backlog_10s = backlog_per_sec * 10.0

    fanout_raw = k_hot_keys * n_pops
    fanout_shielded = k_hot_keys * n_shields
    fanout_reduction_x = n_pops / n_shields
    fanout_reduction_pct = (1.0 - fanout_shielded / fanout_raw) * 100.0

    miss_shielded = miss_cold * (1.0 - shield_hit)
    q_origin_shielded = q_total_rps * miss_shielded
    rho_origin_shielded = q_origin_shielded / c_origin_rps

    min_shield_hit_safe = (
        max(0.0, 1.0 - c_origin_safe / q_origin_cold) if q_origin_cold > 0.0 else 0.0
    )

    return {
        "model": "cdn_cold_origin",
        "chapter": "DRILL-02",
        "drill": 1,
        "q_total_rps": round(q_total_rps, 1),
        "c_origin_rps": round(c_origin_rps, 1),
        "c_origin_safe_rps": round(c_origin_safe, 1),
        "q_origin_norm_rps": round(q_origin_norm, 1),
        "rho_origin_norm": round(rho_origin_norm, 4),
        "amp_cold": round(amp_cold, 2),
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
        "min_shield_hit_safe_pct": round(min_shield_hit_safe * 100.0, 2),
    }


# 4. DRILL-03 Drill 2: Online DDL wall-clock lag slope (W_in - W_apply)/W_in & catch-up window
def db_ddl_lag(
    table_gib: float = 960.0,
    prod_write_mibs: float = 25.0,
    ddl_copy_mibs: float = 100.0,
    replica_apply_cap_mibs: float = 60.0,
    write_amp: float = 3.0,
    safe_spare_ratio: float = 0.80,
    burst_min: float = 10.0,
    q_orders_peak: float = 9_600.0,
    pool_max: int = 1_200,
    t_cut_sec: float = 0.25,
) -> dict[str, Any]:
    """Online DDL wall-clock replication lag slope, drain catch-up window & MDL pool cliff."""
    _check_positive("table_gib", table_gib)
    _check_non_negative("prod_write_mibs", prod_write_mibs)
    _check_positive("ddl_copy_mibs", ddl_copy_mibs)
    _check_positive("replica_apply_cap_mibs", replica_apply_cap_mibs)
    _check_positive("write_amp", write_amp)
    _check_positive("burst_min", burst_min)
    _check_positive("q_orders_peak", q_orders_peak)
    _check_positive("t_cut_sec", t_cut_sec)
    if pool_max < 1:
        raise ValueError(f"pool_max must be >= 1, got {pool_max}")
    if not (0.0 < safe_spare_ratio <= 1.0):
        raise ValueError(f"safe_spare_ratio must be in (0, 1], got {safe_spare_ratio}")
    if replica_apply_cap_mibs <= prod_write_mibs:
        raise ValueError(
            "replica_apply_cap_mibs must exceed prod_write_mibs for positive spare headroom"
        )

    table_mib = table_gib * 1024.0
    replica_spare_mibs = replica_apply_cap_mibs - prod_write_mibs
    w_in_mibs = prod_write_mibs + ddl_copy_mibs
    backlog_growth_mibs = max(0.0, w_in_mibs - replica_apply_cap_mibs)
    lag_growth_sec_per_sec = backlog_growth_mibs / w_in_mibs
    burst_sec = burst_min * 60.0
    lag_added_min = (lag_growth_sec_per_sec * burst_sec) / 60.0
    backlog_gib = (backlog_growth_mibs * burst_sec) / 1024.0
    drain_time_min = ((backlog_growth_mibs * burst_sec) / replica_spare_mibs) / 60.0

    r_safe_logical_mibs = replica_spare_mibs * safe_spare_ratio
    r_safe_phys_mibs = r_safe_logical_mibs * write_amp
    t_copy_sec = table_mib / r_safe_logical_mibs
    t_copy_hours = t_copy_sec / 3600.0

    t_pool_exhaust_ms = (pool_max / q_orders_peak) * 1000.0
    queued_peak = q_orders_peak * t_cut_sec
    queued_peak_pct = (queued_peak / pool_max) * 100.0

    return {
        "model": "db_ddl_lag",
        "chapter": "DRILL-03",
        "drill": 2,
        "table_mib": round(table_mib),
        "w_in_mibs": round(w_in_mibs, 2),
        "replica_spare_logical_mibs": round(replica_spare_mibs, 2),
        "backlog_growth_mibs": round(backlog_growth_mibs, 2),
        "lag_growth_sec_per_sec": round(lag_growth_sec_per_sec, 4),
        "lag_added_min": round(lag_added_min, 2),
        "backlog_gib": round(backlog_gib, 2),
        "drain_time_min": round(drain_time_min, 2),
        "r_safe_logical_mibs": round(r_safe_logical_mibs, 2),
        "r_safe_phys_mibs": round(r_safe_phys_mibs, 2),
        "t_copy_sec": round(t_copy_sec, 1),
        "t_copy_hours": round(t_copy_hours, 2),
        "t_pool_exhaust_ms": round(t_pool_exhaust_ms, 1),
        "queued_peak": round(queued_peak),
        "queued_peak_pct": round(queued_peak_pct, 2),
    }


# 5. DRILL-03 Drill 5: Full-copy bandwidth wall + WAL replay RTO compression
def cold_backup_rto(
    db_gib: float = 6_144.0,
    comp_ratio: float = 2.5,
    wal_gen_mibs: float = 60.0,
    hours_since_base: float = 14.0,
    r_base_single_mibs: float = 150.0,
    r_wal_single_mibs: float = 80.0,
    r_base_par_mibs: float = 1_600.0,
    r_wal_opt_mibs: float = 220.0,
    rto_target_min: float = 30.0,
    ops_overhead_min: float = 5.0,
    delay_cfg_min: float = 90.0,
    t_mount_min: float = 2.0,
) -> dict[str, Any]:
    """Cold PITR full-copy bandwidth wall + WAL replay RTO vs delayed standby & CoW snapshot."""
    for name, val in (
        ("db_gib", db_gib),
        ("comp_ratio", comp_ratio),
        ("wal_gen_mibs", wal_gen_mibs),
        ("hours_since_base", hours_since_base),
        ("r_base_single_mibs", r_base_single_mibs),
        ("r_wal_single_mibs", r_wal_single_mibs),
        ("r_base_par_mibs", r_base_par_mibs),
        ("r_wal_opt_mibs", r_wal_opt_mibs),
        ("rto_target_min", rto_target_min),
        ("delay_cfg_min", delay_cfg_min),
    ):
        _check_positive(name, val)
    _check_non_negative("ops_overhead_min", ops_overhead_min)
    _check_non_negative("t_mount_min", t_mount_min)
    if rto_target_min <= ops_overhead_min:
        raise ValueError("rto_target_min must exceed ops_overhead_min")

    db_mib = db_gib * 1024.0
    compressed_gib = db_gib / comp_ratio
    wal_sec = hours_since_base * 3600.0
    wal_mib = wal_sec * wal_gen_mibs
    wal_gib = wal_mib / 1024.0
    wal_segments = int(wal_mib / 16.0)

    t_base_single_h = (db_mib / r_base_single_mibs) / 3600.0
    t_wal_single_h = (wal_mib / r_wal_single_mibs) / 3600.0
    t_total_single_h = t_base_single_h + t_wal_single_h
    naive_over_target_ratio = (t_total_single_h * 60.0) / rto_target_min

    t_base_par_min = (db_mib / r_base_par_mibs) / 60.0
    t_wal_opt_min = (wal_mib / r_wal_opt_mibs) / 60.0
    t_total_par_min = t_base_par_min + t_wal_opt_min
    t_total_par_h = t_total_par_min / 60.0
    par_over_target_ratio = t_total_par_min / rto_target_min

    replay_budget_sec = (rto_target_min - ops_overhead_min) * 60.0
    speedup_ratio = r_wal_opt_mibs / wal_gen_mibs
    d_max_min = (replay_budget_sec * speedup_ratio) / 60.0

    d_cfg_wal_gib = (delay_cfg_min * 60.0 * wal_gen_mibs) / 1024.0
    t_replay_delay_min = ((delay_cfg_min * 60.0 * wal_gen_mibs) / r_wal_opt_mibs) / 60.0
    rto_delayed_min = t_replay_delay_min + ops_overhead_min

    wal_1h_gib = (3600.0 * wal_gen_mibs) / 1024.0
    t_replay_1h_min = ((3600.0 * wal_gen_mibs) / r_wal_opt_mibs) / 60.0
    rto_cow_1h_min = t_mount_min + t_replay_1h_min + ops_overhead_min

    return {
        "model": "cold_backup_rto",
        "chapter": "DRILL-03",
        "drill": 5,
        "db_gib": round(db_gib, 1),
        "compressed_gib": round(compressed_gib, 1),
        "wal_gib": round(wal_gib, 3),
        "wal_segments": wal_segments,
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
        "t_replay_delay_min": round(t_replay_delay_min, 2),
        "rto_delayed_min": round(rto_delayed_min, 2),
        "wal_1h_gib": round(wal_1h_gib, 3),
        "t_replay_1h_min": round(t_replay_1h_min, 2),
        "rto_cow_1h_min": round(rto_cow_1h_min, 2),
    }


# 6. DRILL-04 Drill 1: Hot-key TTL expiry stampede & Singleflight/L1 peak shaving
def cache_hot_key(
    m_pods: int = 120,
    q_hot_qps: float = 150_000.0,
    val_kib: float = 8.0,
    redis_shard_cap_qps: float = 120_000.0,
    redis_nic_gbps: float = 10.0,
    db_cap_qps: float = 8_000.0,
    db_conn_per_pod: int = 20,
    l_db_norm_ms: float = 12.0,
    l_db_slow_ms: float = 180.0,
    k_aligned_keys: int = 200,
    t_l1_s: float = 3.0,
    t_redis_ttl_s: float = 60.0,
) -> dict[str, Any]:
    """Hot-key expiry DB stampede, Singleflight aligned-TTL wave & L1+logical expiry relief."""
    if m_pods < 1:
        raise ValueError(f"m_pods must be >= 1, got {m_pods}")
    if db_conn_per_pod < 1:
        raise ValueError(f"db_conn_per_pod must be >= 1, got {db_conn_per_pod}")
    if k_aligned_keys < 1:
        raise ValueError(f"k_aligned_keys must be >= 1, got {k_aligned_keys}")
    for name, val in (
        ("q_hot_qps", q_hot_qps),
        ("val_kib", val_kib),
        ("redis_shard_cap_qps", redis_shard_cap_qps),
        ("redis_nic_gbps", redis_nic_gbps),
        ("db_cap_qps", db_cap_qps),
        ("l_db_norm_ms", l_db_norm_ms),
        ("l_db_slow_ms", l_db_slow_ms),
        ("t_l1_s", t_l1_s),
        ("t_redis_ttl_s", t_redis_ttl_s),
    ):
        _check_positive(name, val)

    val_bytes = val_kib * 1024.0
    db_pool_total = m_pods * db_conn_per_pod
    l_db_norm_s = l_db_norm_ms / 1000.0
    l_db_slow_s = l_db_slow_ms / 1000.0

    shard_cpu_util_pct = (q_hot_qps / redis_shard_cap_qps) * 100.0
    hot_egress_gbps = (q_hot_qps * val_bytes * 8.0) / 1e9
    nic_util_pct = (hot_egress_gbps / redis_nic_gbps) * 100.0

    db_overload_x = q_hot_qps / db_cap_qps
    misses_in_norm_window = q_hot_qps * l_db_norm_s
    inflight_slow_total = q_hot_qps * l_db_slow_s
    inflight_slow_per_pod = inflight_slow_total / m_pods
    db_pool_overload_x = inflight_slow_total / db_pool_total

    sf_db_queries_1key = m_pods
    sf_db_queries_wave = m_pods * k_aligned_keys
    sf_wave_db_ratio = sf_db_queries_wave / db_cap_qps
    sf_wave_pool_ratio = sf_db_queries_wave / db_pool_total

    redis_qps_with_l1 = m_pods / t_l1_s
    redis_qps_reduction_x = q_hot_qps / redis_qps_with_l1
    redis_bw_with_l1_mbps = (redis_qps_with_l1 * val_bytes * 8.0) / 1e6
    db_qps_logical_wave = k_aligned_keys / t_redis_ttl_s
    db_load_share_pct = (db_qps_logical_wave / db_cap_qps) * 100.0

    return {
        "model": "cache_hot_key",
        "chapter": "DRILL-04",
        "drill": 1,
        "m_pods": m_pods,
        "q_hot_qps": round(q_hot_qps, 1),
        "shard_cpu_util_pct": round(shard_cpu_util_pct, 2),
        "hot_egress_gbps": round(hot_egress_gbps, 4),
        "nic_util_pct": round(nic_util_pct, 2),
        "db_overload_x": round(db_overload_x, 2),
        "misses_in_norm_window": round(misses_in_norm_window),
        "inflight_slow_total": round(inflight_slow_total),
        "inflight_slow_per_pod": round(inflight_slow_per_pod, 1),
        "db_pool_total": db_pool_total,
        "db_pool_overload_x": round(db_pool_overload_x, 2),
        "sf_db_queries_1key": sf_db_queries_1key,
        "sf_db_queries_wave": sf_db_queries_wave,
        "sf_wave_db_ratio": round(sf_wave_db_ratio, 2),
        "sf_wave_pool_ratio": round(sf_wave_pool_ratio, 2),
        "redis_qps_with_l1": round(redis_qps_with_l1, 1),
        "redis_qps_reduction_x": round(redis_qps_reduction_x, 1),
        "redis_bw_with_l1_mbps": round(redis_bw_with_l1_mbps, 3),
        "db_qps_logical_wave": round(db_qps_logical_wave, 2),
        "db_load_share_pct": round(db_load_share_pct, 4),
    }


# 7. DRILL-05 Drill 1: Multi-hop retry amplification & retry budget metastable threshold
def retry_metastable(
    q0_rps: float = 20_000.0,
    c_cap_rps: float = 30_000.0,
    s_base_ms: float = 15.0,
    hops: int = 3,
    max_retries: int = 2,
    p_trig: float = 0.45,
    p_lock: float = 0.35,
    overload_goodput_ratio: float = 0.75,
    rho_safe: float = 0.80,
    retry_budget: float = 0.10,
    trig_dur_s: float = 20.0,
) -> dict[str, Any]:
    """Multi-hop retry product amplification, metastable lock-in & retry budget threshold."""
    _check_positive("q0_rps", q0_rps)
    _check_positive("c_cap_rps", c_cap_rps)
    _check_positive("s_base_ms", s_base_ms)
    _check_positive("trig_dur_s", trig_dur_s)
    if hops < 1:
        raise ValueError(f"hops must be >= 1, got {hops}")
    if max_retries < 0:
        raise ValueError(f"max_retries must be >= 0, got {max_retries}")
    _check_prob("p_trig", p_trig)
    _check_prob("p_lock", p_lock)
    if p_trig >= 1.0 or p_lock >= 1.0:
        raise ValueError("p_trig and p_lock must be < 1.0")
    if not (0.0 < overload_goodput_ratio <= 1.0):
        raise ValueError(
            f"overload_goodput_ratio must be in (0, 1], got {overload_goodput_ratio}"
        )
    if not (0.0 < rho_safe <= 1.0):
        raise ValueError(f"rho_safe must be in (0, 1], got {rho_safe}")
    _check_non_negative("retry_budget", retry_budget)

    rho0 = q0_rps / c_cap_rps
    w0_ms = round(s_base_ms / (1.0 - rho0), 2) if rho0 < 1.0 else None

    max_amp = (1 + max_retries) ** hops
    q_ceiling_rps = q0_rps * max_amp

    e1_trig = _expected_attempts(p_trig, max_retries)
    amp_trig = e1_trig**hops
    q_eff_trig = q0_rps * amp_trig
    rho_trig = q_eff_trig / c_cap_rps
    backlog_per_sec = max(0.0, q_eff_trig - c_cap_rps)
    backlog_window = backlog_per_sec * trig_dur_s

    c_over = c_cap_rps * overload_goodput_ratio
    e1_lock = _expected_attempts(p_lock, max_retries)
    amp_lock = e1_lock**hops
    q_eff_lock = q0_rps * amp_lock
    rho_lock_over = q_eff_lock / c_over

    safe_target_over = c_over * rho_safe
    q_in_max_over = safe_target_over / amp_lock
    shed_pct_over = max(0.0, (1.0 - q_in_max_over / q0_rps) * 100.0)

    safe_target_nom = c_cap_rps * rho_safe
    q_in_max_nom = safe_target_nom / amp_lock
    shed_pct_nom = max(0.0, (1.0 - q_in_max_nom / q0_rps) * 100.0)

    q_eff_budget = q0_rps * (1.0 + retry_budget)
    rho_budget = q_eff_budget / c_cap_rps
    max_safe_budget_pct = max(0.0, (safe_target_nom / q0_rps - 1.0) * 100.0)

    return {
        "model": "retry_metastable",
        "chapter": "DRILL-05",
        "drill": 1,
        "q0_rps": round(q0_rps, 1),
        "c_cap_rps": round(c_cap_rps, 1),
        "rho0": round(rho0, 4),
        "w0_ms": w0_ms,
        "max_amp": max_amp,
        "q_ceiling_rps": round(q_ceiling_rps, 1),
        "e1_trig": round(e1_trig, 4),
        "amp_trig": round(amp_trig, 4),
        "q_eff_trig_rps": round(q_eff_trig, 1),
        "rho_trig": round(rho_trig, 4),
        "backlog_per_sec": round(backlog_per_sec, 1),
        "backlog_window": round(backlog_window, 1),
        "c_over_rps": round(c_over, 1),
        "e1_lock": round(e1_lock, 4),
        "amp_lock": round(amp_lock, 4),
        "q_eff_lock_rps": round(q_eff_lock, 1),
        "rho_lock_over": round(rho_lock_over, 4),
        "safe_target_over_rps": round(safe_target_over, 1),
        "q_in_max_over_rps": round(q_in_max_over, 1),
        "shed_pct_over": round(shed_pct_over, 2),
        "q_in_max_nom_rps": round(q_in_max_nom, 1),
        "shed_pct_nom": round(shed_pct_nom, 2),
        "q_eff_budget_rps": round(q_eff_budget, 1),
        "rho_budget": round(rho_budget, 4),
        "max_safe_budget_pct": round(max_safe_budget_pct, 2),
    }


# 8. DRILL-05 Drill 5: Canary two-proportion z-test sample size & Sidak peeking FWER
def canary_sample_size(
    p0: float = 0.0010,
    p1: float = 0.0015,
    alpha: float = 0.05,
    power: float = 0.80,
    q_canary_rps: float = 100.0,
    window_s: float = 300.0,
    m_looks: int = 10,
    q_stress_rps: float = 130.0,
    q_ring1_rps: float = 500.0,
) -> dict[str, Any]:
    """Canary two-proportion z-test sample sizing, statistical power & Sidak FWER."""
    _check_prob("p0", p0, strict_open=True)
    _check_prob("p1", p1, strict_open=True)
    if p0 == p1:
        raise ValueError("p0 and p1 must differ to define a detectable effect size")
    _check_prob("alpha", alpha, strict_open=True)
    _check_prob("power", power, strict_open=True)
    _check_positive("q_canary_rps", q_canary_rps)
    _check_positive("window_s", window_s)
    _check_positive("q_stress_rps", q_stress_rps)
    _check_positive("q_ring1_rps", q_ring1_rps)
    if m_looks < 1:
        raise ValueError(f"m_looks must be >= 1, got {m_looks}")

    delta = abs(p1 - p0)
    z_alpha2 = Z.inv_cdf(1.0 - alpha / 2.0)
    z_beta = Z.inv_cdf(power)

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

    n_samples_window = round(q_canary_rps * window_s)
    exp_err_h0 = n_samples_window * p0
    exp_err_h1 = n_samples_window * p1

    se0_win = math.sqrt(2.0 * p_bar * (1.0 - p_bar) / n_samples_window)
    se1_win = math.sqrt((p0 * (1.0 - p0) + p1 * (1.0 - p1)) / n_samples_window)
    crit_diff = z_alpha2 * se0_win
    power_win = 1.0 - Z.cdf((crit_diff - delta) / se1_win)
    miss_prob_win = 1.0 - power_win

    fwer_sidak = 1.0 - (1.0 - alpha) ** m_looks
    t_req_2s_stress_s = n_req_2s / q_stress_rps
    t_req_2s_ring1_s = n_req_2s / q_ring1_rps

    return {
        "model": "canary_sample_size",
        "chapter": "DRILL-05",
        "drill": 5,
        "p0": p0,
        "p1": p1,
        "alpha": alpha,
        "target_power": power,
        "n_samples_window": n_samples_window,
        "exp_err_h0": round(exp_err_h0, 1),
        "exp_err_h1": round(exp_err_h1, 1),
        "n_req_1s": n_req_1s,
        "n_req_2s": n_req_2s,
        "power_window_pct": round(power_win * 100.0, 2),
        "miss_prob_window_pct": round(miss_prob_win * 100.0, 2),
        "m_looks": m_looks,
        "fwer_sidak_pct": round(fwer_sidak * 100.0, 2),
        "t_req_2s_stress_s": round(t_req_2s_stress_s, 1),
        "t_req_2s_stress_min": round(t_req_2s_stress_s / 60.0, 2),
        "t_req_2s_ring1_s": round(t_req_2s_ring1_s, 1),
        "t_req_2s_ring1_min": round(t_req_2s_ring1_s / 60.0, 2),
    }


# 9. DRILL-06 Drill 5: EndpointSlice propagation blackhole window & rolling 502 spikes
def graceful_502_window(
    n_pods: int = 60,
    q0_rps: float = 30_000.0,
    wave_size: int = 6,
    l_avg_s: float = 0.04,
    l_max_s: float = 8.0,
    app_close_s: float = 0.2,
    prop_p99_s: float = 4.5,
    prop_eff_mean_s: float = 2.25,
    rollout_window_s: float = 600.0,
    slo: float = 0.9999,
    prestop_s: float = 10.0,
    sigkill_buf_s: float = 10.0,
) -> dict[str, Any]:
    """EndpointSlice propagation blackhole window, rolling 502 count & grace period budget."""
    if n_pods < 1:
        raise ValueError(f"n_pods must be >= 1, got {n_pods}")
    if not (1 <= wave_size <= n_pods):
        raise ValueError(f"wave_size must be in [1, n_pods], got {wave_size}")
    for name, val in (
        ("q0_rps", q0_rps),
        ("l_avg_s", l_avg_s),
        ("l_max_s", l_max_s),
        ("prop_p99_s", prop_p99_s),
        ("prop_eff_mean_s", prop_eff_mean_s),
        ("rollout_window_s", rollout_window_s),
    ):
        _check_positive(name, val)
    _check_non_negative("app_close_s", app_close_s)
    _check_non_negative("prestop_s", prestop_s)
    _check_non_negative("sigkill_buf_s", sigkill_buf_s)
    _check_prob("slo", slo, strict_open=True)

    q_pod = q0_rps / n_pods
    n_waves = math.ceil(n_pods / wave_size)
    worst_blackhole_s = max(0.0, prop_p99_s - app_close_s)
    eff_blackhole_s = max(0.0, prop_eff_mean_s - app_close_s)

    err_502_per_pod = q_pod * eff_blackhole_s
    err_502_per_wave = err_502_per_pod * wave_size
    err_502_total_rollout = err_502_per_pod * n_pods

    inflight_per_pod = q_pod * l_avg_s
    inflight_severed_total = inflight_per_pod * n_pods

    rollout_total_reqs = q0_rps * rollout_window_s
    rollout_err_rate_pct = (err_502_total_rollout / rollout_total_reqs) * 100.0
    slo_allowed_err_rate_pct = (1.0 - slo) * 100.0
    burn_rate_rollout = rollout_err_rate_pct / slo_allowed_err_rate_pct

    monthly_reqs = q0_rps * 86_400.0 * 30.0
    monthly_err_budget = monthly_reqs * (1.0 - slo)
    monthly_budget_pct_per_rollout = (
        err_502_total_rollout / monthly_err_budget
    ) * 100.0

    drain_s = l_max_s + 2.0
    min_grace_period_s = prestop_s + drain_s + sigkill_buf_s
    extra_rollout_s = n_waves * (prestop_s + drain_s)

    return {
        "model": "graceful_502_window",
        "chapter": "DRILL-06",
        "drill": 5,
        "n_pods": n_pods,
        "q_pod_rps": round(q_pod, 1),
        "wave_size": wave_size,
        "n_waves": n_waves,
        "worst_blackhole_s": round(worst_blackhole_s, 2),
        "eff_blackhole_s": round(eff_blackhole_s, 2),
        "err_502_per_pod": round(err_502_per_pod),
        "err_502_per_wave": round(err_502_per_wave),
        "err_502_total_rollout": round(err_502_total_rollout),
        "inflight_per_pod": round(inflight_per_pod),
        "inflight_severed_total": round(inflight_severed_total),
        "rollout_err_rate_pct": round(rollout_err_rate_pct, 4),
        "burn_rate_rollout": round(burn_rate_rollout, 2),
        "monthly_err_budget": round(monthly_err_budget),
        "monthly_budget_pct_per_rollout": round(monthly_budget_pct_per_rollout, 2),
        "prestop_s": round(prestop_s, 1),
        "drain_s": round(drain_s, 1),
        "min_grace_period_s": round(min_grace_period_s, 1),
        "extra_rollout_s": round(extra_rollout_s),
        "extra_rollout_min": round(extra_rollout_s / 60.0, 2),
    }


# 10. DRILL-08 Drill 4: High-cardinality label explosion & TSDB Head-block OOM countdown
def tsdb_cardinality_oom(
    baseline_logical_series: int = 8_000_000,
    rf: int = 3,
    shards: int = 8,
    shard_ram_gib: float = 64.0,
    safe_ram_ratio: float = 0.80,
    mem_per_series_kib: float = 10.0,
    new_ids_per_min: int = 10_000,
    hist_series_per_combo: int = 15,
    methods: int = 2,
    wal_replay_mult: float = 1.4,
    tier0_logical_series: int = 120_000,
) -> dict[str, Any]:
    """High-cardinality active-series explosion, TSDB OOM countdown & WAL replay trap."""
    if baseline_logical_series < 1:
        raise ValueError(
            f"baseline_logical_series must be >= 1, got {baseline_logical_series}"
        )
    if rf < 1 or shards < 1:
        raise ValueError(f"rf and shards must be >= 1, got rf={rf}, shards={shards}")
    if new_ids_per_min < 1 or hist_series_per_combo < 1 or methods < 1:
        raise ValueError("new_ids_per_min, hist_series_per_combo, methods must be >= 1")
    if tier0_logical_series < 1:
        raise ValueError(
            f"tier0_logical_series must be >= 1, got {tier0_logical_series}"
        )
    _check_positive("shard_ram_gib", shard_ram_gib)
    _check_positive("mem_per_series_kib", mem_per_series_kib)
    _check_prob("safe_ram_ratio", safe_ram_ratio, strict_open=True)
    if wal_replay_mult < 1.0:
        raise ValueError(f"wal_replay_mult must be >= 1.0, got {wal_replay_mult}")

    safe_ram_gib = shard_ram_gib * safe_ram_ratio
    baseline_per_shard = (baseline_logical_series * rf) / shards
    baseline_ram_gib = (baseline_per_shard * mem_per_series_kib) / (1024.0**2)
    baseline_ram_pct = (baseline_ram_gib / shard_ram_gib) * 100.0

    new_logical_per_min = new_ids_per_min * hist_series_per_combo * methods
    new_logical_per_s = new_logical_per_min / 60.0
    new_per_shard_per_min = (new_logical_per_min * rf) / shards
    ram_growth_gib_min = (new_per_shard_per_min * mem_per_series_kib) / (1024.0**2)

    time_to_warn_min = max(0.0, (safe_ram_gib - baseline_ram_gib) / ram_growth_gib_min)
    time_to_oom_min = max(0.0, (shard_ram_gib - baseline_ram_gib) / ram_growth_gib_min)

    series_at_oom_per_shard = (
        baseline_per_shard + new_per_shard_per_min * time_to_oom_min
    )
    wal_replay_peak_gib = (
        series_at_oom_per_shard * mem_per_series_kib * wal_replay_mult
    ) / (1024.0**2)

    junk_logical_2h = new_logical_per_min * 120
    junk_ratio_to_base = junk_logical_2h / baseline_logical_series

    tier0_per_shard = (tier0_logical_series * rf) / shards
    tier0_ram_gib = (tier0_per_shard * mem_per_series_kib) / (1024.0**2)
    tier0_share_pct = (tier0_logical_series / baseline_logical_series) * 100.0

    return {
        "model": "tsdb_cardinality_oom",
        "chapter": "DRILL-08",
        "drill": 4,
        "baseline_logical_series": baseline_logical_series,
        "baseline_per_shard": round(baseline_per_shard),
        "baseline_ram_gib": round(baseline_ram_gib, 2),
        "baseline_ram_pct": round(baseline_ram_pct, 2),
        "safe_ram_gib": round(safe_ram_gib, 2),
        "new_logical_per_min": new_logical_per_min,
        "new_logical_per_s": round(new_logical_per_s, 1),
        "new_per_shard_per_min": round(new_per_shard_per_min),
        "ram_growth_gib_min": round(ram_growth_gib_min, 4),
        "time_to_warn_min": round(time_to_warn_min, 2),
        "time_to_oom_min": round(time_to_oom_min, 2),
        "series_at_oom_per_shard": round(series_at_oom_per_shard),
        "wal_replay_peak_gib": round(wal_replay_peak_gib, 2),
        "junk_logical_2h": junk_logical_2h,
        "junk_ratio_to_base": round(junk_ratio_to_base, 2),
        "tier0_ram_gib": round(tier0_ram_gib, 2),
        "tier0_share_pct": round(tier0_share_pct, 2),
    }


# 11. DRILL-09 Drill 2: UPS Peukert derating, load-shedding safety line & PONR
def ups_peukert_ponr(
    p_rated_kw: float = 1_000.0,
    p_actual_kw: float = 1_150.0,
    t_nom_min: float = 15.0,
    peukert_k: float = 1.25,
    eta_inv_nom: float = 0.95,
    eta_inv_act: float = 0.94,
    soh: float = 0.80,
    lvd_margin: float = 0.90,
    t_shutdown_sec: float = 330.0,
    t_decision_min: float = 3.0,
    t_shed_min: float = 2.0,
    shed_frac: float = 0.45,
) -> dict[str, Any]:
    """UPS Peukert nonlinear battery derating, proactive shedding gain & shutdown PONR."""
    for name, val in (
        ("p_rated_kw", p_rated_kw),
        ("p_actual_kw", p_actual_kw),
        ("t_nom_min", t_nom_min),
        ("t_shutdown_sec", t_shutdown_sec),
    ):
        _check_positive(name, val)
    if peukert_k < 1.0:
        raise ValueError(f"peukert_k must be >= 1.0, got {peukert_k}")
    for name, val in (
        ("eta_inv_nom", eta_inv_nom),
        ("eta_inv_act", eta_inv_act),
        ("soh", soh),
        ("lvd_margin", lvd_margin),
    ):
        if not (0.0 < val <= 1.0):
            raise ValueError(f"{name} must be in (0, 1], got {val}")
    _check_non_negative("t_decision_min", t_decision_min)
    _check_non_negative("t_shed_min", t_shed_min)
    if not (0.0 <= shed_frac < 1.0):
        raise ValueError(f"shed_frac must be in [0, 1), got {shed_frac}")

    p_dc_nom_kw = p_rated_kw / eta_inv_nom
    p_dc_act_kw = p_actual_kw / eta_inv_act
    i_ratio = p_dc_act_kw / p_dc_nom_kw

    t_linear_new_min = t_nom_min / i_ratio
    t_peukert_new_min = t_nom_min * ((1.0 / i_ratio) ** peukert_k)
    t_hard_lvd_min = t_peukert_new_min * soh
    t_safe_lvd_min = t_hard_lvd_min * lvd_margin

    t_shutdown_min = t_shutdown_sec / 60.0
    ponr_no_shed_min = t_safe_lvd_min - t_shutdown_min
    slack_at_decision_sec = (ponr_no_shed_min - t_decision_min) * 60.0

    p_shed_kw = p_actual_kw * (1.0 - shed_frac)
    p_dc_shed_kw = p_shed_kw / eta_inv_nom
    i_ratio_shed = p_dc_shed_kw / p_dc_nom_kw

    cap_used_frac = min(1.0, t_shed_min / t_hard_lvd_min)
    cap_rem_frac = max(0.0, 1.0 - cap_used_frac)
    t_full_shed_hard_min = t_nom_min * ((1.0 / i_ratio_shed) ** peukert_k) * soh
    t_total_shed_hard_min = t_shed_min + cap_rem_frac * t_full_shed_hard_min
    t_total_shed_safe_min = (
        t_shed_min + max(0.0, lvd_margin - cap_used_frac) * t_full_shed_hard_min
    )
    ponr_with_shed_min = t_total_shed_safe_min - t_shutdown_min
    extra_hard_time_min = t_total_shed_hard_min - t_hard_lvd_min
    peukert_boost_ratio = (i_ratio / i_ratio_shed) ** peukert_k

    return {
        "model": "ups_peukert_ponr",
        "chapter": "DRILL-09",
        "drill": 2,
        "p_rated_kw": round(p_rated_kw, 1),
        "p_actual_kw": round(p_actual_kw, 1),
        "i_ratio": round(i_ratio, 4),
        "t_linear_new_min": round(t_linear_new_min, 2),
        "t_peukert_new_min": round(t_peukert_new_min, 2),
        "t_hard_lvd_min": round(t_hard_lvd_min, 2),
        "t_hard_lvd_sec": round(t_hard_lvd_min * 60.0, 1),
        "t_safe_lvd_min": round(t_safe_lvd_min, 2),
        "t_safe_lvd_sec": round(t_safe_lvd_min * 60.0, 1),
        "t_shutdown_min": round(t_shutdown_min, 2),
        "ponr_no_shed_min": round(ponr_no_shed_min, 2),
        "slack_at_decision_sec": round(slack_at_decision_sec, 1),
        "p_shed_kw": round(p_shed_kw, 1),
        "i_ratio_shed": round(i_ratio_shed, 4),
        "cap_used_at_shed_pct": round(cap_used_frac * 100.0, 2),
        "t_full_shed_hard_min": round(t_full_shed_hard_min, 2),
        "t_total_shed_hard_min": round(t_total_shed_hard_min, 2),
        "t_total_shed_safe_min": round(t_total_shed_safe_min, 2),
        "ponr_with_shed_min": round(ponr_with_shed_min, 2),
        "extra_hard_time_min": round(extra_hard_time_min, 2),
        "peukert_boost_ratio": round(peukert_boost_ratio, 2),
    }


# 12. DRILL-10 Drill 1: 16k-GPU Young-Daly optimal checkpoint period & async ETTR gain
def gpu_checkpoint_ettr(
    n_gpus: int = 16_384,
    gpus_per_node: int = 8,
    mtbf_min: float = 180.0,
    ckpt_gib: float = 6_480.0,
    pfs_bw_gib_s: float = 36.0,
    r_cold_min: float = 15.0,
    tau_naive_min: float = 60.0,
    delta_async_min: float = 0.10,
    r_warm_min: float = 5.0,
    tau_async_chosen_min: float = 6.0,
    spare_pct: float = 0.02,
    t_step_base_s: float = 4.0,
    t_step_slow_s: float = 5.6,
) -> dict[str, Any]:
    """Large-scale GPU training Young-Daly optimal checkpointing, async ETTR & straggler tax."""
    if n_gpus < 1 or gpus_per_node < 1 or n_gpus < gpus_per_node:
        raise ValueError(
            f"need n_gpus >= gpus_per_node >= 1, got n_gpus={n_gpus}, gpus_per_node={gpus_per_node}"
        )
    for name, val in (
        ("mtbf_min", mtbf_min),
        ("ckpt_gib", ckpt_gib),
        ("pfs_bw_gib_s", pfs_bw_gib_s),
        ("r_cold_min", r_cold_min),
        ("tau_naive_min", tau_naive_min),
        ("delta_async_min", delta_async_min),
        ("r_warm_min", r_warm_min),
        ("tau_async_chosen_min", tau_async_chosen_min),
        ("t_step_base_s", t_step_base_s),
        ("t_step_slow_s", t_step_slow_s),
    ):
        _check_positive(name, val)
    if not (0.0 <= spare_pct < 1.0):
        raise ValueError(f"spare_pct must be in [0, 1), got {spare_pct}")
    if t_step_slow_s < t_step_base_s:
        raise ValueError("t_step_slow_s must be >= t_step_base_s")

    n_nodes = n_gpus // gpus_per_node
    delta_sync_min = (ckpt_gib / pfs_bw_gib_s) / 60.0

    ettr_naive = _ettr(tau_naive_min, delta_sync_min, r_cold_min, mtbf_min)

    tau_young = math.sqrt(2.0 * delta_sync_min * mtbf_min)
    tau_exact_sync = max(1e-6, tau_young - delta_sync_min)
    ratio = delta_sync_min / (2.0 * mtbf_min)
    tau_daly = max(
        1e-6,
        tau_young * (1.0 + (1.0 / 3.0) * math.sqrt(ratio) + (1.0 / 9.0) * ratio)
        - delta_sync_min,
    )
    ettr_sync_opt = _ettr(tau_exact_sync, delta_sync_min, r_cold_min, mtbf_min)
    ettr_daly = _ettr(tau_daly, delta_sync_min, r_cold_min, mtbf_min)

    tau_async_opt = max(
        1e-6, math.sqrt(2.0 * delta_async_min * mtbf_min) - delta_async_min
    )
    ettr_async_cold_r = _ettr(
        tau_async_chosen_min, delta_async_min, r_cold_min, mtbf_min
    )
    ettr_async_warm_r = _ettr(
        tau_async_chosen_min, delta_async_min, r_warm_min, mtbf_min
    )

    spare_nodes = math.ceil(n_nodes * spare_pct)
    spare_gpus = spare_nodes * gpus_per_node
    eff_gpus_naive = n_gpus * ettr_naive
    eff_gpus_async_warm = n_gpus * ettr_async_warm_r
    gained_eff_gpus = eff_gpus_async_warm - eff_gpus_naive
    spare_roi = gained_eff_gpus / spare_gpus if spare_gpus > 0 else 0.0

    slow_throughput_ratio = t_step_base_s / t_step_slow_s
    waste_fraction = 1.0 - slow_throughput_ratio
    straggler_idle_gpus = n_gpus * waste_fraction
    swap_cost_min = r_warm_min + (tau_async_chosen_min / 2.0)
    straggler_breakeven_min = (
        round(swap_cost_min / waste_fraction, 2) if waste_fraction > 0.0 else None
    )

    return {
        "model": "gpu_checkpoint_ettr",
        "chapter": "DRILL-10",
        "drill": 1,
        "n_gpus": n_gpus,
        "n_nodes": n_nodes,
        "mtbf_min": round(mtbf_min, 2),
        "delta_sync_min": round(delta_sync_min, 2),
        "ettr_naive_pct": round(ettr_naive * 100.0, 2),
        "tau_young_min": round(tau_young, 2),
        "tau_exact_sync_min": round(tau_exact_sync, 2),
        "tau_daly_min": round(tau_daly, 2),
        "ettr_sync_opt_pct": round(ettr_sync_opt * 100.0, 2),
        "ettr_daly_pct": round(ettr_daly * 100.0, 2),
        "tau_async_opt_min": round(tau_async_opt, 2),
        "tau_async_chosen_min": round(tau_async_chosen_min, 2),
        "ettr_async_cold_r_pct": round(ettr_async_cold_r * 100.0, 2),
        "ettr_async_warm_r_pct": round(ettr_async_warm_r * 100.0, 2),
        "spare_nodes": spare_nodes,
        "spare_gpus": spare_gpus,
        "eff_gpus_naive": round(eff_gpus_naive, 1),
        "eff_gpus_async_warm": round(eff_gpus_async_warm, 1),
        "gained_eff_gpus": round(gained_eff_gpus, 1),
        "spare_roi_multiple": round(spare_roi, 2),
        "straggler_throughput_pct": round(slow_throughput_ratio * 100.0, 2),
        "straggler_waste_pct": round(waste_fraction * 100.0, 2),
        "straggler_idle_gpus": round(straggler_idle_gpus, 1),
        "straggler_breakeven_min": straggler_breakeven_min,
    }


MODELS: dict[str, Callable[..., dict[str, Any]]] = {
    "az_failover_headroom": az_failover_headroom,
    "shuffle_sharding": shuffle_sharding,
    "cdn_cold_origin": cdn_cold_origin,
    "db_ddl_lag": db_ddl_lag,
    "cold_backup_rto": cold_backup_rto,
    "cache_hot_key": cache_hot_key,
    "retry_metastable": retry_metastable,
    "canary_sample_size": canary_sample_size,
    "graceful_502_window": graceful_502_window,
    "tsdb_cardinality_oom": tsdb_cardinality_oom,
    "ups_peukert_ponr": ups_peukert_ponr,
    "gpu_checkpoint_ettr": gpu_checkpoint_ettr,
}

# (help_text, [(cli_flag, kwarg_name, type_fn, default)])
CLI_SPECS: dict[str, tuple[str, list[tuple[str, str, type, Any]]]] = {
    "az_failover_headroom": (
        "DRILL-01 #1: Tri-AZ failover capacity wall, retry+cold amp & 5-AZ N+2",
        [
            ("--q0-rps", "q0_rps", float, 180_000.0),
            ("--n-az", "n_az", int, 3),
            ("--c-az-rps", "c_az_rps", float, 100_000.0),
            ("--rho-safe", "rho_safe", float, 0.80),
            ("--service-ms", "service_ms", float, 8.0),
            ("--retry-factor", "retry_factor", float, 1.18),
            ("--cold-factor", "cold_factor", float, 1.12),
            ("--retry-capped", "retry_capped", float, 1.05),
            ("--keep-ratio", "keep_ratio", float, 0.80),
            ("--n-az-n2", "n_az_n2", int, 5),
        ],
    ),
    "shuffle_sharding": (
        "DRILL-01 #2: Shuffle Sharding C(N, k) overlap prob & collateral tenants",
        [
            ("--n-cells", "n_cells", int, 16),
            ("--k-shard", "k_shard", int, 2),
            ("--total-tenants", "total_tenants", int, 10_000),
            ("--static-clusters", "static_clusters", int, 4),
            ("--n-cells-large", "n_cells_large", int, 32),
            ("--k-shard-large", "k_shard_large", int, 4),
        ],
    ),
    "cdn_cold_origin": (
        "DRILL-02 #1: Primary CDN cutover origin amp & Origin Shield boundary",
        [
            ("--q-total-rps", "q_total_rps", float, 400_000.0),
            ("--c-origin-rps", "c_origin_rps", float, 45_000.0),
            ("--rho-safe", "rho_safe", float, 0.80),
            ("--chr-warm", "chr_warm", float, 0.96),
            ("--chr-cold", "chr_cold", float, 0.72),
            ("--n-pops", "n_pops", int, 180),
            ("--n-shields", "n_shields", int, 4),
            ("--k-hot-keys", "k_hot_keys", int, 200),
            ("--shield-hit", "shield_hit", float, 0.75),
        ],
    ),
    "db_ddl_lag": (
        "DRILL-03 #2: Online DDL wall-clock lag slope & drain catch-up window",
        [
            ("--table-gib", "table_gib", float, 960.0),
            ("--prod-write-mibs", "prod_write_mibs", float, 25.0),
            ("--ddl-copy-mibs", "ddl_copy_mibs", float, 100.0),
            ("--replica-apply-cap-mibs", "replica_apply_cap_mibs", float, 60.0),
            ("--write-amp", "write_amp", float, 3.0),
            ("--safe-spare-ratio", "safe_spare_ratio", float, 0.80),
            ("--burst-min", "burst_min", float, 10.0),
            ("--q-orders-peak", "q_orders_peak", float, 9_600.0),
            ("--pool-max", "pool_max", int, 1_200),
            ("--t-cut-sec", "t_cut_sec", float, 0.25),
        ],
    ),
    "cold_backup_rto": (
        "DRILL-03 #5: Cold PITR copy bandwidth wall + WAL replay RTO compression",
        [
            ("--db-gib", "db_gib", float, 6_144.0),
            ("--comp-ratio", "comp_ratio", float, 2.5),
            ("--wal-gen-mibs", "wal_gen_mibs", float, 60.0),
            ("--hours-since-base", "hours_since_base", float, 14.0),
            ("--r-base-single-mibs", "r_base_single_mibs", float, 150.0),
            ("--r-wal-single-mibs", "r_wal_single_mibs", float, 80.0),
            ("--r-base-par-mibs", "r_base_par_mibs", float, 1_600.0),
            ("--r-wal-opt-mibs", "r_wal_opt_mibs", float, 220.0),
            ("--rto-target-min", "rto_target_min", float, 30.0),
            ("--ops-overhead-min", "ops_overhead_min", float, 5.0),
            ("--delay-cfg-min", "delay_cfg_min", float, 90.0),
            ("--t-mount-min", "t_mount_min", float, 2.0),
        ],
    ),
    "cache_hot_key": (
        "DRILL-04 #1: Hot-key TTL expiry stampede & Singleflight/L1 peak shaving",
        [
            ("--m-pods", "m_pods", int, 120),
            ("--q-hot-qps", "q_hot_qps", float, 150_000.0),
            ("--val-kib", "val_kib", float, 8.0),
            ("--redis-shard-cap-qps", "redis_shard_cap_qps", float, 120_000.0),
            ("--redis-nic-gbps", "redis_nic_gbps", float, 10.0),
            ("--db-cap-qps", "db_cap_qps", float, 8_000.0),
            ("--db-conn-per-pod", "db_conn_per_pod", int, 20),
            ("--l-db-norm-ms", "l_db_norm_ms", float, 12.0),
            ("--l-db-slow-ms", "l_db_slow_ms", float, 180.0),
            ("--k-aligned-keys", "k_aligned_keys", int, 200),
            ("--t-l1-s", "t_l1_s", float, 3.0),
            ("--t-redis-ttl-s", "t_redis_ttl_s", float, 60.0),
        ],
    ),
    "retry_metastable": (
        "DRILL-05 #1: Multi-hop retry amplification & retry budget threshold",
        [
            ("--q0-rps", "q0_rps", float, 20_000.0),
            ("--c-cap-rps", "c_cap_rps", float, 30_000.0),
            ("--s-base-ms", "s_base_ms", float, 15.0),
            ("--hops", "hops", int, 3),
            ("--max-retries", "max_retries", int, 2),
            ("--p-trig", "p_trig", float, 0.45),
            ("--p-lock", "p_lock", float, 0.35),
            ("--overload-goodput-ratio", "overload_goodput_ratio", float, 0.75),
            ("--rho-safe", "rho_safe", float, 0.80),
            ("--retry-budget", "retry_budget", float, 0.10),
            ("--trig-dur-s", "trig_dur_s", float, 20.0),
        ],
    ),
    "canary_sample_size": (
        "DRILL-05 #5: Canary two-proportion z-test sample size & Sidak FWER",
        [
            ("--p0", "p0", float, 0.0010),
            ("--p1", "p1", float, 0.0015),
            ("--alpha", "alpha", float, 0.05),
            ("--power", "power", float, 0.80),
            ("--q-canary-rps", "q_canary_rps", float, 100.0),
            ("--window-s", "window_s", float, 300.0),
            ("--m-looks", "m_looks", int, 10),
            ("--q-stress-rps", "q_stress_rps", float, 130.0),
            ("--q-ring1-rps", "q_ring1_rps", float, 500.0),
        ],
    ),
    "graceful_502_window": (
        "DRILL-06 #5: EndpointSlice propagation blackhole & rolling 502 count",
        [
            ("--n-pods", "n_pods", int, 60),
            ("--q0-rps", "q0_rps", float, 30_000.0),
            ("--wave-size", "wave_size", int, 6),
            ("--l-avg-s", "l_avg_s", float, 0.04),
            ("--l-max-s", "l_max_s", float, 8.0),
            ("--app-close-s", "app_close_s", float, 0.2),
            ("--prop-p99-s", "prop_p99_s", float, 4.5),
            ("--prop-eff-mean-s", "prop_eff_mean_s", float, 2.25),
            ("--rollout-window-s", "rollout_window_s", float, 600.0),
            ("--slo", "slo", float, 0.9999),
            ("--prestop-s", "prestop_s", float, 10.0),
            ("--sigkill-buf-s", "sigkill_buf_s", float, 10.0),
        ],
    ),
    "tsdb_cardinality_oom": (
        "DRILL-08 #4: High-cardinality label explosion & TSDB OOM countdown",
        [
            ("--baseline-logical-series", "baseline_logical_series", int, 8_000_000),
            ("--rf", "rf", int, 3),
            ("--shards", "shards", int, 8),
            ("--shard-ram-gib", "shard_ram_gib", float, 64.0),
            ("--safe-ram-ratio", "safe_ram_ratio", float, 0.80),
            ("--mem-per-series-kib", "mem_per_series_kib", float, 10.0),
            ("--new-ids-per-min", "new_ids_per_min", int, 10_000),
            ("--hist-series-per-combo", "hist_series_per_combo", int, 15),
            ("--methods", "methods", int, 2),
            ("--wal-replay-mult", "wal_replay_mult", float, 1.4),
            ("--tier0-logical-series", "tier0_logical_series", int, 120_000),
        ],
    ),
    "ups_peukert_ponr": (
        "DRILL-09 #2: UPS Peukert derating, load-shedding safety line & PONR",
        [
            ("--p-rated-kw", "p_rated_kw", float, 1_000.0),
            ("--p-actual-kw", "p_actual_kw", float, 1_150.0),
            ("--t-nom-min", "t_nom_min", float, 15.0),
            ("--peukert-k", "peukert_k", float, 1.25),
            ("--eta-inv-nom", "eta_inv_nom", float, 0.95),
            ("--eta-inv-act", "eta_inv_act", float, 0.94),
            ("--soh", "soh", float, 0.80),
            ("--lvd-margin", "lvd_margin", float, 0.90),
            ("--t-shutdown-sec", "t_shutdown_sec", float, 330.0),
            ("--t-decision-min", "t_decision_min", float, 3.0),
            ("--t-shed-min", "t_shed_min", float, 2.0),
            ("--shed-frac", "shed_frac", float, 0.45),
        ],
    ),
    "gpu_checkpoint_ettr": (
        "DRILL-10 #1: Large-scale GPU Young-Daly optimal checkpoint & async ETTR",
        [
            ("--n-gpus", "n_gpus", int, 16_384),
            ("--gpus-per-node", "gpus_per_node", int, 8),
            ("--mtbf-min", "mtbf_min", float, 180.0),
            ("--ckpt-gib", "ckpt_gib", float, 6_480.0),
            ("--pfs-bw-gib-s", "pfs_bw_gib_s", float, 36.0),
            ("--r-cold-min", "r_cold_min", float, 15.0),
            ("--tau-naive-min", "tau_naive_min", float, 60.0),
            ("--delta-async-min", "delta_async_min", float, 0.10),
            ("--r-warm-min", "r_warm_min", float, 5.0),
            ("--tau-async-chosen-min", "tau_async_chosen_min", float, 6.0),
            ("--spare-pct", "spare_pct", float, 0.02),
            ("--t-step-base-s", "t_step_base_s", float, 4.0),
            ("--t-step-slow-s", "t_step_slow_s", float, 5.6),
        ],
    ),
}


def _format_summary(name: str, res: dict[str, Any]) -> str:
    """Format a compact one-block human-readable summary for a model result."""
    chapter = res.get("chapter", "")
    drill = res.get("drill", "")
    header = f"[{chapter} #{drill}] {name}"
    items = [
        f"{k}={v}" for k, v in res.items() if k not in {"model", "chapter", "drill"}
    ]
    return f"{header}\n  " + ", ".join(items)


def run_all() -> dict[str, dict[str, Any]]:
    """Run all 12 core review-drill models with their book-anchored defaults."""
    return {name: fn() for name, fn in MODELS.items()}


def _run_calc_script(target: str, as_json: bool) -> str:
    calc_dir = ROOT / "calc"
    scripts = (
        sorted(calc_dir.glob("[0-9][0-9].py"))
        if target == "all"
        else [calc_dir / f"{int(target):02d}.py"]
    )
    chunks = []
    for p in scripts:
        if not p.is_file():
            raise ValueError(f"calc script not found: {p}")
        cmd = [sys.executable, str(p)] + (["--json"] if as_json else [])
        res = subprocess.run(cmd, check=True, capture_output=True, text=True)
        chunks.append(
            f"--- {p.name} ---\n{res.stdout.rstrip()}"
            if target == "all"
            else res.stdout.rstrip()
        )
    return "\n".join(chunks)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arith.py",
        description="12 high-frequency back-of-the-envelope models for SRE Review Drills.",
    )
    parser.add_argument(
        "--all", action="store_true", help="Run all 12 core models with defaults"
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit structured JSON output"
    )
    sub = parser.add_subparsers(dest="command")

    for name, (help_text, opt_defs) in CLI_SPECS.items():
        sp = sub.add_parser(name, help=help_text)
        sp.add_argument(
            "--json", dest="sub_json", action="store_true", help="Emit JSON output"
        )
        for flag, kwarg, conv, default in opt_defs:
            sp.add_argument(flag, dest=kwarg, type=conv, default=default)

    prun = sub.add_parser("run", help="Execute a chapter script calc/NN.py (or all)")
    prun.add_argument(
        "--json", dest="sub_json", action="store_true", help="Emit JSON output"
    )
    prun.add_argument("target", nargs="?", default="all")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    as_json = bool(args.json or getattr(args, "sub_json", False))

    if args.all:
        payload = run_all()
        if as_json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(
                "=== SRE Review Drills: 12 Back-of-the-Envelope Arithmetic Models ==="
            )
            for name, res in payload.items():
                print(_format_summary(name, res))
        return 0

    if not args.command:
        parser.print_help()
        return 2

    try:
        if args.command == "run":
            print(_run_calc_script(args.target, as_json))
            return 0
        _, opt_defs = CLI_SPECS[args.command]
        kwargs = {kwarg: getattr(args, kwarg) for _, kwarg, _, _ in opt_defs}
        res = MODELS[args.command](**kwargs)
    except (ValueError, ZeroDivisionError, KeyError) as exc:
        print(f"bad arguments for {args.command}: {exc}", file=sys.stderr)
        return 2

    if as_json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
    else:
        print(_format_summary(args.command, res))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
