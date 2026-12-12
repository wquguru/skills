# Claude 5 API behavior

Surface-level API behavior worth knowing before you write the call. Runtime and operational detail lives in api-runtime.md.

## Claude 5 API behavior

- Adaptive thinking is on by default across Fable 5, Opus 5, and Sonnet 5; control
  depth with `effort`, not a manual thinking budget.
- Raw thinking is not returned. `thinking.display` is `summarized` or `omitted`;
  preserve returned thinking blocks unchanged in same-model multi-turn conversations.
- `max_tokens` covers thinking and response output. Give high-effort runs enough room.
- `effort` is a request-level setting that reshapes the prompt, so changing it
  mid-conversation invalidates prompt caching. Pick a level per workload and hold it.
- Task budgets cover a full agentic loop and are distinct from `max_tokens`. They are a
  Messages API beta and are not supported by Claude Code or Cowork in this snapshot.

Read `references/evidence-notes.md` before depending on beta headers or current surface
support. Read `references/api-runtime.md` before implementing task budgets, refusals,
or fallback.
