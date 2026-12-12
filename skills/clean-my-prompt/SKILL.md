---
name: clean-my-prompt
description: Audit and clean the persistent instruction context an agent re-reads every session — CLAUDE.md / AGENTS.md, skill SKILL.md and references, and (for recurring automations) memory files, indexes and scheduled-task prompts — so it stops decaying into a bloated, self-contradicting prompt that is worse than none. Two modes - repo mode for any CLAUDE.md/skill corpus, loop mode for Claude Code /loop crons and Codex automations.
---

# clean-my-prompt

Instruction context **decays**, and it decays whether or not a loop is driving it. Left to
grow unattended, a CLAUDE.md or SKILL.md acquires: more lines every week; more bullets,
especially procedural ones, whose effect degrades fast past a few dozen; internal
contradictions; and finally a generalization collapse where so many special cases are pinned
that the agent stops reasoning and starts pattern-matching. The end state is a prompt that is
**worse than having none**. This skill diagnoses that decay with evidence and fixes it.

**Cutting lines is not the fix.** A hand cut moves the intercept and leaves the slope alone;
the file returns to its old size on schedule. Only a gate in the commit path changes the
derivative, and only a stated target shape tells the next session where things go. Both are
required — see [references/target-shape.md](references/target-shape.md).

This is a destructive-edit + behavior-change task on the user's context. Move carefully, show
evidence before editing, and put the irreversible / judgment calls behind the decision gate.

## Two modes — pick one before anything else

| | **repo mode** | **loop mode** |
|---|---|---|
| Target | a repo's `CLAUDE.md` / `AGENTS.md` + its skill corpus | one recurring automation's whole context surface |
| Driven by | interactive sessions | a `/loop` cron or Codex automation |
| Extra decay | contradictions, procedural-bullet sprawl, one-fact-two-homes | memory-as-changelog, no-exit rules, queue growth |
| Read history from | `git log` on the instruction files | run-history `*.jsonl` + the same `git log` |
| Steps | [references/repo-mode.md](references/repo-mode.md) | [references/loop-mode.md](references/loop-mode.md) |

**Repo mode** applies when the user says a CLAUDE.md / skill feels bloated, contradictory or
ignored; asks to "整理/优化 CLAUDE.md"; or a session catches the instruction file asserting
something false. **Loop mode** applies when the user points at a loop that feels stuck,
repetitive, bloated or "off", or asks to health-check a `/loop` cron or Codex automation. If no
target is named, ask which one.

## Operating protocol

1. Pick the mode above and read only that mode's reference.
2. Measure before asserting. Every finding cites a number you produced — a slope, a byte count,
   a repeat count — never an impression.
3. Diagnose against [references/detection-heuristics.md](references/detection-heuristics.md).
   Each smell there has a quantitative trigger and a fix.
4. Put the calls only the user can make behind the decision gate below.
5. Apply the approved fixes, then install the gate. A cleanup without a gate is a dated
   snapshot, not a result.
6. Report before/after **and the mechanism that changes the derivative**.

## The decision gate

The asymmetry that decides what needs sign-off:

> **Adding a rule needs human sign-off. Deleting, correcting or relocating one does not.**
> A wrongly-added rule pollutes every later session; a wrongly-deleted one is re-added the
> next time it bites.

For a handful of calls, `AskUserQuestion` is enough. For a real cleanup — a budget, a gate, a
content policy, a where-does-this-live split — the questions are too many and too
interdependent for a chat prompt: build an **approval artifact** instead (the
`artifact-best-practice` skill's approval genre), one card per decision, evidence in the card,
and have the user hand back the Markdown table. That table is the sign-off record.

## Reference routing

| Read | When |
|---|---|
| [references/repo-mode.md](references/repo-mode.md) | Mode = repo: the six steps from slope measurement to the gate |
| [references/loop-mode.md](references/loop-mode.md) | Mode = loop: context-surface mapping, run-history forensics, prompt fixes |
| [references/detection-heuristics.md](references/detection-heuristics.md) | Diagnosing: every smell, its quantitative trigger, its fix |
| [references/target-shape.md](references/target-shape.md) | Deciding where things go, and what "clean" looks like when you stop |
| [references/platform-layout.md](references/platform-layout.md) | Loop mode: where the context files live per platform |
| [scripts/check_agent_docs.py](scripts/check_agent_docs.py) | Installing the gate — structural checks a machine can run |

## Boundaries

- **Don't** run the target's actual work, deploy, or rotate secrets — this skill cleans
  *context*, it doesn't operate the system that context describes.
- **Don't self-append a rule you invented.** Adding to an instruction file is the one edit
  this skill always routes through the user, including when the rule looks obviously good.
- **Don't** delete history without an archive unless the user explicitly chose delete.
- **Don't** let this skill accumulate one target's findings. Numbers from a specific audit
  belong in that audit's dated report, not in these files. A method that starts collecting
  conclusions has turned a reading into a rule.
- Treat recalled memory as possibly stale: if it names a file/flag/commit, verify it still
  exists before trusting or repeating it.
