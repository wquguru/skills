# Compact packets for Claude 5 work

Use these shapes only when the field affects execution. Do not repeat rules already
provided by the active system, repository, or skill.

## Navigation

- [Lead task](#lead-task)
- [Worker packet](#worker-packet)
- [Fresh-context verifier](#fresh-context-verifier)
- [Lead-orchestrator loop (field-validated pattern)](#lead-orchestrator-loop-field-validated-pattern)
- [Cost-aware invocation](#cost-aware-invocation)

---

## Lead task

```text
Outcome:
[Concrete deliverable or decision.]

Context and evidence:
[Only the facts, paths, and prior decisions needed.]

Constraints and approvals:
[Scope, prohibited actions, and confirmation boundaries.]

Routing intent:
[Cost-saving delegation is conditional or topology is mandatory; available model or
profile overrides; maximum useful workers.]

Acceptance contract:
- [Observable result]
- [Required verification and residual semantic review]
- [Safety or quality floor]

Budget and stop condition:
[Cost/accounting unit, time, attempts, or external stopping rule.]

Reporting:
[Audience, format, and evidence required for completion claims.]
```

## Worker packet

```text
Goal:
[One result this worker owns.]

Dispatch binding:
[Named profile or runtime override; effective model/tier + effort, how it will be
verified, and whether this route is measured, heuristic, or user-mandated.]

Marginal contribution:
[Independent output this worker adds and which lead work it avoids duplicating.]

Owned scope:
[Files, systems, or questions. Concurrent writers must have disjoint ownership;
read-only or explicitly sequential work may share scope.]

Inputs:
[Distilled evidence and paths; no raw log or repository dump.]

Output contract:
[Required fields, evidence, format, and maximum useful length.]

Verification:
[Objective checks plus residual semantic review they do not cover.]

Stop condition:
[Attempt, time, cost, ambiguity, or failure boundary.]
```

## Fresh-context verifier

```text
Goal:
Independently determine whether the artifact satisfies the acceptance contract.

Inputs:
[Acceptance contract, artifact or diff, and execution evidence. Do not include the
executor's argument for why its work is correct.]

Output:
[Pass/fail by criterion, evidence, residual risk, and required correction.]

Stop condition:
[Evidence gap or scope boundary that prevents a defensible verdict.]
```

Pin the worker model when the harness supports it. Use a fork only when the worker
genuinely needs the parent conversation and current inheritance behavior is verified;
otherwise prefer a compact packet and fresh context.

## Lead-orchestrator loop (field-validated pattern)

One run validated this shape end-to-end (see `evidence-notes.md`, 2026-07-25 entry);
it is a reusable pattern, not a default route. Use it for multi-phase spec-first
projects where the premium lead should carry only judgment:

```text
Per iteration:
1. Distill  — cheap worker (Sonnet) reads the authoritative docs and writes a
   contract FILE to disk (entities, invariants, per-page specs, flagged ambiguities).
2. Rule     — the lead resolves only the flagged ambiguities and records rulings
   in the next dispatch; it does not re-read the source docs.
3. Implement— one writer per disjoint scope (Opus for complex multi-file work,
   Sonnet for pattern-following volume) reads the contract file BY PATH.
4. Verify   — an independent semantic verifier (fresh context, observation-only,
   often driving the real product surface) checks against the contract; it is a
   different agent from the implementer and is told to refute, not to fix.
5. Fix      — a cheap worker fixes verified findings and re-verifies them.
6. Gate     — the lead independently re-runs only the cheap deterministic gates
   (build/tests), then commits and writes a durable round summary to disk.
```

Rules that made it work:

- **Contracts live on disk, not in context.** Workers receive file paths, not
  pasted specs; the lead never holds the full spec either. This is the largest
  context-cost lever in the pattern.
- **Synchronous workers only.** Worker packets must forbid background tasks,
  monitors, and waiting for notifications inside the worker; a stalled waiter
  burns tokens on resumptions (measured failure mode).
- **Verifier ≠ implementer, gates ≠ review.** Keep a semantic verifier even when
  all deterministic gates are green; the validated run caught 17 real defects
  that way. Fold verified findings back as a bounded fix dispatch, not a re-open
  of the implementation conversation.
- **Parallel writers only with disjoint file ownership** declared in both packets;
  otherwise serialize.
- **Durable state on disk** (round summaries, contracts, rulings) so the loop
  survives context compaction and the lead can re-derive state from `git log`
  plus the latest summary.

## Cost-aware invocation

The skill already enforces this policy when active. Use the following wording when an
external harness needs the routing intent stated explicitly:

```text
Minimize accepted-result cost while meeting the acceptance contract. Use the smallest
useful number of independent subagents only when the routed plan is expected to cost
less than the cheapest qualified single-agent route after coordination, verification,
retries, and rescue.

For every worker, pin and verify its model and effort; do not assume inheritance. If
worker pinning is unavailable or delegation is not net-cheaper, do not fan out.
Recommend the cheaper direct lane and apply the premium gate when it is eligible.
```
