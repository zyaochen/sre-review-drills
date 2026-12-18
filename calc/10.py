#!/usr/bin/env python3
"""Back-of-the-envelope arithmetic for DRILL-10 (AI Training ETTR, RoCEv2, Inference KV & Ops Agent).

Pure Python 3 stdlib. Run directly for human-readable summary or with --json for machine output.
"""

from __future__ import annotations

import argparse
import json
import math


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def drill_1_training_ettr_straggler() -> dict:
    """Drill 1: 16,384-GPU training ETTR, Young-Daly optimal checkpointing, async + hot-spare & straggler tax."""
    n_gpus = 16_384
    gpus_per_node = 8
    n_nodes = n_gpus // gpus_per_node  # 2,048
    mtbf_min = 180.0  # 3.0 h job-level mean time between interrupts
    ckpt_gib = 6_480.0  # ~405B params * 16 B/param sharded state
    pfs_bw_gib_s = 36.0  # sustained shared PFS write bandwidth under 2,048-node contention
    delta_sync_min = (ckpt_gib / pfs_bw_gib_s) / 60.0  # 3.0 min
    r_cold_min = 15.0  # cold restart + node replacement + NCCL rebuild + reload

    def ettr(tau: float, delta: float, restart: float, mtbf: float) -> float:
        useful = (tau / (tau + delta)) * mtbf - (tau / 2.0)
        return useful / (mtbf + restart)

    # Naive 60-min sync checkpointing
    tau_naive = 60.0
    ettr_naive = ettr(tau_naive, delta_sync_min, r_cold_min, mtbf_min)

    # Too-frequent 5-min sync checkpointing
    tau_freq = 5.0
    ettr_freq = ettr(tau_freq, delta_sync_min, r_cold_min, mtbf_min)

    # Young first-order, exact renewal optimum, and Daly (2006) higher-order optimum
    tau_young = math.sqrt(2.0 * delta_sync_min * mtbf_min)
    tau_exact_sync = tau_young - delta_sync_min
    ratio = delta_sync_min / (2.0 * mtbf_min)
    tau_daly = (
        tau_young * (1.0 + (1.0 / 3.0) * math.sqrt(ratio) + (1.0 / 9.0) * ratio)
        - delta_sync_min
    )
    ettr_sync_opt = ettr(tau_exact_sync, delta_sync_min, r_cold_min, mtbf_min)
    ettr_daly = ettr(tau_daly, delta_sync_min, r_cold_min, mtbf_min)

    # Async host-DRAM staging (blocking pause 6 s = 0.10 min; background flush 3 min) + warm hot-spare (R=5 min)
    delta_async_min = 0.10
    r_warm_min = 5.0
    tau_async_opt = math.sqrt(2.0 * delta_async_min * mtbf_min) - delta_async_min  # 5.90 min
    tau_async_chosen = 6.0  # safely above 3.0 min background flush window
    ettr_async_cold_r = ettr(tau_async_chosen, delta_async_min, r_cold_min, mtbf_min)
    ettr_async_warm_r = ettr(tau_async_chosen, delta_async_min, r_warm_min, mtbf_min)

    # Hot-spare economics: 2% spare pool vs ETTR gain
    spare_pct = 0.02
    spare_nodes = math.ceil(n_nodes * spare_pct)  # 41 nodes
    spare_gpus = spare_nodes * gpus_per_node  # 328 GPUs
    eff_gpus_naive = n_gpus * ettr_naive
    eff_gpus_async_warm = n_gpus * ettr_async_warm_r
    gained_eff_gpus = eff_gpus_async_warm - eff_gpus_naive
    roi_ratio = gained_eff_gpus / spare_gpus

    # Single-GPU straggler barrel-effect tax
    t_step_base = 4.0  # s
    t_step_slow = 5.6  # s (+40% due to throttling / PCIe downgrade)
    slow_throughput_ratio = t_step_base / t_step_slow
    waste_fraction = 1.0 - slow_throughput_ratio
    idle_gpus_equiv = n_gpus * waste_fraction
    # Elastic kick-out break-even time
    swap_cost_min = r_warm_min + (tau_async_chosen / 2.0)  # 5.0 + 3.0 = 8.0 min
    straggler_breakeven_min = swap_cost_min / waste_fraction

    return {
        "n_gpus": n_gpus,
        "n_nodes": n_nodes,
        "mtbf_min": mtbf_min,
        "ckpt_gib": ckpt_gib,
        "delta_sync_min": round(delta_sync_min, 2),
        "r_cold_min": r_cold_min,
        "ettr_naive_60m_pct": round(ettr_naive * 100.0, 2),
        "ettr_freq_5m_pct": round(ettr_freq * 100.0, 2),
        "tau_young_min": round(tau_young, 2),
        "tau_exact_sync_min": round(tau_exact_sync, 2),
        "tau_daly_min": round(tau_daly, 2),
        "ettr_sync_opt_pct": round(ettr_sync_opt * 100.0, 2),
        "ettr_daly_pct": round(ettr_daly * 100.0, 2),
        "delta_async_min": delta_async_min,
        "r_warm_min": r_warm_min,
        "tau_async_opt_min": round(tau_async_opt, 2),
        "tau_async_chosen_min": tau_async_chosen,
        "ettr_async_cold_r_pct": round(ettr_async_cold_r * 100.0, 2),
        "ettr_async_warm_r_pct": round(ettr_async_warm_r * 100.0, 2),
        "spare_nodes": spare_nodes,
        "spare_gpus": spare_gpus,
        "eff_gpus_naive": round(eff_gpus_naive, 1),
        "eff_gpus_async_warm": round(eff_gpus_async_warm, 1),
        "gained_eff_gpus": round(gained_eff_gpus, 1),
        "spare_roi_multiple": round(roi_ratio, 2),
        "straggler_throughput_pct": round(slow_throughput_ratio * 100.0, 2),
        "straggler_waste_pct": round(waste_fraction * 100.0, 2),
        "straggler_idle_gpus": round(idle_gpus_equiv, 1),
        "swap_cost_min": swap_cost_min,
        "straggler_breakeven_min": round(straggler_breakeven_min, 2),
    }


def drill_2_rocev2_pfc_deadlock() -> dict:
    """Drill 2: RoCEv2 400G lossless fabric, ECN/PFC inversion, headroom, incast fill & Go-Back-N degradation."""
    link_gbps = 400.0
    link_gb_s = link_gbps / 8.0  # 50.0 GB/s (SI)
    mtu_bytes = 4_200.0  # 4 KiB RoCE payload + headers

    # PFC headroom for 300 m Spine-Leaf fiber + FEC/pipeline reaction time = 6.0 us
    t_react_us = 6.0
    headroom_min_kb = (link_gb_s * 1e9 * (t_react_us * 1e-6) + mtu_bytes) / 1_000.0  # 304.2 KB
    headroom_safe_kib = 640.0  # >= 2x margin

    # Misconfigured thresholds: T_xoff = 1.5 MiB < K_min = 2.0 MiB
    t_xoff_mib = 1.5
    t_xoff_bytes = t_xoff_mib * 1_024 * 1_024  # 1,572,864 B
    k_min_bad_mib = 2.0

    # 16-to-1 Incast queue fill time to hit XOFF
    incast_senders = 16
    net_fill_gb_s = (incast_senders - 1) * link_gb_s  # 750 GB/s
    t_fill_xoff_us = (t_xoff_bytes / (net_fill_gb_s * 1e9)) * 1e6  # 2.097 us
    dcqcn_rtt_us = 12.0  # typical intra-cluster CNP feedback loop RTT

    # IEEE 802.1Qbb PAUSE quantum at 400 Gbps: 1 quantum = 512 bit times = 1.28 ns
    quantum_ns = 512.0 / link_gbps  # 1.28 ns
    max_pause_quanta = 65_535
    max_pause_us = (max_pause_quanta * quantum_ns) / 1_000.0  # 83.8848 us

    # 3-hop backpressure propagation across Receiver -> Leaf -> Spine -> Peer Leaf (1:1 drain fill)
    hops = 3
    per_hop_fill_us = (t_xoff_bytes / (link_gb_s * 1e9)) * 1e6  # 31.457 us
    backpressure_3hop_us = hops * per_hop_fill_us  # 94.37 us

    # Single degraded link (10^-4 packet loss) on 64-way ECMP with RoCEv2 Go-Back-N RTO = 4.0 ms
    chunk_mib = 16.0
    chunk_bytes = chunk_mib * 1_024 * 1_024
    pkt_payload = 4_096.0
    n_pkts = int(chunk_bytes / pkt_payload)  # 4,096 packets
    pkt_loss_rate = 1e-4
    rto_ms = 4.0
    t_healthy_ms = (chunk_bytes / (link_gb_s * 1e9)) * 1e3  # 0.33554 ms
    p_chunk_loss = 1.0 - (1.0 - pkt_loss_rate) ** n_pkts
    # Expected number of loss events in 4,096 packets (Poisson/Binomial mean = 0.4096)
    expected_rto_events = n_pkts * pkt_loss_rate
    t_degraded_ms = t_healthy_ms + expected_rto_events * rto_ms
    slowdown_factor = t_degraded_ms / t_healthy_ms

    # Recommended lossless hierarchy
    k_min_good_kib = 256.0
    k_max_good_kib = 1_024.0
    t_xon_good_kib = 1_024.0
    t_xoff_good_kib = 2_048.0
    t_fill_kmin_us = ((k_min_good_kib * 1_024) / (net_fill_gb_s * 1e9)) * 1e6

    return {
        "link_gbps": link_gbps,
        "link_gb_s": link_gb_s,
        "t_react_us": t_react_us,
        "headroom_min_kb": round(headroom_min_kb, 2),
        "headroom_safe_kib": headroom_safe_kib,
        "t_xoff_bad_mib": t_xoff_mib,
        "k_min_bad_mib": k_min_bad_mib,
        "incast_senders": incast_senders,
        "net_fill_gb_s": net_fill_gb_s,
        "t_fill_xoff_us": round(t_fill_xoff_us, 2),
        "dcqcn_rtt_us": dcqcn_rtt_us,
        "quantum_ns": round(quantum_ns, 2),
        "max_pause_us": round(max_pause_us, 2),
        "per_hop_fill_us": round(per_hop_fill_us, 2),
        "backpressure_3hop_us": round(backpressure_3hop_us, 2),
        "chunk_pkts": n_pkts,
        "p_chunk_loss_pct": round(p_chunk_loss * 100.0, 2),
        "expected_rto_events": round(expected_rto_events, 4),
        "t_healthy_ms": round(t_healthy_ms, 3),
        "t_degraded_ms": round(t_degraded_ms, 3),
        "degraded_slowdown_x": round(slowdown_factor, 2),
        "k_min_good_kib": k_min_good_kib,
        "k_max_good_kib": k_max_good_kib,
        "t_xon_good_kib": t_xon_good_kib,
        "t_xoff_good_kib": t_xoff_good_kib,
        "t_fill_kmin_us": round(t_fill_kmin_us, 2),
    }


def drill_3_inference_kv_pd() -> dict:
    """Drill 3: 70B LLM KV cache fragmentation, mixed-context TPOT stall & PD disaggregation sizing."""
    # Llama-3-70B-like geometry on TP=4 (4 x 80 GiB H100 = 320 GiB HBM)
    n_layers = 80
    n_kv_heads = 8
    d_head = 128
    dtype_bytes = 2  # BF16
    kv_bytes_per_tok = 2 * n_layers * n_kv_heads * d_head * dtype_bytes  # 327,680 B = 320 KiB
    kv_kib_per_tok = kv_bytes_per_tok / 1_024.0

    total_hbm_gib = 320.0
    weights_overhead_gib = 160.0  # ~130.4 GiB weights + ~29.6 GiB activations/CUDA graphs
    kv_pool_gib = total_hbm_gib - weights_overhead_gib  # 160.0 GiB
    kv_pool_tokens = int((kv_pool_gib * 1_024 * 1_024) / kv_kib_per_tok)  # 524,288 tokens

    # Traffic mix: 90% short (2,048 tok) + 10% long (32,768 tok)
    short_tok = 2_048
    long_tok = 32_768
    p_long_base = 0.10
    avg_tok_base = (1.0 - p_long_base) * short_tok + p_long_base * long_tok  # 5,120 tokens
    kv_max_req_gib = (long_tok * kv_kib_per_tok) / (1_024 * 1_024)  # 10.0 GiB
    kv_avg_req_gib = (avg_tok_base * kv_kib_per_tok) / (1_024 * 1_024)  # 1.5625 GiB

    # Contiguous pre-allocation vs PagedAttention (block=16 tokens)
    conc_contig = int(kv_pool_gib // kv_max_req_gib)  # 16
    util_contig_pct = (avg_tok_base / long_tok) * 100.0  # 15.625%
    waste_contig_pct = 100.0 - util_contig_pct  # 84.375%

    block_tokens = 16
    avg_tail_waste = block_tokens / 2.0  # 8 tokens
    eff_tok_paged = avg_tok_base + avg_tail_waste  # 5,128 tokens
    conc_paged = int(kv_pool_tokens // eff_tok_paged)  # 102
    paged_gain_x = conc_paged / conc_contig
    waste_paged_pct = (avg_tail_waste / eff_tok_paged) * 100.0

    # Mixed long/short interference on TP=4 (2,000 TFLOPS effective BF16, 10 TB/s effective HBM BW)
    eff_tflops = 2_000.0
    params_b = 70.0
    prefill_32k_flops_t = 2.0 * params_b * long_tok / 1_000.0  # 4,587.52 TFLOPs
    t_prefill_32k_ms = (prefill_32k_flops_t / eff_tflops) * 1_000.0  # 2,293.76 ms
    tpot_slo_ms = 50.0
    tpot_stall_x = t_prefill_32k_ms / tpot_slo_ms

    # Burst to 25% long requests at batch=64 -> KV overflow / preemption thrash
    batch_active = 64
    p_long_burst = 0.25
    avg_tok_burst = (1.0 - p_long_burst) * short_tok + p_long_burst * long_tok  # 9,728 tokens
    kv_burst_tokens = int(batch_active * avg_tok_burst)  # 622,592 tokens
    kv_burst_ratio_pct = (kv_burst_tokens / kv_pool_tokens) * 100.0

    # PD Disaggregation sizing for 32 TP=4 instances (128 GPUs), lambda=40 req/s, L_in=4096, L_out=512
    total_instances = 32
    arrival_rps = 40.0
    l_in = 4_096
    l_out = 512
    safe_util = 0.75

    prefill_tok_s_total = arrival_rps * l_in  # 163,840 tok/s
    prefill_raw_tok_s = (eff_tflops * 1e12) / (2.0 * params_b * 1e9)  # 14,285.71 tok/s
    prefill_safe_tok_s = prefill_raw_tok_s * safe_util  # 10,714.29 tok/s
    n_prefill_req = math.ceil(prefill_tok_s_total / prefill_safe_tok_s)  # 16

    decode_tok_s_total = arrival_rps * l_out  # 20,480 tok/s
    decode_raw_tok_s = 64.0 / 0.030  # 2,133.33 tok/s (batch=64, 30ms/step)
    decode_safe_tok_s = decode_raw_tok_s * safe_util  # 1,600.0 tok/s
    n_decode_req = math.ceil(decode_tok_s_total / decode_safe_tok_s)  # 13

    # KV transfer bandwidth between P-pool and D-pool
    kv_xfer_gib_s = (prefill_tok_s_total * kv_kib_per_tok) / (1_024 * 1_024)  # 50.0 GiB/s
    kv_xfer_gbps = kv_xfer_gib_s * 8.589934592  # 429.50 Gbps
    per_p_egress_gbps = kv_xfer_gbps / n_prefill_req

    # Single 32K request KV transfer (10 GiB = 85.90 Gb) over 25G VPC vs 400G RDMA
    kv_32k_gbits = kv_max_req_gib * 8.589934592  # 85.899 Gb
    xfer_32k_25g_ms = (kv_32k_gbits / 25.0) * 1_000.0  # 3,435.97 ms
    xfer_32k_400g_ms = (kv_32k_gbits / 400.0) * 1_000.0  # 214.75 ms

    # Workload shift: L_in doubles to 8,192, L_out halves to 256 on static 16P:16D split
    p_shift_req = math.ceil((arrival_rps * (l_in * 2)) / prefill_safe_tok_s)  # 31
    d_shift_req = math.ceil((arrival_rps * (l_out // 2)) / decode_safe_tok_s)  # 7
    p_static_load_pct = ((arrival_rps * (l_in * 2)) / (16 * prefill_safe_tok_s)) * 100.0

    return {
        "kv_kib_per_tok": kv_kib_per_tok,
        "kv_pool_gib": kv_pool_gib,
        "kv_pool_tokens": kv_pool_tokens,
        "avg_tok_base": avg_tok_base,
        "kv_max_req_gib": kv_max_req_gib,
        "kv_avg_req_gib": round(kv_avg_req_gib, 4),
        "conc_contig": conc_contig,
        "util_contig_pct": round(util_contig_pct, 2),
        "waste_contig_pct": round(waste_contig_pct, 2),
        "conc_paged": conc_paged,
        "paged_gain_x": round(paged_gain_x, 2),
        "waste_paged_pct": round(waste_paged_pct, 2),
        "t_prefill_32k_ms": round(t_prefill_32k_ms, 1),
        "tpot_stall_x": round(tpot_stall_x, 2),
        "kv_burst_tokens": kv_burst_tokens,
        "kv_burst_ratio_pct": round(kv_burst_ratio_pct, 2),
        "prefill_tok_s_total": int(prefill_tok_s_total),
        "prefill_safe_tok_s": round(prefill_safe_tok_s, 1),
        "n_prefill_req": n_prefill_req,
        "decode_tok_s_total": int(decode_tok_s_total),
        "decode_safe_tok_s": round(decode_safe_tok_s, 1),
        "n_decode_req": n_decode_req,
        "total_instances": total_instances,
        "kv_xfer_gib_s": round(kv_xfer_gib_s, 2),
        "kv_xfer_gbps": round(kv_xfer_gbps, 2),
        "per_p_egress_gbps": round(per_p_egress_gbps, 2),
        "xfer_32k_25g_ms": round(xfer_32k_25g_ms, 1),
        "xfer_32k_400g_ms": round(xfer_32k_400g_ms, 1),
        "p_shift_req": p_shift_req,
        "d_shift_req": d_shift_req,
        "p_static_load_pct": round(p_static_load_pct, 1),
    }


def drill_4_coldstart_silent_eval() -> dict:
    """Drill 4: 140 GiB weight cold-start scaling wall & online eval statistical power for silent drift."""
    weight_gib = 140.0
    n_existing = 20
    n_scale_out = 40
    total_pull_gib = n_scale_out * weight_gib  # 5,600 GiB
    gib_to_gbits = 8.589934592  # 1 GiB = 1.073741824 GB * 8

    # Central object storage / registry egress bottleneck: 40 Gbps shared
    reg_egress_gbps = 40.0
    t_pull_central_s = (total_pull_gib * gib_to_gbits) / reg_egress_gbps  # 1,202.59 s
    t_init_s = 45.0  # container + CUDA graph init
    t_cold_central_s = t_pull_central_s + t_init_s
    t_cold_central_min = t_cold_central_s / 60.0

    # P2P distribution (Dragonfly / peer-to-peer chunked over 100 Gbps NICs, effective 8.0 GiB/s per receiver)
    # + pipelined host-DRAM to GPU HBM loading (ServerlessLLM-style, 15 s engine ready)
    p2p_eff_gib_s = 8.0
    t_pull_p2p_s = weight_gib / p2p_eff_gib_s  # 17.5 s
    t_init_pipelined_s = 15.0
    t_cold_p2p_s = t_pull_p2p_s + t_init_pipelined_s  # 32.5 s
    speedup_p2p_x = t_cold_central_s / t_cold_p2p_s

    # FP8 quantized weight (70 GiB) over P2P
    fp8_weight_gib = 70.0
    t_cold_fp8_p2p_s = (fp8_weight_gib / p2p_eff_gib_s) + t_init_pipelined_s  # 23.75 s

    # Silent precision degradation gate: two-proportion z-test (alpha=0.05 two-sided, power=0.80)
    p0 = 0.90  # baseline JSON/code pass rate
    p1 = 0.88  # degraded pass rate (-2.0 percentage points)
    delta = p0 - p1
    z_alpha = 1.959964
    z_beta = 0.841621
    var_sum = p0 * (1.0 - p0) + p1 * (1.0 - p1)  # 0.1956
    n_per_arm = math.ceil(((z_alpha + z_beta) ** 2) * var_sum / (delta ** 2))  # 3,839
    n_total = n_per_arm * 2

    # Actual power of a naive 100-prompt smoke test (n=100 per arm)
    n_smoke = 100
    se_smoke = math.sqrt(var_sum / n_smoke)
    power_smoke = _norm_cdf((delta / se_smoke) - z_alpha)
    miss_rate_smoke = 1.0 - power_smoke

    # Canary time needed at 5% traffic share of 80 RPS = 4 RPS (= 240 req/min)
    canary_rps = 4.0
    eval_sample_rate = 0.25  # 25% of canary requests run automated judge/unit test = 1 eval/s
    eval_rate_s = canary_rps * eval_sample_rate
    t_canary_min = (n_per_arm / eval_rate_s) / 60.0  # 63.98 min

    # Naive peeking inflation (k=12 independent looks at alpha=0.05 upper-bound union/Sidak approx)
    k_looks = 12
    # Sidak independent-look false positive rate (correlated looks are lower, ~20-25% in simulation)
    fpr_sidak_pct = (1.0 - (1.0 - 0.05) ** k_looks) * 100.0

    return {
        "weight_gib": weight_gib,
        "n_scale_out": n_scale_out,
        "total_pull_gib": total_pull_gib,
        "reg_egress_gbps": reg_egress_gbps,
        "t_pull_central_s": round(t_pull_central_s, 1),
        "t_cold_central_s": round(t_cold_central_s, 1),
        "t_cold_central_min": round(t_cold_central_min, 2),
        "t_pull_p2p_s": round(t_pull_p2p_s, 1),
        "t_cold_p2p_s": round(t_cold_p2p_s, 1),
        "speedup_p2p_x": round(speedup_p2p_x, 2),
        "t_cold_fp8_p2p_s": round(t_cold_fp8_p2p_s, 2),
        "p0": p0,
        "p1": p1,
        "delta_pp": round(delta * 100.0, 1),
        "n_per_arm": n_per_arm,
        "n_total": n_total,
        "n_smoke": n_smoke,
        "se_smoke": round(se_smoke, 4),
        "power_smoke_pct": round(power_smoke * 100.0, 2),
        "miss_rate_smoke_pct": round(miss_rate_smoke * 100.0, 2),
        "t_canary_min": round(t_canary_min, 2),
        "k_looks": k_looks,
        "fpr_sidak_pct": round(fpr_sidak_pct, 2),
    }


def drill_5_ops_agent_breaker() -> dict:
    """Drill 5: Ops Agent + HPA resonance, in-flight disruption Little's Law & mutation circuit breaker."""
    n_pods = 200
    rho_base = 0.65
    rho_safe = 0.80

    # Unchecked Agent: restarts 30 pods (15%) every 30 s, pod recovery/warmup takes 90 s
    agent_batch = 30
    poll_s = 30.0
    recovery_s = 90.0
    inflight_cycles = recovery_s / poll_s  # 3.0
    inflight_down_unchecked = int(agent_batch * inflight_cycles)  # 90 pods
    down_pct_unchecked = (inflight_down_unchecked / n_pods) * 100.0  # 45.0%
    surviving_unchecked = n_pods - inflight_down_unchecked  # 110
    load_amp_unchecked = n_pods / surviving_unchecked  # 1.8182x
    rho_surviving_unchecked = rho_base * load_amp_unchecked  # 118.18%

    # Cumulative error probability of autonomous write actions
    actions_per_day = 20
    days = 30
    actions_month = actions_per_day * days  # 600
    p_err_5pct_day = 1.0 - (0.95 ** actions_per_day)
    p_err_5pct_month = 1.0 - (0.95 ** actions_month)
    exp_bad_5pct_month = actions_month * 0.05
    p_err_05pct_month = 1.0 - (0.995 ** actions_month)
    exp_bad_05pct_month = actions_month * 0.005

    # Hard disruption ceiling to keep surviving utilization <= rho_safe (80%)
    max_disrupt_frac = 1.0 - (rho_base / rho_safe)  # 0.1875 (18.75%)
    max_disrupt_pods = int(math.floor(n_pods * max_disrupt_frac))  # 37 pods

    # Budget allocation: reserve 10% (20 pods) for hardware failure + planned rollout,
    # 3.75% (7 pods) safety buffer, leaving Agent hard ceiling = 5.0% (10 pods in-flight max)
    agent_max_inflight = 10
    agent_max_rate_per_min = (agent_max_inflight / recovery_s) * 60.0  # 6.67 pods/min
    agent_enforced_rate_per_min = 5  # conservative token bucket
    # Surviving util when hardware loses 10% (20 pods) AND Agent hits full 5% (10 pods) = 30 down
    total_down_guarded = 20 + agent_max_inflight  # 30 pods (15%)
    rho_surviving_guarded = rho_base * (n_pods / (n_pods - total_down_guarded))  # 76.47% <= 80%

    return {
        "n_pods": n_pods,
        "rho_base_pct": round(rho_base * 100.0, 2),
        "rho_safe_pct": round(rho_safe * 100.0, 2),
        "inflight_down_unchecked": inflight_down_unchecked,
        "down_pct_unchecked": round(down_pct_unchecked, 2),
        "surviving_unchecked": surviving_unchecked,
        "load_amp_unchecked_x": round(load_amp_unchecked, 2),
        "rho_surviving_unchecked_pct": round(rho_surviving_unchecked * 100.0, 2),
        "actions_per_day": actions_per_day,
        "actions_month": actions_month,
        "p_err_5pct_day_pct": round(p_err_5pct_day * 100.0, 2),
        "p_err_5pct_month_pct": round(p_err_5pct_month * 100.0, 2),
        "exp_bad_5pct_month": round(exp_bad_5pct_month, 1),
        "p_err_05pct_month_pct": round(p_err_05pct_month * 100.0, 2),
        "exp_bad_05pct_month": round(exp_bad_05pct_month, 1),
        "max_disrupt_pct": round(max_disrupt_frac * 100.0, 2),
        "max_disrupt_pods": max_disrupt_pods,
        "agent_max_inflight_pods": agent_max_inflight,
        "agent_max_rate_per_min": round(agent_max_rate_per_min, 2),
        "agent_enforced_rate_per_min": agent_enforced_rate_per_min,
        "total_down_guarded": total_down_guarded,
        "rho_surviving_guarded_pct": round(rho_surviving_guarded * 100.0, 2),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="DRILL-10 back-of-the-envelope arithmetic")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args()

    res = {
        "drill_1": drill_1_training_ettr_straggler(),
        "drill_2": drill_2_rocev2_pfc_deadlock(),
        "drill_3": drill_3_inference_kv_pd(),
        "drill_4": drill_4_coldstart_silent_eval(),
        "drill_5": drill_5_ops_agent_breaker(),
    }

    if args.json:
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    d1, d2, d3, d4, d5 = (
        res["drill_1"],
        res["drill_2"],
        res["drill_3"],
        res["drill_4"],
        res["drill_5"],
    )
    print(
        f"[Drill 1] Sync 60m ETTR={d1['ettr_naive_60m_pct']}% | Sync opt ({d1['tau_exact_sync_min']}m, "
        f"Daly {d1['tau_daly_min']}m)={d1['ettr_sync_opt_pct']}% | Async+Warm (6m)={d1['ettr_async_warm_r_pct']}% "
        f"(+{d1['gained_eff_gpus']} eff GPUs vs {d1['spare_gpus']} spares = {d1['spare_roi_multiple']}x) | "
        f"1 slow GPU wastes {d1['straggler_idle_gpus']} GPUs, kick-out break-even={d1['straggler_breakeven_min']}m"
    )
    print(
        f"[Drill 2] Headroom min={d2['headroom_min_kb']} KB (safe {d2['headroom_safe_kib']} KiB) | "
        f"16:1 incast hits 1.5 MiB XOFF in {d2['t_fill_xoff_us']} us (< {d2['dcqcn_rtt_us']} us DCQCN RTT) | "
        f"3-hop backpressure={d2['backpressure_3hop_us']} us | 1e-4 loss chunk slowdown={d2['degraded_slowdown_x']}x "
        f"({d2['t_healthy_ms']} -> {d2['t_degraded_ms']} ms)"
    )
    print(
        f"[Drill 3] KV={d3['kv_kib_per_tok']} KiB/tok, pool={d3['kv_pool_tokens']} tok | "
        f"Contig={d3['conc_contig']} req ({d3['util_contig_pct']}% util) vs Paged={d3['conc_paged']} req "
        f"({d3['paged_gain_x']}x) | 32K Prefill={d3['t_prefill_32k_ms']} ms ({d3['tpot_stall_x']}x TPOT SLO) | "
        f"PD={d3['n_prefill_req']}P:{d3['n_decode_req']}D, KV net={d3['kv_xfer_gbps']} Gbps "
        f"(32K xfer: {d3['xfer_32k_25g_ms']} ms @25G vs {d3['xfer_32k_400g_ms']} ms @400G)"
    )
    print(
        f"[Drill 4] 40x140 GiB pull: Central 40G={d4['t_cold_central_min']} min vs P2P={d4['t_cold_p2p_s']} s "
        f"({d4['speedup_p2p_x']}x) | -2pp eval gate needs n={d4['n_per_arm']}/arm ({d4['n_total']} total, "
        f"{d4['t_canary_min']} min canary) | 100-prompt smoke power={d4['power_smoke_pct']}% "
        f"(miss={d4['miss_rate_smoke_pct']}%)"
    )
    print(
        f"[Drill 5] Unchecked Agent (30/30s, 90s rec) knocks out {d5['inflight_down_unchecked']}/{d5['n_pods']} "
        f"({d5['down_pct_unchecked']}%) -> surviving util={d5['rho_surviving_unchecked_pct']}% | "
        f"Hard ceiling={d5['max_disrupt_pct']}% ({d5['max_disrupt_pods']} pods) -> Agent cap="
        f"{d5['agent_max_inflight_pods']} in-flight ({d5['agent_enforced_rate_per_min']}/min), "
        f"guarded worst-case util={d5['rho_surviving_guarded_pct']}%"
    )


if __name__ == "__main__":
    main()
