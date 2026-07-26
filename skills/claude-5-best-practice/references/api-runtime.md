# Claude 5 API runtime snapshot

This file preserves implementation detail that would overload `SKILL.md`. It is a
2026-07-26 snapshot, not a stable API contract. Reverify every beta header, parameter,
SDK list, and platform exclusion against current Anthropic documentation before coding.
If current verification is unavailable, state the snapshot date and uncertainty rather
than presenting the behavior as current.

## Thinking and budgets

- Adaptive thinking is on by default on Claude Fable 5, Claude Opus 5, and Claude
  Sonnet 5; manual thinking budgets are unsupported. Use `effort` from `low` through
  `max`.
- On Fable 5 thinking is always on. On Opus 5 it can be disabled with
  `thinking: {"type": "disabled"}` only at effort `high` or below; combining it with
  `xhigh` or `max` returns a 400.
- Raw thinking is not returned. `thinking.display` is `summarized` or `omitted`.
  Preserve returned thinking blocks unchanged in same-model multi-turn requests.
- `max_tokens` is the per-request cap covering thinking and response output. At
  `xhigh` or `max`, start around 64k.
- `effort` lives in `output_config` and is request-level. It reshapes the rendered
  prompt, so varying it between turns invalidates prompt-cache prefixes; hold one
  level for a cached session.
- Task budgets apply to a full agentic loop and are distinct from `max_tokens`. In this
  snapshot they require `task-budgets-2026-03-13` on the Messages API, take a minimum
  of 20k tokens, and are not supported by Claude Code or Cowork.

## Data retention and entitlements

Fable 5 requires 30-day retention and is unavailable under zero data retention: on the
Claude API, requests from organizations without 30-day retention return a 400
`invalid_request_error`. Fable 5 also does not support Priority Tier. Opus 5 and
Sonnet 5 support both. Treat this as a hard routing constraint rather than a
preference — a ZDR workload cannot use Fable 5 at any price.

## Refusal handling

A classifier refusal is a successful HTTP 200 response identified by:

```json
{
  "stop_reason": "refusal"
}
```

Branch on `stop_reason`, not HTTP error handling. Read `stop_details.category` only for
monitoring; categories observed in this snapshot include `cyber`, `bio`,
`frontier_llm`, and `reasoning_extraction`, the list is non-exhaustive, and it is not a
basis for bypass attempts. Treat partial content as incomplete.

Billing in this snapshot: a request refused before any output is generated is not
charged for input tokens; if a classifier fires mid-stream, input plus already-streamed
output are billed.

## Fallback mechanisms

Choose one mechanism for a request path and allow at most one model fallback:

| Mechanism | Snapshot scope | Constraint |
| --- | --- | --- |
| Server-side fallback | `fallbacks` (for example `fallbacks: "default"`) with `server-side-fallback-2026-07-01` on the Claude API or Claude Platform on AWS | Unavailable for Message Batches, Amazon Bedrock, Google Cloud, and Microsoft Foundry in this snapshot |
| SDK middleware | TypeScript, Python, Go, Java, and C# middleware retry on supported platforms | Do not combine with server-side fallback on the same request |
| Manual retry | Ruby, PHP, raw HTTP, or custom retry logic | Retry once on a different model; this snapshot uses `fallback-credit-2026-06-01` to avoid duplicate prompt-cache cost |

The 2026-07-10 snapshot of this file recorded `server-side-fallback-2026-06-01`; the
Opus 5 migration guide documents `server-side-fallback-2026-07-01`. Confirm which
header the target account and SDK version accept before shipping.

Before retrying a side-effecting workflow, confirm idempotency or that the refused
attempt completed no external action. Track original refusals and fallback-served
responses separately. Never loop across mechanisms or retry adversarially.

## Verification status

Thinking, effort, retention, refusal, and fallback behavior in this snapshot were read
from `platform.claude.com` documentation (models overview, effort, and the Opus 4.8 →
Opus 5 migration guide) on 2026-07-26. Beta headers and platform matrices remain the
least durable claims here and must not be treated as verified current behavior without
a fresh lookup.
