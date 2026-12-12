# Cost-aware routing procedure

The full routing procedure: how to price a candidate route, what to measure, and when to switch. The tier and effort summary tables stay in SKILL.md.

## Cost-aware routing procedure

Follow this order. Later sections explain vendor-specific mappings but do not override
the procedure.

1. **Fix the contract and objective.** Define the required deliverable, checks,
   semantic review, safety constraints, and approvals. Record any explicit user choice
   to trade higher cost for latency, quality beyond the contract, or mandatory
   topology.
2. **Inspect the surface.** Identify the active model, available tiers and effort
   values, lead-switch or new-task handoff mechanism, worker-model overrides and
   inheritance, orchestration limits, permissions, and accounting unit. If a
   capability is unavailable or unverified, do not promise savings from it.
3. **Choose direct-lane candidates.** Judge ambiguity, coupling, state depth, semantic
   risk, objective checkability, and expected rework. For recurring work, reuse
   validated evidence. Without a baseline, include both the cheapest plausible lane
   and a stronger reasonable baseline; do not treat the premium tier as ground truth.
   Label one-off task-shape judgments as heuristics.
4. **Prefer effort escalation within Opus 5 over tier escalation to Fable 5.** Fable 5
   costs twice as much per token, so an Opus 5 run at `xhigh` or `max` can spend
   roughly twice the tokens of a Fable 5 run at `high` before it costs more. Exhaust
   the effort ladder on Opus 5 before treating Fable 5 as the answer to a quality gap,
   unless the failure is a task-shape mismatch that more effort does not address.
5. **Apply the premium gate.** When the active lead is Fable 5, pause before the first
   task-execution tool call, state-changing write, or substantive multi-step analysis
   and wait for confirmation only when a cheaper lane is likely non-inferior, an
   actionable switch or complete new-task handoff exists, and expected remaining
   savings exceed duplicated prompt, context, restart, and handoff cost. Since Opus 5
   ships near-Fable capability at half the price, treat “a cheaper lane is likely
   non-inferior” as presumptively satisfied for coding, review, research, and
   knowledge work; the burden is on task-specific evidence that Fable 5 is needed.
   Recommend one lane, one task-specific reason, and the supported switch or compact
   handoff. Do not continue while waiting. If the user chooses Fable 5, continue
   without repeating the gate. If any condition fails, continue and give at most one
   future-task reminder.
6. **Compare three routes before delegating for cost.** Prospectively assess the
   current single-agent route, the cheapest likely non-inferior single-agent lane, and
   an appropriate lead with routed workers. Use local history or task-shape evidence;
   do not execute all three merely to route a one-off task. Use the routed design for
   cost when—and only when—it is expected to be the cheapest accepted route and the
   work has independent scopes, compact handoffs, controlled write ownership, and
   affordable verification. Never manufacture workers to justify a premium lead.
7. **Bound the chosen route.** Pin every worker model and effort when supported;
   otherwise do not claim tier-routing savings. Give each worker a goal, owned scope,
   distilled inputs, output contract, verification including residual semantic review,
   and a stop condition. Cap fan-out, depth, attempts, retries, and returned context.
   Higher-cost parallelism requires the explicit higher-cost objective from step 1.
8. **Diagnose before escalating.** Repair missing or conflicting context first. Retry
   the same lane for a transient tool failure. Raise effort one level for insufficient
   checking on a clear task. Raise tier for a reasoning, ambiguity, or state-tracking
   mismatch that effort does not fix. Lower effort for overexploration and lower tier
   for repetitive objective volume. Keep one agent for sequential or shared-state work.
   Change only one of tier, effort, prompt/context, tools, or orchestration at a time;
   escalate only the failing workstream and route back down after the hard decision is
   settled.
9. **Verify and update policy.** Verify against the unchanged contract and account for
   every lead, worker, verifier, retry, and rescue without double counting. A one-off
   heuristic may be used for low-risk, strongly verified work, but it does not become a
   default route. Standardize a cheaper route only after paired representative runs
   meet a predeclared non-inferiority and adoption rule.

Minimal read-only inspection needed to evaluate the premium gate is allowed before the
pause; task execution is not. For a new-task handoff, include the outcome, constraints,
acceptance criteria, and necessary paths or evidence so the user does not have to
reconstruct the task.
