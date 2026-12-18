#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-07 (IaC Blast Radius, Fleet Upgrades & Zero-Dep Cold Start).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def drill_1_iac_state_blast_radius() -> dict:
    """Drill 1: Monolithic Terraform State lock saturation, blast radius split, OPA gate & DB RTO."""
    r_mono = 4_200  # total cloud resources in monolithic state
    api_calls_per_res = 3  # average read API calls per resource during refresh
    api_rate_rps = 12.0  # effective cloud API rate limit per state run

    # Monolithic state refresh duration and lock contention
    mono_calls = r_mono * api_calls_per_res  # 12,600
    t_refresh_mono_sec = mono_calls / api_rate_rps  # 1,050.0 s
    t_refresh_mono_min = t_refresh_mono_sec / 60.0  # 17.5 min

    prs_peak_window = 18  # PRs arriving in 4-hour daily peak window
    peak_hours = 4.0
    lambda_pr_per_h = prs_peak_window / peak_hours  # 4.5 runs/h
    rho_lock_mono = lambda_pr_per_h * (t_refresh_mono_min / 60.0)  # 1.3125 > 1.0 (unstable)

    # Split topology: 3 Regions x (3 Foundation/Data/Cluster layers + 4 App Cells) = 21 states
    n_regions = 3
    infra_layers_per_region = 3  # Foundation, Data, Cluster
    app_cells_per_region = 4
    n_infra_states = n_regions * infra_layers_per_region  # 9
    n_app_states = n_regions * app_cells_per_region  # 12
    n_total_states = n_infra_states + n_app_states  # 21

    r_infra_per_state = 180  # 9 * 180 = 1,620 infra/data/cluster resources
    r_app_per_state = 215  # 12 * 215 = 2,580 app resources (total = 4,200)
    assert n_infra_states * r_infra_per_state + n_app_states * r_app_per_state == r_mono

    t_refresh_infra_sec = (r_infra_per_state * api_calls_per_res) / api_rate_rps  # 45.0 s
    t_refresh_app_sec = (r_app_per_state * api_calls_per_res) / api_rate_rps  # 53.75 s
    blast_radius_data_pct = (r_infra_per_state / r_mono) * 100.0  # 4.29%
    blast_radius_reduction_pct = (1.0 - r_infra_per_state / r_mono) * 100.0  # 95.71%

    # Peak PR lock utilization on App state (75% of PRs hit App across 12 states)
    lambda_app_per_state_h = (lambda_pr_per_h * 0.75) / n_app_states  # 0.28125 / h
    rho_lock_app = lambda_app_per_state_h * (t_refresh_app_sec / 3600.0)  # 0.0042

    # Human review vs OPA policy gate on noisy plan
    total_diff_changes = 380
    destructive_changes = 18
    noise_ratio_pct = ((total_diff_changes - destructive_changes) / total_diff_changes) * 100.0
    p_human_catch = 0.85
    p_all_caught_human = p_human_catch**destructive_changes
    p_slip_human_pct = (1.0 - p_all_caught_human) * 100.0

    # Accidental 12 TiB RDS replacement RTO vs target 30 min
    db_size_tib = 12.0
    restore_mib_s = 250.0
    rto_restore_sec = (db_size_tib * 1024.0 * 1024.0) / restore_mib_s
    rto_restore_hours = rto_restore_sec / 3600.0
    rto_target_min = 30.0
    rto_overrun_factor = (rto_restore_sec / 60.0) / rto_target_min

    return {
        "r_mono": r_mono,
        "mono_api_calls": mono_calls,
        "t_refresh_mono_sec": round(t_refresh_mono_sec, 1),
        "t_refresh_mono_min": round(t_refresh_mono_min, 2),
        "lambda_pr_per_h": round(lambda_pr_per_h, 2),
        "rho_lock_mono": round(rho_lock_mono, 4),
        "n_total_states": n_total_states,
        "r_infra_per_state": r_infra_per_state,
        "r_app_per_state": r_app_per_state,
        "t_refresh_infra_sec": round(t_refresh_infra_sec, 2),
        "t_refresh_app_sec": round(t_refresh_app_sec, 2),
        "blast_radius_data_pct": round(blast_radius_data_pct, 2),
        "blast_radius_reduction_pct": round(blast_radius_reduction_pct, 2),
        "rho_lock_app": round(rho_lock_app, 5),
        "noise_ratio_pct": round(noise_ratio_pct, 2),
        "p_all_caught_human_pct": round(p_all_caught_human * 100.0, 2),
        "p_slip_human_pct": round(p_slip_human_pct, 2),
        "rto_restore_sec": round(rto_restore_sec, 1),
        "rto_restore_hours": round(rto_restore_hours, 2),
        "rto_overrun_factor": round(rto_overrun_factor, 2),
    }


def drill_2_break_glass_rollback() -> dict:
    """Drill 2: CI/GitOps circular dependency rollback stall, error budget burn & image pull storm."""
    slo = 0.9995
    days_in_month = 30.0
    monthly_budget_min = days_in_month * 24.0 * 60.0 * (1.0 - slo)  # 21.6 min
    incident_err_rate = 0.40  # 40% 5xx during bad release v4.12.0
    burn_rate = incident_err_rate / (1.0 - slo)  # 800x
    time_to_exhaust_month_min = monthly_budget_min / incident_err_rate  # 54.0 min
    time_to_20pct_guardrail_min = time_to_exhaust_month_min * 0.20  # 10.8 min

    # Serial availability of 6-hop delivery chain under shared regional degradation
    n_hops = 6
    a_hop_degraded = 0.80
    a_serial_degraded = a_hop_degraded**n_hops  # 0.262144
    p_fail_serial_pct = (1.0 - a_serial_degraded) * 100.0  # 73.79%

    # Rollback latency breakdown (minutes)
    t_ci_healthy_min = 3.0 + 12.0 + 2.0 + 3.0 + 6.0  # PR + build + push + Argo sync + rollout = 26.0 min
    t_ci_degraded_min = 45.0  # observed stall during degraded CI/SSO
    t_break_glass_cached_min = 1.5  # 90 s via static bundle + pinned LKG image

    budget_pct_ci_healthy = (t_ci_healthy_min * incident_err_rate / monthly_budget_min) * 100.0
    budget_pct_ci_degraded = (t_ci_degraded_min * incident_err_rate / monthly_budget_min) * 100.0
    budget_pct_break_glass = (t_break_glass_cached_min * incident_err_rate / monthly_budget_min) * 100.0

    # Image pull storm when LKG image was evicted from 600 nodes
    n_nodes = 600
    img_compressed_mib = 600.0  # compressed OCI image size
    img_gbit = (img_compressed_mib * 1024.0 * 1024.0 * 8.0) / 1e9  # 5.0331648 Gbit
    total_pull_gbit = n_nodes * img_gbit  # 3,019.90 Gbit
    reg_bw_gbps = 10.0  # central registry egress bandwidth
    t_pull_central_sec = total_pull_gbit / reg_bw_gbps  # 301.99 s
    t_pull_central_min = t_pull_central_sec / 60.0  # 5.03 min

    # With P2P (Dragonfly) across 600 nodes at 80 Gbps aggregate swarm throughput
    p2p_bw_gbps = 80.0
    t_pull_p2p_sec = total_pull_gbit / p2p_bw_gbps  # 37.75 s

    # Disk cost of pinning 2 LKG versions on node (1.8 GiB uncompressed each vs 100 GiB root disk)
    img_uncompressed_gib = 1.8
    pinned_versions = 2
    pinned_disk_gib = img_uncompressed_gib * pinned_versions  # 3.6 GiB
    node_disk_gib = 100.0
    pinned_disk_pct = (pinned_disk_gib / node_disk_gib) * 100.0

    return {
        "monthly_budget_min": round(monthly_budget_min, 2),
        "burn_rate": int(burn_rate),
        "time_to_exhaust_month_min": round(time_to_exhaust_month_min, 2),
        "time_to_20pct_guardrail_min": round(time_to_20pct_guardrail_min, 2),
        "a_serial_degraded_pct": round(a_serial_degraded * 100.0, 2),
        "p_fail_serial_pct": round(p_fail_serial_pct, 2),
        "t_ci_healthy_min": round(t_ci_healthy_min, 1),
        "t_ci_degraded_min": round(t_ci_degraded_min, 1),
        "t_break_glass_cached_min": round(t_break_glass_cached_min, 2),
        "budget_pct_ci_healthy": round(budget_pct_ci_healthy, 2),
        "budget_pct_ci_degraded": round(budget_pct_ci_degraded, 2),
        "budget_pct_break_glass": round(budget_pct_break_glass, 2),
        "img_gbit": round(img_gbit, 4),
        "total_pull_gbit": round(total_pull_gbit, 2),
        "t_pull_central_sec": round(t_pull_central_sec, 1),
        "t_pull_central_min": round(t_pull_central_min, 2),
        "t_pull_p2p_sec": round(t_pull_p2p_sec, 2),
        "pinned_disk_gib": round(pinned_disk_gib, 1),
        "pinned_disk_pct": round(pinned_disk_pct, 2),
    }


def drill_3_k8s_fleet_upgrade() -> dict:
    """Drill 3: 240-cluster K8s fleet upgrade waves, node drain vs Blue-Green, detection & EOL budget."""
    n_clusters = 240
    nodes_per_cluster = 125
    total_nodes = n_clusters * nodes_per_cluster  # 30,000
    eol_workdays = 40

    # Naive batch of 40 parallel clusters
    naive_batch = 40
    p_latent_fail = 0.06
    exp_broken_naive = naive_batch * p_latent_fail  # 2.4
    p_any_fail_naive = 1.0 - (1.0 - p_latent_fail) ** naive_batch  # 91.58%
    # Systemic profile bug hitting 30% of clusters
    profile_share = 0.30
    naive_systemic_broken = int(naive_batch * profile_share)  # 12 clusters
    naive_systemic_nodes = naive_systemic_broken * nodes_per_cluster  # 1,500 nodes
    naive_fleet_pct = (naive_systemic_broken / n_clusters) * 100.0  # 5.0%

    # Single-cluster in-place rolling drain vs 25% surge Blue-Green node pool
    max_unavail_nodes = 6  # ~5% of 125 nodes
    drain_batches = math.ceil(nodes_per_cluster / max_unavail_nodes)  # 21
    min_per_drain_batch = 12.0  # cordon + drain + reprovision + warmup
    cp_upgrade_min = 30.0
    t_inplace_nodes_min = drain_batches * min_per_drain_batch  # 252.0 min
    t_inplace_total_h = (cp_upgrade_min + t_inplace_nodes_min) / 60.0  # 4.70 h

    surge_nodes = 32  # 25.6% surge per wave
    bg_waves = math.ceil(nodes_per_cluster / surge_nodes)  # 4
    min_per_bg_wave = 10.0
    t_bg_nodes_min = bg_waves * min_per_bg_wave  # 40.0 min
    t_bg_total_h = (cp_upgrade_min + t_bg_nodes_min) / 60.0  # 1.17 h
    node_time_saving_pct = (1.0 - t_bg_nodes_min / t_inplace_nodes_min) * 100.0  # 84.13%

    # Ringed wave schedule (Ring 0..4 summing to 240 clusters)
    # (ring_name, clusters, workdays_incl_bake)
    rings = [
        ("Ring 0", 2, 2),
        ("Ring 1", 6, 3),
        ("Ring 2", 24, 4),
        ("Ring 3", 64, 5),
        ("Ring 4", 144, 9),
    ]
    assert sum(c for _, c, _ in rings) == n_clusters
    total_wave_days = sum(d for _, _, d in rings)  # 23 workdays
    buffer_days = eol_workdays - total_wave_days  # 17 workdays
    buffer_pct = (buffer_days / eol_workdays) * 100.0  # 42.5%

    # Detection probability for systemic profile bug (q = 15% prevalence across fleet)
    q_bug = 0.15
    n_r01 = 2 + 6  # 8 clusters
    n_r012 = 2 + 6 + 24  # 32 clusters
    p_detect_r01 = (1.0 - (1.0 - q_bug) ** n_r01) * 100.0  # 72.75%
    p_detect_r012 = (1.0 - (1.0 - q_bug) ** n_r012) * 100.0  # 99.45%

    # Blast radius capped at Ring 1 halt (4 clusters max impacted out of 240 = 1.67%)
    ring1_halt_clusters = 4
    ring1_halt_pct = (ring1_halt_clusters / n_clusters) * 100.0
    blast_reduction_vs_naive_pct = (1.0 - ring1_halt_clusters / naive_batch) * 100.0

    # Peak regional surge node quota needed during Ring 4 (8 exec days + 1 tail soak day = 9 workdays; 144/8 = 18 clusters/exec-day = 6 clusters/region/day, 3 concurrent)
    concurrent_per_region = 3
    peak_surge_nodes_region = concurrent_per_region * surge_nodes  # 96 nodes

    return {
        "n_clusters": n_clusters,
        "nodes_per_cluster": nodes_per_cluster,
        "total_nodes": total_nodes,
        "naive_batch": naive_batch,
        "exp_broken_naive": round(exp_broken_naive, 2),
        "p_any_fail_naive_pct": round(p_any_fail_naive * 100.0, 2),
        "naive_systemic_broken": naive_systemic_broken,
        "naive_systemic_nodes": naive_systemic_nodes,
        "naive_fleet_pct": round(naive_fleet_pct, 2),
        "drain_batches": drain_batches,
        "t_inplace_nodes_min": round(t_inplace_nodes_min, 1),
        "t_inplace_total_h": round(t_inplace_total_h, 2),
        "bg_waves": bg_waves,
        "t_bg_nodes_min": round(t_bg_nodes_min, 1),
        "t_bg_total_h": round(t_bg_total_h, 2),
        "node_time_saving_pct": round(node_time_saving_pct, 2),
        "total_wave_days": total_wave_days,
        "buffer_days": buffer_days,
        "buffer_pct": round(buffer_pct, 2),
        "p_detect_r01_pct": round(p_detect_r01, 2),
        "p_detect_r012_pct": round(p_detect_r012, 2),
        "ring1_halt_pct": round(ring1_halt_pct, 2),
        "blast_reduction_vs_naive_pct": round(blast_reduction_vs_naive_pct, 2),
        "peak_surge_nodes_region": peak_surge_nodes_region,
    }


def drill_4_spot_reclamation_quota() -> dict:
    """Drill 4: Peak festival Spot mass reclamation, vCPU quota exhaustion & multi-pool ODCR floor."""
    n_total = 2_000  # 32-vCPU nodes
    vcpu_per_node = 32
    total_vcpu_active = n_total * vcpu_per_node  # 64,000 vCPU
    u_target = 0.70  # baseline peak target utilization

    # Pricing ($/h per 32-vCPU node)
    price_od = 1.36
    price_sp = 0.92  # 1-year Savings Plan / RI
    price_spot_single = 0.41
    price_spot_multi = 0.45  # diversified across 6 pools

    cost_100od_h = n_total * price_od  # $2,720/h

    # Fragile setup: 20% OD (400) + 80% single-family Spot (1,600)
    n_od_fragile = 400
    n_spot_fragile = 1_600
    cost_fragile_h = n_od_fragile * price_od + n_spot_fragile * price_spot_single  # $1,200/h
    saving_fragile_pct = (1.0 - cost_fragile_h / cost_100od_h) * 100.0  # 55.88%

    # 65% reclamation shock on single Spot family
    reclaim_rate_hot = 0.65
    lost_fragile = int(n_spot_fragile * reclaim_rate_hot)  # 1,040 nodes
    lost_fragile_pct = (lost_fragile / n_total) * 100.0  # 52.0%
    surviving_fragile = n_total - lost_fragile  # 960 nodes
    max_equiv_nodes_fragile = surviving_fragile / u_target  # 1,371.43 nodes at 100% ceiling
    deficit_nodes_fragile = n_total - max_equiv_nodes_fragile  # 628.57 nodes
    forced_drop_pct = (deficit_nodes_fragile / n_total) * 100.0  # 31.43%

    # Regional vCPU quota trap during 2-minute drain overlap
    quota_vcpu_old = 70_000
    free_vcpu_old = quota_vcpu_old - total_vcpu_active  # 6,000 vCPU
    max_concurrent_replace_old = free_vcpu_old // vcpu_per_node  # 187 nodes
    replace_waves_old = math.ceil(lost_fragile / max_concurrent_replace_old)  # 6 waves
    min_per_wave = 4.0  # launch + container pull + register
    t_replace_quota_min = replace_waves_old * min_per_wave  # 24.0 min

    # Resilient architecture: 50% ODCR/SP baseline (1,000 nodes) + 50% Spot across 6 pools (1,000 nodes)
    n_base_res = 1_000
    n_spot_res = 1_000
    m_pools = 6
    hot_pool_nodes = 167  # ~1000 / 6
    other_pools_nodes = n_spot_res - hot_pool_nodes  # 833
    bg_churn_rate = 0.10
    lost_res = round(hot_pool_nodes * reclaim_rate_hot + other_pools_nodes * bg_churn_rate)  # 192 nodes
    lost_res_pct = (lost_res / n_total) * 100.0  # 9.6%
    surviving_res = n_total - lost_res  # 1,808 nodes
    u_surviving_res = u_target * (n_total / surviving_res)  # 77.43% < 80% safe ceiling

    # Cost comparison
    cost_res_odcr_h = n_base_res * price_od + n_spot_res * price_spot_multi  # $1,810/h
    saving_res_odcr_pct = (1.0 - cost_res_odcr_h / cost_100od_h) * 100.0  # 33.46%
    delta_odcr_4h_usd = (cost_res_odcr_h - cost_fragile_h) * 4.0  # $2,440 for 4h peak

    cost_res_sp_h = n_base_res * price_sp + n_spot_res * price_spot_multi  # $1,370/h
    saving_res_sp_pct = (1.0 - cost_res_sp_h / cost_100od_h) * 100.0  # 49.63%
    delta_sp_vs_fragile_pct = (cost_res_sp_h / cost_fragile_h - 1.0) * 100.0  # +14.17%

    # Required vCPU quota with 35% surge headroom
    surge_factor = 0.35
    quota_vcpu_req = int(total_vcpu_active * (1.0 + surge_factor))  # 86,400 vCPU
    quota_headroom_vcpu = quota_vcpu_req - total_vcpu_active  # 22,400 vCPU (700 nodes)

    return {
        "total_vcpu_active": total_vcpu_active,
        "cost_100od_h": round(cost_100od_h, 2),
        "cost_fragile_h": round(cost_fragile_h, 2),
        "saving_fragile_pct": round(saving_fragile_pct, 2),
        "lost_fragile": lost_fragile,
        "lost_fragile_pct": round(lost_fragile_pct, 2),
        "surviving_fragile": surviving_fragile,
        "max_equiv_nodes_fragile": round(max_equiv_nodes_fragile, 2),
        "deficit_nodes_fragile": round(deficit_nodes_fragile, 2),
        "forced_drop_pct": round(forced_drop_pct, 2),
        "free_vcpu_old": free_vcpu_old,
        "max_concurrent_replace_old": max_concurrent_replace_old,
        "replace_waves_old": replace_waves_old,
        "t_replace_quota_min": round(t_replace_quota_min, 1),
        "m_pools": m_pools,
        "lost_res": lost_res,
        "lost_res_pct": round(lost_res_pct, 2),
        "surviving_res": surviving_res,
        "u_surviving_res_pct": round(u_surviving_res * 100.0, 2),
        "cost_res_odcr_h": round(cost_res_odcr_h, 2),
        "saving_res_odcr_pct": round(saving_res_odcr_pct, 2),
        "delta_odcr_4h_usd": round(delta_odcr_4h_usd, 2),
        "cost_res_sp_h": round(cost_res_sp_h, 2),
        "saving_res_sp_pct": round(saving_res_sp_pct, 2),
        "delta_sp_vs_fragile_pct": round(delta_sp_vs_fragile_pct, 2),
        "quota_vcpu_req": quota_vcpu_req,
        "quota_headroom_vcpu": quota_headroom_vcpu,
    }


def drill_5_zero_dep_cold_start() -> dict:
    """Drill 5: Regional wipeout zero-dep DAG bootstrap, DB parallel restore & API LIST storm."""
    rto_target_min = 90.0

    # Tier 0 (Zero-dep static metal/VM foundation, pre-baked images)
    t0_net_dns_min = 3.0  # static IP + /etc/hosts + local seed CoreDNS
    t0_hsm_vault_min = 6.0  # HSM/Shamir unseal + offline root CA + seed Vault
    t0_etcd_restore_min = 8.0  # 3-node bare-metal etcd quorum restore from immutable backup
    t0_total_min = t0_net_dns_min + t0_hsm_vault_min + t0_etcd_restore_min  # 17.0 min

    # Tier 1 (Core orchestration & identity control plane)
    t1_k8s_cp_min = 6.0  # API Server + Controller Manager + Scheduler static pods + APF
    t1_cni_dns_min = 5.0  # CNI + CoreDNS DaemonSet on 5% seed nodes
    t1_pki_iam_min = 7.0  # Production Vault HA + IAM/OIDC read-only cache
    t1_total_min = t1_k8s_cp_min + t1_cni_dns_min + t1_pki_iam_min  # 18.0 min

    # Tier 2 (Data plane: 8 TiB core DB restore + WAL replay vs parallel 16-shard restore)
    db_total_tib = 8.0
    restore_rate_mib_s = 400.0
    wal_replay_min = 5.0

    t2_serial_copy_min = ((db_total_tib * 1024.0 * 1024.0) / restore_rate_mib_s) / 60.0  # 349.53 min
    t2_serial_total_min = t2_serial_copy_min + wal_replay_min  # 354.53 min

    n_shards = 16
    shard_gib = (db_total_tib * 1024.0) / n_shards  # 512.0 GiB/shard
    t2_parallel_copy_min = ((shard_gib * 1024.0) / restore_rate_mib_s) / 60.0  # 21.85 min
    t2_parallel_total_min = t2_parallel_copy_min + wal_replay_min  # 26.85 min
    t2_mq_cache_min = 12.0  # runs in parallel with DB, off critical path

    # Tier 3 (2,400 compute nodes cold boot: unpaced LIST & registry storm vs wave-paced + P2P)
    n_nodes = 2_400
    informers_per_node = 15
    unpaced_list_reqs = n_nodes * informers_per_node  # 36,000 concurrent LIST calls
    apiserver_inflight_limit = 400
    list_overload_ratio = unpaced_list_reqs / apiserver_inflight_limit  # 90.0x

    bundle_mib = 500.0  # compressed app bundle per node
    bundle_gbit = (bundle_mib * 1024.0 * 1024.0 * 8.0) / 1e9  # 4.194304 Gbit
    total_bundle_gbit = n_nodes * bundle_gbit  # 10,066.33 Gbit
    reg_bw_gbps = 20.0
    t_unpaced_pull_min = (total_bundle_gbit / reg_bw_gbps) / 60.0  # 8.39 min ideal (ignores retries)

    # Wave-paced join (6 waves x 400 nodes) + P2P (first wave 20 Gbps, waves 2-6 @ 100 Gbps swarm)
    n_waves = 6
    nodes_per_wave = n_nodes // n_waves  # 400
    wave_gbit = nodes_per_wave * bundle_gbit  # 1,677.72 Gbit
    t_wave1_sec = wave_gbit / reg_bw_gbps  # 83.89 s
    p2p_swarm_gbps = 100.0
    t_wave_rest_sec = (wave_gbit / p2p_swarm_gbps) * (n_waves - 1)  # 16.78 * 5 = 83.89 s
    t_wave_overhead_sec = 45.0 * n_waves  # 45 s readiness/scheduling buffer per wave = 270 s
    t3_nodes_join_min = (t_wave1_sec + t_wave_rest_sec + t_wave_overhead_sec) / 60.0  # 7.30 min
    t3_traffic_ramp_min = 10.0  # 10% -> 30% -> 60% -> 100% cache warmup ramp
    t3_total_min = t3_nodes_join_min + t3_traffic_ramp_min  # 17.30 min

    # End-to-end DAG critical path totals
    rto_parallel_min = t0_total_min + t1_total_min + t2_parallel_total_min + t3_total_min  # 79.14 min
    rto_slack_min = rto_target_min - rto_parallel_min  # 10.86 min
    rto_slack_pct = (rto_slack_min / rto_target_min) * 100.0  # 12.06%
    rto_serial_db_min = t0_total_min + t1_total_min + t2_serial_total_min + t3_total_min  # 406.82 min
    rto_serial_overrun = rto_serial_db_min / rto_target_min  # 4.52x

    return {
        "rto_target_min": round(rto_target_min, 1),
        "t0_total_min": round(t0_total_min, 1),
        "t1_total_min": round(t1_total_min, 1),
        "t2_serial_copy_min": round(t2_serial_copy_min, 2),
        "t2_serial_total_min": round(t2_serial_total_min, 2),
        "n_shards": n_shards,
        "shard_gib": round(shard_gib, 1),
        "t2_parallel_copy_min": round(t2_parallel_copy_min, 2),
        "t2_parallel_total_min": round(t2_parallel_total_min, 2),
        "t2_mq_cache_min": round(t2_mq_cache_min, 1),
        "unpaced_list_reqs": unpaced_list_reqs,
        "list_overload_ratio": round(list_overload_ratio, 1),
        "total_bundle_gbit": round(total_bundle_gbit, 2),
        "t_unpaced_pull_min": round(t_unpaced_pull_min, 2),
        "t_wave1_sec": round(t_wave1_sec, 2),
        "t3_nodes_join_min": round(t3_nodes_join_min, 2),
        "t3_traffic_ramp_min": round(t3_traffic_ramp_min, 1),
        "t3_total_min": round(t3_total_min, 2),
        "rto_parallel_min": round(rto_parallel_min, 2),
        "rto_slack_min": round(rto_slack_min, 2),
        "rto_slack_pct": round(rto_slack_pct, 2),
        "rto_serial_db_min": round(rto_serial_db_min, 2),
        "rto_serial_overrun": round(rto_serial_overrun, 2),
    }


def compute_all() -> dict:
    return {
        "drill_1": drill_1_iac_state_blast_radius(),
        "drill_2": drill_2_break_glass_rollback(),
        "drill_3": drill_3_k8s_fleet_upgrade(),
        "drill_4": drill_4_spot_reclamation_quota(),
        "drill_5": drill_5_zero_dep_cold_start(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="DRILL-07 back-of-the-envelope arithmetic")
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
