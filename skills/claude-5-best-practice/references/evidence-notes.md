# Claude 5 evidence notes

This is a dated provenance record, not an operating policy. Reverify load-bearing
facts against current official documentation before implementation or quotation.

## Navigation

- [Source hierarchy](#source-hierarchy)
- [Volatile fact ledger](#volatile-fact-ledger)
- [Field observations: subagent routing](#field-observations-subagent-routing)
- [Field observation 2026-07-25: lead-orchestrator loop (Q-Solo Terminal)](#field-observation-2026-07-25-lead-orchestrator-loop-q-solo-terminal)
- [Policy change 2026-07-26: Opus 5 becomes the default lead](#policy-change-2026-07-26-opus-5-becomes-the-default-lead)
- [Updating this record](#updating-this-record)

---

## Source hierarchy

1. Current Anthropic model, API, pricing, and migration documentation.
2. Anthropic announcements ordered by update date.
3. Controlled same-harness comparisons.
4. Individual field observations.

Checked on 2026-07-26 (Claude Opus 5 launch review):

- Anthropic, “Models overview”
  (https://platform.claude.com/docs/en/docs/about-claude/models/overview): the current
  four-model comparison table — IDs, pricing, context, max output, adaptive thinking,
  knowledge cutoffs, and the Sonnet 5 introductory price through 2026-08-31.
- Anthropic, “Effort”
  (https://platform.claude.com/docs/en/build-with-claude/effort): per-model effort
  ladders and recommendations, the `high` default, `output_config.effort` placement,
  and the prompt-cache invalidation rule for changing effort mid-conversation.
- Anthropic, “Migrating from Claude Opus 4.8 to Claude Opus 5”
  (https://platform.claude.com/docs/en/about-claude/models/migration-guide): thinking
  on by default, the `xhigh`/`max` + disabled-thinking 400, the Opus 5 vs Fable 5
  comparison (retention, Priority Tier, price), refusal billing, and the
  `server-side-fallback-2026-07-01` header.
- Anthropic, “Introducing Claude Opus 5”
  (https://www.anthropic.com/news/claude-opus-5): positioning as near-Fable capability
  at half the price, CursorBench within 0.5% of Fable 5 at max effort, a remaining
  Fable 5 lead on cybersecurity exploitation tasks, launch date 2026-07-24, and
  availability on claude.ai, Claude Code, the API, and Cowork.

Checked on 2026-07-10:

- Anthropic, “Claude Fable 5”
  (https://www.anthropic.com/claude/fable): availability, model ID, pricing, intended
  use, and high-level fallback behavior.
- Anthropic, “Claude Fable 5 and Claude Mythos 5”
  (https://www.anthropic.com/news/claude-fable-5-mythos-5): launch capabilities,
  safeguards, tier relationship, pricing, and initial availability.
- Anthropic, “Pricing”
  (https://docs.anthropic.com/en/docs/about-claude/pricing): accounting structure,
  cache pricing, tool-token cost, and agent-workflow cost components. The indexed page
  can lag new model launches; use the Fable product page for its launch price.
- Anthropic, “Handling stop reasons”
  (https://docs.anthropic.com/en/api/handling-stop-reasons): successful Messages API
  responses and `stop_reason: "refusal"` handling.
- Anthropic, “CLI reference”
  (https://docs.anthropic.com/en/docs/claude-code/cli-usage): session model selection.
- Anthropic model, Fable migration, thinking, task-budget, beta-header, and fallback
  documentation available in the runtime. Exact beta pages and platform matrices are
  the least durable sources; confirm them again before coding.

## Volatile fact ledger

| Claim | Source | Confidence on 2026-07-26 | Boundary |
| --- | --- | --- | --- |
| IDs `claude-fable-5`, `claude-opus-5`, `claude-sonnet-5`; all 1M context and 128k max output | Models overview | High | Aliases and limits can change |
| Fable 5 $10/$50, Opus 5 $5/$25, Sonnet 5 $3/$15 (intro $2/$10 to 2026-08-31), Haiku 4.5 $1/$5 per MTok | Models overview | High | API price does not describe subscription credits; the intro price expires |
| Opus 5 is near-Fable on coding/knowledge work (CursorBench within 0.5% at max effort) but behind on cybersecurity exploitation | Opus 5 announcement | Medium | Vendor-reported benchmarks, no independent replication and no local eval |
| Fable 5 requires 30-day retention, has no ZDR, and no Priority Tier; Opus 5 and Sonnet 5 have both | Migration guide | High | Contract and workspace policy are volatile |
| Adaptive thinking on by default across Fable 5/Opus 5/Sonnet 5; effort `low` through `max`, default `high`; thinking display summarized or omitted | Effort and migration documentation | High | Request schema can change |
| On Opus 5, disabled thinking at `xhigh`/`max` returns 400 | Migration guide | High | Behavior is model-specific |
| Task budgets use `task-budgets-2026-03-13`, minimum 20k tokens, unsupported by Claude Code/Cowork | Task-budget and migration documentation | Medium | Beta header and surface support are volatile |
| Refusals are HTTP 200 with `stop_reason: "refusal"`; input is not billed when refused before any output | Stop-reason documentation and migration guide | High | Category metadata is non-exhaustive |
| Server fallback uses `fallbacks` with `server-side-fallback-2026-07-01`; SDK/manual alternatives and platform exclusions apply | Migration guide (supersedes the `2026-06-01` header recorded on 2026-07-10) | Medium | Reverify header, SDK list, cache credit, and exclusions |

Do not copy beta headers or platform matrices into durable implementation without a
fresh official lookup.

## Field observations: subagent routing

These sessions explain why the skill requires explicit worker routing. They do not
prove that cheaper workers would have been non-inferior.

| Session | Harness version | Workers | Explicit worker model | Observed result | Permitted conclusion |
| --- | --- | ---: | --- | --- | --- |
| Monitoring-stack overhaul | Unknown | 7 | No; 3 were forks | About 1.06M worker output tokens used Fable; a post-hoc review marked roughly 85% as bounded work worth testing on Sonnet/Opus | Verify inheritance and test a cheaper route; do not claim equivalent quality or a universal saving |
| Token-efficiency investigation | Unknown | 4 | No | About 300k worker tokens used Fable; lead review caught two decision-relevant errors | Explicit model choice changes spend, but this run does not establish Sonnet non-inferiority |

In the observed configuration, fork-style workers inherited the parent model and
ignored overrides. Because the harness version was not recorded, treat this only as a
reason to verify current behavior before using forks for cost-sensitive work.

## Field observation 2026-07-25: lead-orchestrator loop (Q-Solo Terminal)

One full project run in Claude Code (harness version not recorded): a Fable lead ran
an hourly autonomous loop that implemented a 5-phase spec-first frontend (9 pages,
183 unit + 92 e2e tests, 11 commits) in ~10 iterations over ~13 hours.

- Workers: 21 non-fork `general-purpose` subagents, every one dispatched with an
  explicit `model` override (`sonnet` or `opus`). All requested overrides were
  accepted by the harness and output quality was consistent with the requested tier.
  **Effective model was never independently verified** — this run pinned but did not
  verify, so it does not upgrade the inheritance/override claim above; it only adds
  that explicit overrides on non-fork agents behaved as requested in this harness.
- Spend shape (subagent-reported tokens, not billing data): ~3.4M worker tokens
  total — roughly 300k spec distillation (Sonnet), 1.6M implementation (Opus),
  500k browser/semantic verification (Sonnet), 900k fix/hardening (Sonnet). The
  Fable lead performed only routing, arbitration, gate re-runs, and commits.
- Independent semantic verifiers (separate Sonnet agents driving a real browser)
  caught 17 real defects across the run **while all deterministic gates (build,
  typecheck, unit, e2e) were green**, including defect classes tests cannot express
  (mislabeled fixture risk direction, stuck `aria-hidden` from unfired exit
  animations). This is direct support for "deterministic gates never replace
  semantic review," with a measured catch count.
- Two worker stalls occurred when a verification worker waited on background tasks
  that could not notify it (~115k tokens across two resumptions). Adding an explicit
  "synchronous calls only; never background/monitor waits" rule to worker packets
  eliminated the failure mode for the rest of the run.

Permitted conclusion: a routed lead-orchestrator loop can carry a multi-day project
with the premium lead confined to orchestration. No single-agent baseline was run,
so this establishes feasibility and spend shape, not non-inferiority or a universal
saving; it does not qualify as an adoption-rule pass under
`references/routing-and-evaluation.md`.

## Policy change 2026-07-26: Opus 5 becomes the default lead

The skill was renamed from `fable-5-best-practice` to `claude-5-best-practice` and the
tier table was rewritten so that Opus 5 is the default lead and Fable 5 must be
affirmatively justified. What supports this and what does not:

- **Supported by documentation:** the price ratio (2:1), identical context and output
  limits, the shared effort ladder, and the ZDR/Priority Tier split. The derived rule
  “an Opus 5 run at `max` can spend roughly twice the tokens of a Fable 5 run at
  `high` before it costs more” follows from published per-token pricing alone.
- **Vendor-reported, not independently verified:** near-parity on coding and knowledge
  work, and the residual Fable 5 lead on cybersecurity exploitation. No paired local
  runs have been executed on this repo's workloads.
- **Not established:** that Opus 5 is non-inferior on *this user's* task families. The
  premium gate's new presumption is a routing default, not an adoption-rule pass under
  `routing-and-evaluation.md`. A concrete contract failure on Opus 5 at `max` still
  justifies Fable 5 for that task.

Both field observations above predate Opus 5 (they ran with a Fable lead when Fable
was the only frontier option). Their evidence about worker inheritance, override
behavior, and the value of independent semantic verification carries over unchanged;
their choice of a Fable lead does not.

## Updating this record

For every changed default, record the official page, access date, exact supported
claim, and evidence boundary. A one-off route may be a canary; it becomes a default
only after the procedure in `references/routing-and-evaluation.md` passes.
