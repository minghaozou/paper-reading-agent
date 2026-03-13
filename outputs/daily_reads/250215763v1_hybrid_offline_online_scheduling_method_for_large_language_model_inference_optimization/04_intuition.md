# 04_intuition

- Mental model: two-stage jobs on a single shared machine that can only run one stage at a time
  - Every request is a two-part job: it needs a prefill stage (long, bandwidth-heavy, context building) and then many small decode slices (one token at a time) that can be interleaved via continuous batching.
  - The shared resource (a GPU node) alternates globally between prefill mode and decode mode; you cannot do both at once (PD Competition).
  - Bubbles happen when you’re in the “wrong” global mode relative to the dominant queued work, or when per-client decode loads are imbalanced (some clients idle early while others keep going).

- Why offline load balancing helps
  - Decode dominates makespan for long responses. If you split expected decode work evenly across clients, then at the end there are fewer clients idle waiting for the stragglers to finish. This is exactly the intuition behind minimizing makespan in parallel machine scheduling: avoid one overburdened machine becoming the bottleneck.

- Why request stealing helps online
  - Even with a good offline split, realizations deviate—some requests finish earlier (short outputs), some later (long outputs). If a client goes idle while others still have large remaining jobs, letting the idle client “steal” a big job reduces the system’s tail and fills bubbles immediately. This is the classic advantage of work stealing in dynamic load balancing.

- Why iteration preemption (prefill vs decode) is a marginal-cost trade-off
  - Continuing to decode now helps drain current backlogs and keeps all decoding clients ticking, but can starve the system of future decoders if no new prefills are admitted (decode utilization collapses later).
  - Inserting a prefill bin costs a fixed chunk of time upfront but seeds many future decode steps, sustaining high utilization in later bins.
  - The heuristic compares these marginal time costs: “Is the next prefill chunk cheaper, time-wise, than the decode chunk I could process now?” If yes, prefill now to avoid future starvation; if not, keep decoding while profitable.
  - This is akin to deciding when to refuel: you lose time to refuel (prefill) but ensure you don’t run dry (no requests to decode later). The right policy balances immediate progress with future headroom.

- Why the lower bound is simply prefill-bound + decode-bound
  - If you pretend prefill and decode never interfere (best case), then the minimum time is at least the time to do all minimum-possible prefills (capacity-limited packing) plus the time to do all decodes with perfect balancing. Any real schedule that alternates and interleaves these will take no less. This gives a target that’s optimistic but informative.

- Why the gains are sizeable
  - Baseline policies (FCFS, prefill-first) aren’t sensitive to the joint state: they may over-insert prefill (wasting opportunities to drain decode backlogs) or fail to preempt decode when future starvation looms, and they don’t balance per-client tails.
  - Combining even simple, principled heuristics (balance expected loads, steal dynamically, switch modes on marginal cost) collapses many bubbles without heavy computation.

- How this relates to familiar ML/optimization ideas
  - Bias-variance trade-off: The offline assignment uses expected lengths (biased but low-variance guidance); the online stealing corrects for realized variance.
  - Gradient-like decision: The iteration preemption compares approximate “gradients” (marginal time costs) of two actions—decode vs prefill—much like taking a step along the cheaper direction.
  - ERM analogy: The offline phase is like fitting to the expected workload; the online heuristics regularize against overfitting by adapting to real-time deviations.

- Caveats to keep in mind
  - Stealing relaxes the modeling constraint that prefill and decode must stay on the same client; in practice, migration costs and KV locality might matter.
  - Linear timing models with fixed overheads are a useful first-order fit; deviations (e.g., contention, memory pressure) could shift the Cp vs Cd balance and should be profiled online.
  - The lower bound is optimistic; closing the remaining gap might require modeling overheads and uncertainty more explicitly (stochastic control or RL with state features like queued prefill mass, active decoders, and recent bin durations).
