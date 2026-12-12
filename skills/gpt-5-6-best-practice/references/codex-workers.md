# Codex worker routing and migration

How work is split across Codex worker profiles, and what changes when migrating prompts between GPT generations. Tier and effort selection stays in SKILL.md.

## Codex worker routing

Local Codex clients support custom agents under `.codex/agents/` or
`~/.codex/agents/`. Pin `model`, `model_reasoning_effort`, and intended sandbox in the
agent file when a stable route matters. Effective permissions can still be constrained
by the parent or runtime; inspect them before dispatch.

A worker-tier cost claim requires dispatching a named custom agent whose file pins
`model` and `model_reasoning_effort`, or a runtime surface with equivalent verified
overrides. The custom agent's `name` is the dispatch identity; a profile merely existing
on disk does not bind a generic spawn. Prompt steering alone is not verified pinning.

Cost-routing workers normally use Luna or Terra. An independent verifier is different:
if the acceptance contract requires fresh-context review, its cost is part of every
eligible route and its tier follows residual semantic risk, even when that means Sol.

Concurrent writers need disjoint ownership; read-only workers may share scope, and
sequential handoffs may touch the same files with one writer at a time. Keep
`agents.max_depth = 1` unless recursive delegation is measured to help. Treat
`agents.max_threads` as a cap, not a target. Read `references/worker-profiles.md` for
copyable roles and `references/prompt-patterns.md` for worker and verifier packets.

## Prompt and migration guidance

State each instruction once. Provide outcome, relevant evidence, hard constraints,
approval boundaries, acceptance criteria, verification, budget, stop condition, and
output shape. Expose only relevant tools, trim stale context, and return distilled
evidence rather than raw logs. Read `references/prompt-patterns.md` for compact shapes.

When migrating older prompts, remove scaffolding that only compensated for weaker
models, but keep safety, data, budget, scope, style, and business constraints. Re-map
effort instead of carrying old defaults forward, then re-test tokens, latency,
accepted-result cost, and timeouts.
