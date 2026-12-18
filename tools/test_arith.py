"""Tests for tools/arith.py and calc/01.py..10.py: python3 -m unittest discover -s tools -v"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

import arith

ROOT = Path(__file__).resolve().parent.parent


class ArithFormulaTest(unittest.TestCase):
    def test_az_failover_headroom(self) -> None:
        r = arith.az_failover_headroom()
        self.assertEqual(r["chapter"], "DRILL-01")
        self.assertEqual(r["drill"], 1)
        self.assertAlmostEqual(r["rho_daily"], 0.6, places=4)
        self.assertAlmostEqual(r["w_daily_ms"], 20.0, places=2)
        self.assertAlmostEqual(r["q_fail_ideal_az_rps"], 90_000.0, places=1)
        self.assertAlmostEqual(r["rho_fail_ideal"], 0.9, places=4)
        self.assertAlmostEqual(r["w_fail_ideal_ms"], 80.0, places=2)
        self.assertAlmostEqual(r["k_amp"], 1.3216, places=4)
        self.assertAlmostEqual(r["q_eff_az_rps"], 118_944.0, places=1)
        self.assertAlmostEqual(r["rho_eff"], 1.1894, places=4)
        self.assertAlmostEqual(r["backlog_per_sec"], 18_944.0, places=1)
        self.assertAlmostEqual(r["backlog_30s"], 568_320.0, places=1)
        self.assertAlmostEqual(r["c_az_req_n1_rps"], 148_680.0, places=1)
        self.assertAlmostEqual(r["total_cap_req_n1_rps"], 446_040.0, places=1)
        self.assertAlmostEqual(r["max_daily_util_n1"], 0.4036, places=4)
        self.assertAlmostEqual(r["cap_expansion_pct"], 48.68, places=2)
        self.assertAlmostEqual(r["q_eff_mitigated_az_rps"], 84_672.0, places=1)
        self.assertAlmostEqual(r["rho_eff_mitigated"], 0.8467, places=4)
        self.assertAlmostEqual(r["rho_warm_mitigated"], 0.756, places=4)
        self.assertAlmostEqual(r["c_az_n2_3az_rps"], 225_000.0, places=1)
        self.assertAlmostEqual(r["total_n2_3az_rps"], 675_000.0, places=1)
        self.assertAlmostEqual(r["c_az_n2_5az_rps"], 75_000.0, places=1)
        self.assertAlmostEqual(r["total_n2_5az_rps"], 375_000.0, places=1)
        self.assertAlmostEqual(r["n2_5az_saving_pct"], 44.44, places=2)
        with self.assertRaises(ValueError):
            arith.az_failover_headroom(n_az=1)
        with self.assertRaises(ValueError):
            arith.az_failover_headroom(rho_safe=1.0)
        with self.assertRaises(ValueError):
            arith.az_failover_headroom(retry_factor=0.9)

    def test_shuffle_sharding(self) -> None:
        r = arith.shuffle_sharding()
        self.assertEqual(r["chapter"], "DRILL-01")
        self.assertEqual(r["drill"], 2)
        self.assertEqual(r["single_cell_collateral_tenants"], 624)
        self.assertEqual(r["static_collateral_tenants"], 2_500)
        self.assertEqual(r["comb_nk"], 120)
        self.assertAlmostEqual(r["p_full_overlap_pct"], 0.8333, places=4)
        self.assertAlmostEqual(r["p_ge1_overlap_pct"], 24.17, places=2)
        self.assertAlmostEqual(r["p_eq1_overlap_pct"], 23.33, places=2)
        self.assertAlmostEqual(r["exp_full_overlap_tenants"], 83.33, places=2)
        self.assertEqual(r["comb_large"], 35_960)
        self.assertAlmostEqual(r["p_full_large_pct"], 0.00278, places=5)
        self.assertAlmostEqual(r["p_ge2_large_pct"], 6.62, places=2)
        self.assertAlmostEqual(r["exp_full_large_tenants"], 0.28, places=2)
        self.assertAlmostEqual(r["blast_reduction_vs_static_x"], 30.0, places=2)
        with self.assertRaises(ValueError):
            arith.shuffle_sharding(n_cells=4, k_shard=4)
        with self.assertRaises(ValueError):
            arith.shuffle_sharding(total_tenants=0)

    def test_cdn_cold_origin(self) -> None:
        r = arith.cdn_cold_origin()
        self.assertEqual(r["chapter"], "DRILL-02")
        self.assertEqual(r["drill"], 1)
        self.assertAlmostEqual(r["c_origin_safe_rps"], 36_000.0, places=1)
        self.assertAlmostEqual(r["q_origin_norm_rps"], 16_000.0, places=1)
        self.assertAlmostEqual(r["rho_origin_norm"], 0.3556, places=4)
        self.assertAlmostEqual(r["amp_cold"], 7.0, places=2)
        self.assertAlmostEqual(r["q_origin_cold_rps"], 112_000.0, places=1)
        self.assertAlmostEqual(r["rho_origin_cold"], 2.4889, places=4)
        self.assertAlmostEqual(r["backlog_per_sec"], 67_000.0, places=1)
        self.assertAlmostEqual(r["backlog_10s"], 670_000.0, places=1)
        self.assertEqual(r["fanout_raw_reqs"], 36_000)
        self.assertEqual(r["fanout_shielded_reqs"], 800)
        self.assertAlmostEqual(r["fanout_reduction_x"], 45.0, places=1)
        self.assertAlmostEqual(r["fanout_reduction_pct"], 97.78, places=2)
        self.assertAlmostEqual(r["miss_shielded"], 0.07, places=4)
        self.assertAlmostEqual(r["q_origin_shielded_rps"], 28_000.0, places=1)
        self.assertAlmostEqual(r["rho_origin_shielded"], 0.6222, places=4)
        self.assertAlmostEqual(r["min_shield_hit_safe_pct"], 67.86, places=2)
        with self.assertRaises(ValueError):
            arith.cdn_cold_origin(chr_warm=0.80, chr_cold=0.90)
        with self.assertRaises(ValueError):
            arith.cdn_cold_origin(n_pops=10, n_shields=11)

    def test_db_ddl_lag(self) -> None:
        r = arith.db_ddl_lag()
        self.assertEqual(r["chapter"], "DRILL-03")
        self.assertEqual(r["drill"], 2)
        self.assertEqual(r["table_mib"], 983_040)
        self.assertAlmostEqual(r["w_in_mibs"], 125.0, places=2)
        self.assertAlmostEqual(r["replica_spare_logical_mibs"], 35.0, places=2)
        self.assertAlmostEqual(r["backlog_growth_mibs"], 65.0, places=2)
        self.assertAlmostEqual(r["lag_growth_sec_per_sec"], 0.52, places=4)
        self.assertAlmostEqual(r["lag_added_min"], 5.2, places=2)
        self.assertAlmostEqual(r["backlog_gib"], 38.09, places=2)
        self.assertAlmostEqual(r["drain_time_min"], 18.57, places=2)
        self.assertAlmostEqual(r["r_safe_logical_mibs"], 28.0, places=2)
        self.assertAlmostEqual(r["r_safe_phys_mibs"], 84.0, places=2)
        self.assertAlmostEqual(r["t_copy_sec"], 35_108.6, places=1)
        self.assertAlmostEqual(r["t_copy_hours"], 9.75, places=2)
        self.assertAlmostEqual(r["t_pool_exhaust_ms"], 125.0, places=1)
        self.assertEqual(r["queued_peak"], 2_400)
        self.assertAlmostEqual(r["queued_peak_pct"], 200.0, places=2)
        with self.assertRaises(ValueError):
            arith.db_ddl_lag(prod_write_mibs=60.0, replica_apply_cap_mibs=60.0)
        with self.assertRaises(ValueError):
            arith.db_ddl_lag(table_gib=0.0)

    def test_cold_backup_rto(self) -> None:
        r = arith.cold_backup_rto()
        self.assertEqual(r["chapter"], "DRILL-03")
        self.assertEqual(r["drill"], 5)
        self.assertAlmostEqual(r["compressed_gib"], 2_457.6, places=1)
        self.assertAlmostEqual(r["wal_gib"], 2_953.125, places=3)
        self.assertEqual(r["wal_segments"], 189_000)
        self.assertAlmostEqual(r["t_base_single_h"], 11.65, places=2)
        self.assertAlmostEqual(r["t_wal_single_h"], 10.50, places=2)
        self.assertAlmostEqual(r["t_total_single_h"], 22.15, places=2)
        self.assertAlmostEqual(r["naive_over_target_ratio"], 44.30, places=2)
        self.assertAlmostEqual(r["t_base_par_min"], 65.54, places=2)
        self.assertAlmostEqual(r["t_wal_opt_min"], 229.09, places=2)
        self.assertAlmostEqual(r["t_total_par_min"], 294.63, places=2)
        self.assertAlmostEqual(r["t_total_par_h"], 4.91, places=2)
        self.assertAlmostEqual(r["par_over_target_ratio"], 9.82, places=2)
        self.assertAlmostEqual(r["speedup_ratio"], 3.6667, places=4)
        self.assertAlmostEqual(r["d_max_min"], 91.67, places=2)
        self.assertAlmostEqual(r["t_replay_delay_min"], 24.55, places=2)
        self.assertAlmostEqual(r["rto_delayed_min"], 29.55, places=2)
        self.assertAlmostEqual(r["t_replay_1h_min"], 16.36, places=2)
        self.assertAlmostEqual(r["rto_cow_1h_min"], 23.36, places=2)
        with self.assertRaises(ValueError):
            arith.cold_backup_rto(rto_target_min=5.0, ops_overhead_min=5.0)
        with self.assertRaises(ValueError):
            arith.cold_backup_rto(db_gib=-1.0)

    def test_cache_hot_key(self) -> None:
        r = arith.cache_hot_key()
        self.assertEqual(r["chapter"], "DRILL-04")
        self.assertEqual(r["drill"], 1)
        self.assertAlmostEqual(r["shard_cpu_util_pct"], 125.0, places=2)
        self.assertAlmostEqual(r["hot_egress_gbps"], 9.8304, places=4)
        self.assertAlmostEqual(r["nic_util_pct"], 98.3, places=2)
        self.assertAlmostEqual(r["db_overload_x"], 18.75, places=2)
        self.assertEqual(r["misses_in_norm_window"], 1_800)
        self.assertEqual(r["inflight_slow_total"], 27_000)
        self.assertEqual(r["db_pool_total"], 2_400)
        self.assertAlmostEqual(r["db_pool_overload_x"], 11.25, places=2)
        self.assertEqual(r["sf_db_queries_1key"], 120)
        self.assertEqual(r["sf_db_queries_wave"], 24_000)
        self.assertAlmostEqual(r["sf_wave_db_ratio"], 3.0, places=2)
        self.assertAlmostEqual(r["sf_wave_pool_ratio"], 10.0, places=2)
        self.assertAlmostEqual(r["redis_qps_with_l1"], 40.0, places=1)
        self.assertAlmostEqual(r["redis_qps_reduction_x"], 3_750.0, places=1)
        self.assertAlmostEqual(r["redis_bw_with_l1_mbps"], 2.621, places=3)
        self.assertAlmostEqual(r["db_qps_logical_wave"], 3.33, places=2)
        self.assertAlmostEqual(r["db_load_share_pct"], 0.0417, places=4)
        with self.assertRaises(ValueError):
            arith.cache_hot_key(m_pods=0)
        with self.assertRaises(ValueError):
            arith.cache_hot_key(t_l1_s=0.0)

    def test_retry_metastable(self) -> None:
        r = arith.retry_metastable()
        self.assertEqual(r["chapter"], "DRILL-05")
        self.assertEqual(r["drill"], 1)
        self.assertAlmostEqual(r["rho0"], 0.6667, places=4)
        self.assertAlmostEqual(r["w0_ms"], 45.0, places=2)
        self.assertEqual(r["max_amp"], 27)
        self.assertAlmostEqual(r["q_ceiling_rps"], 540_000.0, places=1)
        self.assertAlmostEqual(r["e1_trig"], 1.6525, places=4)
        self.assertAlmostEqual(r["amp_trig"], 4.5126, places=4)
        self.assertAlmostEqual(r["q_eff_trig_rps"], 90_251.5, places=1)
        self.assertAlmostEqual(r["rho_trig"], 3.0084, places=4)
        self.assertAlmostEqual(r["backlog_per_sec"], 60_251.5, places=1)
        self.assertAlmostEqual(r["backlog_window"], 1_205_029.9, places=1)
        self.assertAlmostEqual(r["c_over_rps"], 22_500.0, places=1)
        self.assertAlmostEqual(r["e1_lock"], 1.4725, places=4)
        self.assertAlmostEqual(r["amp_lock"], 3.1928, places=4)
        self.assertAlmostEqual(r["q_eff_lock_rps"], 63_855.1, places=1)
        self.assertAlmostEqual(r["rho_lock_over"], 2.838, places=4)
        self.assertAlmostEqual(r["q_in_max_over_rps"], 5_637.8, places=1)
        self.assertAlmostEqual(r["shed_pct_over"], 71.81, places=2)
        self.assertAlmostEqual(r["q_in_max_nom_rps"], 7_517.0, places=1)
        self.assertAlmostEqual(r["shed_pct_nom"], 62.41, places=2)
        self.assertAlmostEqual(r["q_eff_budget_rps"], 22_000.0, places=1)
        self.assertAlmostEqual(r["rho_budget"], 0.7333, places=4)
        self.assertAlmostEqual(r["max_safe_budget_pct"], 20.0, places=2)
        with self.assertRaises(ValueError):
            arith.retry_metastable(hops=0)
        with self.assertRaises(ValueError):
            arith.retry_metastable(p_trig=1.0)
        with self.assertRaises(ValueError):
            arith.retry_metastable(retry_budget=-0.05)

    def test_canary_sample_size(self) -> None:
        r = arith.canary_sample_size()
        self.assertEqual(r["chapter"], "DRILL-05")
        self.assertEqual(r["drill"], 5)
        self.assertEqual(r["n_samples_window"], 30_000)
        self.assertAlmostEqual(r["exp_err_h0"], 30.0, places=1)
        self.assertAlmostEqual(r["exp_err_h1"], 45.0, places=1)
        self.assertEqual(r["n_req_1s"], 35_737)
        self.assertEqual(r["n_req_2s"], 78_390)
        self.assertAlmostEqual(r["power_window_pct"], 41.03, places=2)
        self.assertAlmostEqual(r["miss_prob_window_pct"], 58.97, places=2)
        self.assertAlmostEqual(r["fwer_sidak_pct"], 40.13, places=2)
        self.assertAlmostEqual(r["t_req_2s_stress_s"], 603.0, places=1)
        self.assertAlmostEqual(r["t_req_2s_stress_min"], 10.05, places=2)
        self.assertAlmostEqual(r["t_req_2s_ring1_s"], 156.8, places=1)
        self.assertAlmostEqual(r["t_req_2s_ring1_min"], 2.61, places=2)
        with self.assertRaises(ValueError):
            arith.canary_sample_size(p0=0.01, p1=0.01)
        with self.assertRaises(ValueError):
            arith.canary_sample_size(alpha=0.0)
        with self.assertRaises(ValueError):
            arith.canary_sample_size(m_looks=0)

    def test_graceful_502_window(self) -> None:
        r = arith.graceful_502_window()
        self.assertEqual(r["chapter"], "DRILL-06")
        self.assertEqual(r["drill"], 5)
        self.assertAlmostEqual(r["q_pod_rps"], 500.0, places=1)
        self.assertEqual(r["n_waves"], 10)
        self.assertAlmostEqual(r["worst_blackhole_s"], 4.3, places=2)
        self.assertAlmostEqual(r["eff_blackhole_s"], 2.05, places=2)
        self.assertEqual(r["err_502_per_pod"], 1_025)
        self.assertEqual(r["err_502_per_wave"], 6_150)
        self.assertEqual(r["err_502_total_rollout"], 61_500)
        self.assertEqual(r["inflight_per_pod"], 20)
        self.assertEqual(r["inflight_severed_total"], 1_200)
        self.assertAlmostEqual(r["rollout_err_rate_pct"], 0.3417, places=4)
        self.assertAlmostEqual(r["burn_rate_rollout"], 34.17, places=2)
        self.assertEqual(r["monthly_err_budget"], 7_776_000)
        self.assertAlmostEqual(r["monthly_budget_pct_per_rollout"], 0.79, places=2)
        self.assertAlmostEqual(r["drain_s"], 10.0, places=1)
        self.assertAlmostEqual(r["min_grace_period_s"], 30.0, places=1)
        self.assertEqual(r["extra_rollout_s"], 200)
        self.assertAlmostEqual(r["extra_rollout_min"], 3.33, places=2)
        with self.assertRaises(ValueError):
            arith.graceful_502_window(n_pods=5, wave_size=6)
        with self.assertRaises(ValueError):
            arith.graceful_502_window(slo=1.0)

    def test_tsdb_cardinality_oom(self) -> None:
        r = arith.tsdb_cardinality_oom()
        self.assertEqual(r["chapter"], "DRILL-08")
        self.assertEqual(r["drill"], 4)
        self.assertEqual(r["baseline_per_shard"], 3_000_000)
        self.assertAlmostEqual(r["baseline_ram_gib"], 28.61, places=2)
        self.assertAlmostEqual(r["baseline_ram_pct"], 44.7, places=2)
        self.assertAlmostEqual(r["safe_ram_gib"], 51.2, places=2)
        self.assertEqual(r["new_logical_per_min"], 300_000)
        self.assertAlmostEqual(r["new_logical_per_s"], 5_000.0, places=1)
        self.assertEqual(r["new_per_shard_per_min"], 112_500)
        self.assertAlmostEqual(r["ram_growth_gib_min"], 1.0729, places=4)
        self.assertAlmostEqual(r["time_to_warn_min"], 21.06, places=2)
        self.assertAlmostEqual(r["time_to_oom_min"], 32.99, places=2)
        self.assertEqual(r["series_at_oom_per_shard"], 6_710_886)
        self.assertAlmostEqual(r["wal_replay_peak_gib"], 89.6, places=2)
        self.assertEqual(r["junk_logical_2h"], 36_000_000)
        self.assertAlmostEqual(r["junk_ratio_to_base"], 4.5, places=2)
        self.assertAlmostEqual(r["tier0_ram_gib"], 0.43, places=2)
        self.assertAlmostEqual(r["tier0_share_pct"], 1.5, places=2)
        with self.assertRaises(ValueError):
            arith.tsdb_cardinality_oom(shards=0)
        with self.assertRaises(ValueError):
            arith.tsdb_cardinality_oom(wal_replay_mult=0.9)

    def test_ups_peukert_ponr(self) -> None:
        r = arith.ups_peukert_ponr()
        self.assertEqual(r["chapter"], "DRILL-09")
        self.assertEqual(r["drill"], 2)
        self.assertAlmostEqual(r["i_ratio"], 1.1622, places=4)
        self.assertAlmostEqual(r["t_linear_new_min"], 12.91, places=2)
        self.assertAlmostEqual(r["t_peukert_new_min"], 12.43, places=2)
        self.assertAlmostEqual(r["t_hard_lvd_min"], 9.94, places=2)
        self.assertAlmostEqual(r["t_hard_lvd_sec"], 596.6, places=1)
        self.assertAlmostEqual(r["t_safe_lvd_min"], 8.95, places=2)
        self.assertAlmostEqual(r["t_safe_lvd_sec"], 537.0, places=1)
        self.assertAlmostEqual(r["t_shutdown_min"], 5.5, places=2)
        self.assertAlmostEqual(r["ponr_no_shed_min"], 3.45, places=2)
        self.assertAlmostEqual(r["slack_at_decision_sec"], 27.0, places=1)
        self.assertAlmostEqual(r["p_shed_kw"], 632.5, places=1)
        self.assertAlmostEqual(r["i_ratio_shed"], 0.6325, places=4)
        self.assertAlmostEqual(r["cap_used_at_shed_pct"], 20.11, places=2)
        self.assertAlmostEqual(r["t_full_shed_hard_min"], 21.27, places=2)
        self.assertAlmostEqual(r["t_total_shed_hard_min"], 19.0, places=2)
        self.assertAlmostEqual(r["t_total_shed_safe_min"], 16.87, places=2)
        self.assertAlmostEqual(r["ponr_with_shed_min"], 11.37, places=2)
        self.assertAlmostEqual(r["extra_hard_time_min"], 9.05, places=2)
        self.assertAlmostEqual(r["peukert_boost_ratio"], 2.14, places=2)
        with self.assertRaises(ValueError):
            arith.ups_peukert_ponr(peukert_k=0.95)
        with self.assertRaises(ValueError):
            arith.ups_peukert_ponr(shed_frac=1.0)
        with self.assertRaises(ValueError):
            arith.ups_peukert_ponr(soh=0.0)

    def test_gpu_checkpoint_ettr(self) -> None:
        r = arith.gpu_checkpoint_ettr()
        self.assertEqual(r["chapter"], "DRILL-10")
        self.assertEqual(r["drill"], 1)
        self.assertEqual(r["n_nodes"], 2_048)
        self.assertAlmostEqual(r["delta_sync_min"], 3.0, places=2)
        self.assertAlmostEqual(r["ettr_naive_pct"], 72.53, places=2)
        self.assertAlmostEqual(r["tau_young_min"], 32.86, places=2)
        self.assertAlmostEqual(r["tau_exact_sync_min"], 29.86, places=2)
        self.assertAlmostEqual(r["tau_daly_min"], 30.89, places=2)
        self.assertAlmostEqual(r["ettr_sync_opt_pct"], 76.22, places=2)
        self.assertAlmostEqual(r["ettr_daly_pct"], 76.22, places=2)
        self.assertAlmostEqual(r["tau_async_opt_min"], 5.9, places=2)
        self.assertAlmostEqual(r["ettr_async_cold_r_pct"], 89.26, places=2)
        self.assertAlmostEqual(r["ettr_async_warm_r_pct"], 94.08, places=2)
        self.assertEqual(r["spare_nodes"], 41)
        self.assertEqual(r["spare_gpus"], 328)
        self.assertAlmostEqual(r["eff_gpus_naive"], 11_882.9, places=1)
        self.assertAlmostEqual(r["eff_gpus_async_warm"], 15_414.2, places=1)
        self.assertAlmostEqual(r["gained_eff_gpus"], 3_531.3, places=1)
        self.assertAlmostEqual(r["spare_roi_multiple"], 10.77, places=2)
        self.assertAlmostEqual(r["straggler_throughput_pct"], 71.43, places=2)
        self.assertAlmostEqual(r["straggler_waste_pct"], 28.57, places=2)
        self.assertAlmostEqual(r["straggler_idle_gpus"], 4_681.1, places=1)
        self.assertAlmostEqual(r["straggler_breakeven_min"], 28.0, places=2)
        with self.assertRaises(ValueError):
            arith.gpu_checkpoint_ettr(n_gpus=4, gpus_per_node=8)
        with self.assertRaises(ValueError):
            arith.gpu_checkpoint_ettr(t_step_base_s=5.0, t_step_slow_s=4.0)
        with self.assertRaises(ValueError):
            arith.gpu_checkpoint_ettr(mtbf_min=0.0)


class ArithCliTest(unittest.TestCase):
    def test_all_mode_text_and_json(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = arith.main(["--all"])
        self.assertEqual(rc, 0)
        text = out.getvalue()
        self.assertEqual(len(arith.MODELS), 12)
        for name in arith.MODELS:
            self.assertIn(name, text)

        out_json = io.StringIO()
        with contextlib.redirect_stdout(out_json):
            rc_json = arith.main(["--all", "--json"])
        self.assertEqual(rc_json, 0)
        data = json.loads(out_json.getvalue())
        self.assertEqual(set(data.keys()), set(arith.MODELS.keys()))

    def test_subcommand_cli_and_errors(self) -> None:
        for name in arith.MODELS:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = arith.main([name, "--json"])
            self.assertEqual(rc, 0, msg=f"subcommand {name} failed")
            parsed = json.loads(out.getvalue())
            self.assertEqual(parsed["model"], name)

        out_run = io.StringIO()
        with contextlib.redirect_stdout(out_run):
            rc_run = arith.main(["run", "01", "--json"])
        self.assertEqual(rc_run, 0)
        self.assertIn("drill_1", json.loads(out_run.getvalue()))

        out_err = io.StringIO()
        with contextlib.redirect_stdout(out_err), contextlib.redirect_stderr(out_err):
            self.assertEqual(arith.main([]), 2)
            self.assertEqual(arith.main(["az_failover_headroom", "--n-az", "1"]), 2)
            self.assertEqual(arith.main(["unknown_model"]), 2)


class CalcScriptsBatchTest(unittest.TestCase):
    def test_all_10_calc_scripts_json_and_exit_zero(self) -> None:
        calc_dir = ROOT / "calc"
        expected = [f"{i:02d}.py" for i in range(1, 11)]
        actual = sorted(p.name for p in calc_dir.glob("[0-9][0-9].py"))
        self.assertEqual(actual, expected)

        for filename in expected:
            script = calc_dir / filename
            with self.subTest(script=filename):
                res = subprocess.run(
                    [sys.executable, str(script), "--json"],
                    cwd=str(ROOT),
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                self.assertEqual(
                    res.returncode,
                    0,
                    msg=f"{filename} --json exited {res.returncode}: {res.stderr}",
                )
                parsed = json.loads(res.stdout)
                self.assertIsInstance(parsed, dict)
                self.assertTrue(parsed, msg=f"{filename} --json emitted empty JSON")


if __name__ == "__main__":
    unittest.main()
