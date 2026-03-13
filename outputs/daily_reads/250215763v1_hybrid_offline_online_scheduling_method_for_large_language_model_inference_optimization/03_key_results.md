# 03_key_results

1) Formal MIP formulation of LLM inference scheduling under PD Competition and continuous batching
- What it says: The paper encodes the end-to-end decision problem—assigning requests to clients, staging prefill/decode bins, capacities, and timing—into a single MIP with binary assignment variables, per-bin start times/durations, prefill levels and capacities, and fractional decode allocations across bins.
- Why it matters: It provides a principled, unified abstraction that can be analyzed, decomposed, and bounded—bridging systems heuristics with optimization theory.
- Assumptions/limitations: Prefill levels with known (capacity, time) pairs; linear token-time models; constraints approximate decode duration via per-client lower bounds; assumes alternation of global prefill/decode; originally assumes a request’s prefill and decode occur on the same client (later relaxed in practice).
- Rigor: Precisely stated, but not solved directly due to intractability at realistic scales.

2) Offline Minimizing Makespan Bin Packing for request-to-client assignment
- What it says: When the full set of requests is known (e.g., RLHF data generation), assign requests to clients to minimize the maximum client decode time, using expected decode lengths Ti. This is a classical load-balancing problem and is tractable with MIP/CP or good heuristics; they solve it with SCIP in ~20 minutes for the GSM8K-scale case.
- Why it matters: It removes client-level skew, a primary source of terminal idle time (clients finishing early while others continue).
- Assumptions/limitations: Needs estimates of output lengths; ignores coupling with prefill-decode alternation when solving the assignment; the offline plan may be overridden online.
- Rigor: Standard model; optimal or near-optimal solutions obtained for the reported case.

3) Theoretical lower bound: total time ≥ optimal prefill time + optimal decode time
- What it says: Compute tp* by packing total input tokens into prefill bins at the best operating level (capacity/time) and td* by the optimal makespan from the offline assignment model. The sum T_LB = tp* + td* is a lower bound on any feasible schedule.
- Why it matters: Provides a target to calibrate how far the (hybrid) schedule is from the best possible under their capacity model; supports a “primal-dual gap” narrative.
- Assumptions/limitations: Decouples prefill and decode (no interference); uses the single best prefill level for bounding; relies on expected outputs for td*. The bound is tight only under these simplifications.
- Rigor: Conceptually sound as a relaxation; derivation is straightforward.

4) Online request scheduling: sorting + preemptive work stealing
- What it says: Maintain per-client queues (from offline). On idleness, first consume own backlog; if empty, steal the largest-remaining request from the most-loaded client. This keeps all clients busy and reduces tail idleness.
- Why it matters: Addresses the main online cause of bubbles—clients going idle while others still hold long remaining jobs—without expensive optimization.
- Assumptions/limitations: Assumes negligible migration cost or that “stealing” is viable (which relaxes the model’s same-client constraint). Needs instantaneous estimates of remaining tokens per request.
- Rigor: Heuristic; no competitive ratio is provided. Empirically effective.

5) Online iteration scheduling: Lagrangian-style cost test for prefill-vs-decode
- What it says: At each decision point, estimate two marginal time costs: Cp (to insert a prefill bin now) vs Cd (to continue decoding the currently waiting decode load). If Cp < Cd, prefill; else keep decoding. This is derived by bounding bin makespan contributions using linear token-time models.
- Why it matters: Gives a millisecond-grade decision rule for the critical preemption choice that controls starvation and bubbles across bins.
- Assumptions/limitations: Uses aggregate linear models; ignores nontrivial fixed overheads in the symbolic derivation (though they are measured in calibration); assumes current estimates of waiting prefill/decode loads are available.
- Rigor: Heuristic justified by a relaxed objective; no optimality guarantee.

6) Empirical results on LLaMA-65B + GSM8K and 100-case study
- What it says:
  - Baseline (FCFS, prefill-first): utilization 80.2%, makespan 201.00 s.
  - Offline-only: utilization 85.5%, 197.08 s.
  - Online-only: utilization 86.19%, 193.33 s.
  - Hybrid: utilization 89.06%, 190.58 s; theoretical lower bound ≈ 180 s (tp* ≈ 13 s, td* ≈ 167 s), so the hybrid halves the gap vs baseline.
  - Across 100 randomized cases, average utilization gain ≈ 8% and higher tokens/s throughput.
- Why it matters: Demonstrates that the decomposition improves both utilization and latency in a realistic setting with calibrated token-time models and KV-cache constraints (~200 clients).
- Assumptions/limitations: Results depend on the measured linear timing model and the specific hardware (8 Ascend devices) and workload (GSM8K). Decision-time claims (~5 ms) are asserted, not microbenchmarked in detail.
- Rigor: Empirical; no statistical tests reported, but multiple scenarios (baseline/online/offline/hybrid) and a 100-case sweep support robustness.
