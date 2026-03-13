# 02_section_by_section

## I. Introduction
- Role: Frames the practical pain point—LLM serving wastes GPU time due to scheduling gaps—and motivates a principled scheduling formulation with stringent real-time constraints.
- Main argument: Existing systems (vLLM, ORCA) provide strong primitives (paged KV, continuous batching), but their schedulers are rule-based (FCFS, prefill-first) and leave utilization on the table. The authors identify two angles to improve: better request ordering (offline) and better preemption/iteration control (online), under millisecond decision deadlines.
- Intuition: If prefill and decode contend for the same hardware and decisions arrive every ~50 ms, even small policy inefficiencies accumulate into sizable bubbles.
- Connection: Sets up the need for a formal model (Section III) and a hybrid solver (Section IV) that respect real-time constraints.
- Watch for: The specific definition of PD Competition and continuous batching—they determine the feasible action space for the scheduler.

## II. Literature Review
- Role: Positions the work relative to model-level optimizations (quantization, GQA, etc.), serving primitives (paged attention, continuous batching), and newer schedulers (e.g., fairness, disaggregation, live migration).
- Main argument: Prior art optimizes memory/computation kernels or introduces scheduler features but rarely formalizes the scheduling problem as a global optimization model with provable structure or bounds; existing OR scheduling is close in spirit but operates at much slower timescales.
- Intuition: The paper is orthogonal to compression/parallelism; it focuses on decision timing and order given the serving substrate. It aims to bring OR-style modeling and bounds to LLM serving while adapting to sub-10 ms decision cycles.
- Connection: Justifies the MIP formulation and the decomposition in Section IV as new in this domain.
- Watch for: How their scheduler interacts with continuous batching and PD Competition, as these dominate the runtime dynamics.

## III. Problem Formulation
- Role: Provides the central MIP that encodes the full offline-online scheduling problem: assignment of requests to clients, alternation of prefill/decode stages, bin start times and lengths, capacities, and preemption structure.
- Main argument: The model captures:
  1) Time structure: Alternating prefill and decode bins with start times and durations.
  2) Prefill bin "levels": discrete operating modes with different token capacities and times.
  3) Decode sharing across bins: a request’s decode can be split fractionally across multiple decode bins (to model continuous batching and preemption of decode by prefill).
  4) Assignment and coupling: each request is assigned to a client; constraints attempt to enforce sequencing coherence between a request’s prefill and its subsequent decode segments.
- Intuition:
  - Think of a time grid of alternating global stages. Each prefill bin has a capacity (max tokens) and a cost (time). Each decode bin lasts long enough to process the batched per-client tokens it includes; its true duration is governed by the slowest participating client in that bin.
  - The decision includes when to cut a decode bin short (preempt) to insert a prefill bin so that future decode bins have enough active sequences and do not starve.
- Connection: This full model is intractable at the required timescales (shown at the end of this section), motivating the decomposition in Section IV.
- Watch for: The modeling choices that approximate decode duration and sequencing (e.g., per-client constraints on decode load in a bin) and the assumption that a prefill’s client must carry the subsequent decode—later relaxed by the online heuristic to enable work stealing.

## IV. Solution Method
- Role: Turns the intractable monolithic MIP into a practical hybrid method: optional offline load balancing + always-on online scheduling with two components (request dispatch and iteration preemption).

### A. Method overview
- Main argument: Real-time decoding slices are ~50–70 ms; schedulers must respond in ~5–10 ms. Therefore, split the problem:
  - Offline requests scheduling: balance expected decode work across clients (when the full request set is known, e.g., RLHF data generation).
  - Online requests scheduling: decide which request an idle client should run next and allow preemptive stealing to reduce bubbles.
  - Online iteration scheduling: decide when to end the current decode round and insert a prefill round, based on a quick cost test.
- Intuition: Separate slow, global, expectation-driven load balancing from fast, local, state-driven dispatching and switching.
- Connection: Each component maps to a subset of constraints from the full MIP; the remainder is handled heuristically.
- Watch for: What information each component needs and how it’s computed fast enough.

### B. Offline requests scheduling & theoretical lower bound
- Main argument:
  - Offline assignment is posed as Minimizing Makespan Bin Packing: assign requests to clients to balance total expected decode time per client, minimizing the maximum load.
  - Provide a theoretical lower bound: total time ≥ optimal prefill time (capacity-limited packing across prefill bins) + optimal decode time (balanced across clients).
- Intuition:
  - Decode load balancing is classic: evenly partition the sum of expected decode tokens across clients.
  - Prefill lower bound: if a prefill bin at level l can process N_cap_l tokens in T^p_l time, then processing all input tokens requires at least ceil(total_input/N_cap_L) bins at the best level L, totaling ≈ T^p_L × that count.
- Connection: Gives an optional pre-processing step and a baseline for evaluating how close online decisions are to ideal.
- Watch for: Assumptions—known/estimated output lengths; decoupled prefill and decode when computing the bound; the offline plan is advisory and may be overridden online.

### C. Online requests and iteration scheduling
- Main argument:
  - Request dispatch (Algorithm 1): maintain, per client, a list of assigned requests (from offline). When a client becomes idle, (i) if it has its own backlog, pop from it; otherwise (ii) steal the largest remaining job from the most-loaded client. This keeps all clients busy.
  - Iteration scheduling: use a light Lagrangian-style cost test that compares the current marginal time cost of inserting a prefill bin (Cp) versus extending decode now (Cd). If Cp < Cd, prefill now; else keep decoding.
- Intuition:
  - Request dispatch: classic greedy load balancing—push work to idle servers, prefer stealing from the most-loaded to reduce makespan.
  - Iteration preemption: treat the scheduler’s choice as trading off a fixed chunk of prefill time against the incremental decode time you’d spend right now; switch when the prefill’s marginal time is cheaper.
- Connection: Implements the parts of the MIP that determine bin content and boundaries, but with millisecond-grade computations.
- Watch for: The consistency between “same-client for prefill and decode” in modeling and the practical need to allow work stealing for utilization; the heuristic implicitly relaxes that constraint when beneficial.

## V. Numerical Experiment
- Role: Calibrate token-time models, then evaluate baseline vs offline vs online vs hybrid policies on LLaMA-65B + GSM8K, including a 100-case study.
- Main argument:
  - Both prefill and decode times scale linearly with tokens plus a fixed overhead (measured over >400 runs): T_p ≈ 0.13 ms/token + 25 ms; T_d ≈ 0.21 ms/token + 29 ms.
  - Baseline (FCFS, prefill-first) shows many bubbles (utilization 80.2%, makespan 201.00 s).
  - Offline-only assignment improves utilization to 85.5% and reduces makespan to 197.08 s (but takes ~20 minutes to solve; optional).
  - Online-only improves to 86.19% and 193.33 s.
  - Hybrid improves to 89.06% and 190.58 s; theoretical lower bound is ≈180 s, so the hybrid closes over half the gap to the bound compared to baseline.
  - Over 100 random cases, average utilization gain is ~8%, with higher token/s throughput.
- Intuition: Removing client-level imbalance and reducing iteration-level starvation are complementary; together they noticeably shrink bubbles.
- Connection: Validates the decomposition: offline helps when available; online always helps and is needed for real time.
- Watch for: The lower bound uses simplifying assumptions (best prefill level, known outputs). Reported decision latency claims (~5 ms) are stated but not profiled in detail.

## VI. Conclusion and Future Work
- Role: Summarizes contributions and sketches extensions.
- Main argument: A formal scheduling view plus a hybrid solver can yield tangible serving gains. Future work: stochastic modeling for unknown outputs, RL for iteration switching, dynamic client concurrency control.
- Intuition: Once a clean abstraction is in place (bins, capacities, loads), standard OR/ML tools (stochastic programming, RL for two-action policies) become applicable.
- Connection: Points to tightening the model-reality gap (uncertainty, migration costs, profiling) while preserving real-time feasibility.
- Watch for: How to incorporate uncertainty without breaking the 5–10 ms decision budget; how to handle migration costs under work stealing explicitly.
