# Loop mode — cleaning one recurring automation's context surface

For a Claude Code `/loop` cron or a Codex automation. Everything in
[repo-mode.md](repo-mode.md) about instruction files still applies; this file adds the part
only a loop has — a memory/state file it rewrites, a task prompt that drives it, and a run
history that is the strongest available evidence.

## Navigation

- [1. Scope the target](#1-scope-the-target)
- [2. Map the loop's context surface](#2-map-the-loops-context-surface)
- [3. Diagnose against the decay heuristics](#3-diagnose-against-the-decay-heuristics)
- [4. Ask the key judgments](#4-ask-the-key-judgments)
- [5. Apply the approved fixes](#5-apply-the-approved-fixes)
- [6. Report and prevent recurrence](#6-report-and-prevent-recurrence)
- [Screening a task prompt mechanically](#screening-a-task-prompt-mechanically)
- [External references — prior art](#external-references--prior-art)

---

## 1. Scope the target

Identify exactly one loop to clean. If the user named a repo/automation, use it. Otherwise
enumerate candidates and ask via `AskUserQuestion`:

- Claude Code crons: call the `CronList` tool; also `cat <repo>/.claude/scheduled_tasks.json`
  and `~/.claude/scheduled_tasks.json` if present.
- Codex automations: `ls ~/.codex/` and look for an automations/scheduled config; check the
  repo for `AGENTS.md`.

Confirm the **platform** (Claude Code vs Codex) — it decides where the context lives. See
[platform-layout.md](platform-layout.md) for exact file locations and the discovery commands
for each.

## 2. Map the loop's context surface

Gather every artifact the loop re-reads or re-writes each iteration. Read them, and measure
sizes (`wc -l -w -c`). The surface is typically:

| Artifact | Claude Code | Codex |
|---|---|---|
| The task prompt | `scheduled_tasks.json` `prompt`, or `CronList` | the automation's prompt/config |
| Persistent memory | `~/.claude/projects/<enc>/memory/MEMORY.md` + `*.md` | whatever STATUS/state file the prompt maintains |
| Instruction files | `~/.claude/CLAUDE.md` + `<repo>/CLAUDE.md` | `~/.codex/AGENTS.md` + `<repo>/AGENTS.md` |
| Run history (for forensics) | `~/.claude/projects/<enc>/*.jsonl` | `~/.codex/sessions/` or history logs |

**Anchor each artifact to its own last-touch date, not a shared one.** The surface decays on
*independent* cadences — a memory file rewritten yesterday and a CLAUDE.md untouched for months
need different staleness windows, and a single global date gives wrong reads for both. Per
artifact, record its last-modified time: `git log -1 --format=%ai -- <path>` for tracked files,
`stat -f %Sm <path>` (mtime) for untracked ones like `~/.claude/.../memory/*.md`. That per-file
date is the window you measure churn and staleness against in step 3.

## 3. Diagnose against the decay heuristics

Run the checks in [detection-heuristics.md](detection-heuristics.md). Each smell has a
quantitative trigger and a fix. The high-value ones:

- **Memory-as-changelog** — a "one fact" memory file that's grown to a per-iteration log
  (large size, append-not-replace, dense `DONE/deferred/done` markers).
- **Bloated index** — Claude `MEMORY.md` with a single line far over a one-line hook.
- **No-exit task rule** — a "skip / defer on error" clause with no "stop after N failures /
  escalate after M hours" exit. A transient guard becomes a permanent stall.
- **Dead-end human handoff** — the prompt tells the unattended loop to "ask the user to do X";
  nobody reads it in real time, so the loop churns forever.
- **Unbounded queue growth** — each iteration piles up unvalidated/unadopted work. Confirm
  with `git`: commits since the last deploy/adopt marker growing monotonically while reported
  status stays upbeat.
- **Doc-as-cover** — CLAUDE.md / AGENTS.md framing that lets "keep building locally" feel like
  discipline while the loop's actual purpose goes unmet.

**Use the run history as evidence, not vibes.** Extract each iteration's final report from the
`*.jsonl` (or Codex session) logs and look for: the same action repeated K times, a
"queue/count ahead" number rising monotonically, real progress (deploys/merges) stalled. Cite
concrete numbers (file sizes, repeat counts, queue depth) in your findings —
[detection-heuristics.md](detection-heuristics.md) has the extraction one-liners.

**Scale how much history you read to how much the loop has churned.** A loop that fired 200
times since its last clean hides its decay differently than one that fired 8 times — and
reading only the most recent few sessions samples the *tail*, exactly where a degenerate loop
looks calmest. Count the iterations in the window (sessions since the last-touch date from step
2), then sample accordingly:

| iterations since last clean | how to read run history |
|---|---|
| < 10 | deep-read every session |
| 10 – 49 | deep-read the latest ~10, spot-check the oldest 2–3 for when the smell began |
| ≥ 50 | sample across the whole window (early / middle / recent), not just the tail; the early sessions date the onset |

When you sample rather than read exhaustively, **say what you skipped** in your findings — a
silent tail-only read reads as "the loop is fine lately" when the bloat is upstream.

## 4. Ask the key judgments

Before any destructive or behavior-changing edit, surface findings and put the calls **only
the user can make** behind `AskUserQuestion` (or an approval artifact, if there are many —
see the decision gate in `SKILL.md`). Don't ask what you can verify yourself; do ask:

- **Which fixes to apply** (multiSelect) — list each detected smell as an option so the user
  opts in per-fix rather than all-or-nothing.
- **History: archive or delete** — when slimming a bloated memory/state file, archive the old
  body to a cold sibling file vs. drop it (git already has the history).
- **Edit the task prompt itself?** — changing the cron/automation prompt changes the loop's
  future behavior (e.g. adding an exit condition). This is higher-stakes than cleaning files;
  confirm before touching it.
- **The exit / "blocked" policy** — when adding a no-exit fix, ask what should happen on
  persistent failure: stop generating new work and only health-check + alert, keep going, or a
  threshold (after N fails / M hours). This is a real ops-judgment call.

Recommend a default in each question (first option, "(Recommended)") but let the user steer.

## 5. Apply the approved fixes

Common, proven moves:

- **Snapshot + cold archive a bloated memory/state file.** Copy the full file to a sibling
  archive (e.g. `<name>-archive.md`, `type: reference`, with a header pointing back to the live
  file). Rewrite the live file as a short **current-state snapshot** — identity, a single
  `## CURRENT STATE` block, what's blocking, what's next. End it with an explicit rule:
  *"This is a SNAPSHOT — overwrite the state block in place each iteration; do NOT append a
  per-commit log here."* That last line is what stops re-bloat.
- **Shrink the index** (Claude `MEMORY.md`) back to one hook line per memory; add a dim pointer
  for the archive so it's findable but not loaded every run.
- **Add an exit condition** to the task prompt: after N consecutive failures / M hours blocked,
  stop producing new deferred work and switch to health-check + a single loud BLOCKED line +
  (if available) a real notification.
- **Add a counter-rule** where an instruction file gives unproductive cover.

Keep edits minimal and reversible; the archive preserves everything.

## 6. Report and prevent recurrence

Summarize before/after with numbers (sizes, queue depth, repeat count). Flag the **recurrence
risk explicitly**: if you cleaned files but the loop's prompt still says "append progress each
run", the next fire re-bloats them — so the prompt fix in step 5 is what makes the cleanup
durable. If the user declined the prompt edit, say so plainly.

The loop's own equivalent of a commit-path gate is the prompt's **overwrite-in-place rule plus
an exit condition**. Nothing else runs between iterations, so if those two lines are not in the
prompt, the cleanup has no gate at all.

## Screening a task prompt mechanically

Repo mode has a checker in the commit path; a loop has no commit path, so the equivalent is
a screening pass you run **on the prompt text** before reading it closely. Dump the prompt to
a file first (`CronList`, or the `prompt` field of `scheduled_tasks.json`), then:

```bash
P=/tmp/loop-prompt.txt

# 1. Guards with no bound → smell #3 (no-exit task rule).
#    Every hit on the left needs a matching hit on the right somewhere in the prompt.
grep -nEi 'skip|defer|do not deploy|不要|跳过|暂缓' "$P"
grep -nEi '[0-9]+ *(consecutive|次|failures?|hours?|小时)|after N|stop after|escalate' "$P"

# 2. Resolution paths that need a human → smell #4 (dead-end handoff).
grep -nEi 'ask (the )?(user|operator|human)|tell the user|请用户|让用户|通知我' "$P"

# 3. Append-style state instructions → smell #1 (memory-as-changelog).
#    A hit here against a file the loop also re-reads is the re-bloat engine.
grep -nEi 'append|add a line|log (it|each|the)|记录|追加|写入日志' "$P"

# 4. Does it ever say to overwrite rather than accumulate?
grep -nEi 'overwrite|replace in place|snapshot|覆盖|就地替换' "$P"
```

Read the four results together, not separately:

| pattern | reading |
|---|---|
| hits in 1-left, none in 1-right | a transient guard with no exit — it will become a permanent stall |
| any hit in 2 | the loop's escape hatch is a person who is not watching |
| hits in 3, none in 4 | the state file is instructed to grow forever |
| hits in 3 **and** 4 | check which one governs the file the loop re-reads |

This is a screen, not a verdict — it tells you where to look in the run history (step 3),
and it is deliberately not a script. **The reason it is not a script is worth stating:** a
loop's prompt is prose written for a model, so these patterns produce false positives the
way an English-language command extractor does, and there is no commit hook to attach the
result to. Turn it into a script only once you have run it against several real loops and
know which patterns actually predicted a degenerate one.

## External references — prior art

Security-clean, MIT/local-only, read for ideas rather than running. This skill's niche —
auditing the *loop* (its prompt, exit conditions and run history), not just a static memory
file — appears unoccupied, but these are worth reading for depth on the memory half:

- **`wan-huiyan/memory-hygiene`** (GitHub) — the closest analogue: tiered memory architecture,
  index truncation-risk thresholds, inline-content-extraction, and an approval gate before
  destructive edits. Best single reference for the memory-file cleanup mechanics.
- **`/slim` self-audit** (ai-muninn blog) — per-turn token-cost measurement and the
  index→one-line-pointer + subfile shrink mechanic (mirrors step 5's "shrink the index").
- **Pensyve** (`major7apps/pensyve`) — FSRS decay scoring for "stale memory". Borrow the
  recency-decay *concept* for smell #7; don't pull in its runtime.

Avoid hosted "memory hygiene" SaaS that ask you to paste memory contents off-machine, and don't
copy any destructive shell or service-restart commands from third-party SKILL.md files
verbatim.
