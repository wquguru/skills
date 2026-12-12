# Repo mode — cleaning a CLAUDE.md / skill corpus

For a repo's instruction files and the skills that hang off them, driven by interactive
sessions rather than a cron. Six steps: measure, map, falsify, gate the decisions, apply,
report.

## Navigation

- [1. Measure the slope, not the size](#1-measure-the-slope-not-the-size)
- [2. Map the corpus and its homes](#2-map-the-corpus-and-its-homes)
- [3. Hunt contradictions the machine can settle](#3-hunt-contradictions-the-machine-can-settle)
- [4. Put the calls to the user behind a decision gate](#4-put-the-calls-to-the-user-behind-a-decision-gate)
- [5. Apply: budget, split, gate](#5-apply-budget-split-gate)
- [6. Report with the slope](#6-report-with-the-slope)

---

## 1. Measure the slope, not the size

A single line count says nothing — the file was that size the day someone last cleaned it.
**The derivative is the finding.** Reconstruct it from git:

```bash
for h in $(git log --format='%H' --reverse -- CLAUDE.md); do
  printf '%s %s\n' "$(git show -s --format=%cd --date=short "$h")" \
                   "$(git show "$h":CLAUDE.md 2>/dev/null | wc -l | tr -d ' ')"
done | awk 'NR==1||$2!=p{print;p=$2}'
```

(In zsh, `"$h":CLAUDE.md` must be quoted that way — `"$h:CLAUDE.md"` triggers the `:A`
history modifier and silently produces an empty result.)

What you are looking for is a **manual cut followed by the same slope**. Two dated readings,
both real, both anonymized:

| repo | event | slope after |
|---|---|---|
| monitoring stack | 128 → 495 lines in 76 days, hand-cut to 269 | back to 386 in 24 days: **+4.9/day**, unchanged |
| product app | 780 lines, hand-cut to 205 | 413 in 35 days: **+5.9/day**, unchanged |

Any proposal that amounts to "clean it again more carefully" is already falsified by those
numbers — say so, with the number, before proposing anything.

**Then find what did change a slope.** The same product app, later: a line cap plus a
structure check took it to **+0.77/day**; adding a CI drift check and an in-file authority
rule took it to **+0.28/day**. Note what the cap alone did: the cap was 500, the file peaked
at 382, and **it never fired once**. A number that sits above the file's ceiling ratifies the
status quo and gates nothing. See [target-shape.md](target-shape.md) for what did the work.

## 2. Map the corpus and its homes

List every file the agent re-reads and its size: `CLAUDE.md`/`AGENTS.md` (check whether one is
a symlink to the other), each `SKILL.md`, each `references/*.md`. Then ask, per file, **which
home it is**: rules and machine facts / descriptions of the code / incidents and rationale.
Anything living in two homes will drift, and it drifts in opposite directions, which is how a
file ends up contradicting itself.

Measure the **three tiers separately** — they have different costs and therefore different
rules (see step 5):

```bash
wc -l AGENTS.md CLAUDE.md                       # tier 1: every session
for f in skills/*/SKILL.md; do wc -l "$f"; done  # tier 2: on invoke
find skills -path '*/references/*.md' | xargs wc -l | sort -n   # tier 3: on demand
```

Tier 1 also includes every skill's frontmatter `description`, which is loaded for routing
whether or not the skill is used. Sum those to get the standing tax:

```bash
python3 skills/clean-my-prompt/scripts/check_agent_docs.py --skills skills --report-cost
```

## 3. Hunt contradictions the machine can settle

The highest-value findings are assertions that are **falsifiable in one command**: "there is
no file X", "command Y does Z", "the constant is N". Extract every such claim and check it.
A false one that has been standing for a month is worth more than ten stylistic notes — it is
proof the file is not being read as a whole by anyone.

Date the claim against the fact so the finding is undeniable:

```bash
git log -S '<the phrase asserting it>' --format='%cd %h' --date=short -- <instruction-file>
git log --diff-filter=A --format='%cd %h' --date=short -- <the path it denies>
```

Also count **procedural bullets** (`grep -c '^\s*[-*] '`) and flag nested imperative lists:
those degrade fastest and are the usual cause of "the agent ignores my CLAUDE.md". The fix is
not to delete them — it is to collapse each to the rule it implies and send the procedure to a
skill or a script. Then gate the shape so they cannot grow back (step 5).

Run the structural checks with the machine rather than by eye:

```bash
python3 skills/clean-my-prompt/scripts/check_agent_docs.py \
  --skills skills --instructions AGENTS.md
```

## 4. Put the calls to the user behind a decision gate

The gate and its asymmetry are in `SKILL.md`. Two things worth adding here: **a budget number
is always the user's call** — it constrains every future session, so it is an added rule, not
a correction. And **any move between homes is not**: relocating a fact does not change what
the corpus asserts, so do it and report it.

## 5. Apply: budget, split, gate

### Three budgets, not one cap

A single line cap applied to everything gets the answer wrong in both directions — it
ratifies a bloated instruction file and it wrongly condemns a long reference that costs
nothing until it is opened.

| tier | what it is | rule |
|---|---|---|
| **always loaded** | `CLAUDE.md` / `AGENTS.md`, plus every skill's frontmatter `description` | a hard budget, chosen **below** the file's historical ceiling — not above it |
| **loaded on invoke** | each `SKILL.md` | a budget; over it, the file must become a router (see [target-shape.md](target-shape.md)) |
| **on demand** | `references/**.md` | **no length cap.** Instead: must be reachable from exactly one routing table, and anything past ~100 lines carries a `## Navigation` block |

A working reference point for tier 2 is 200 lines, but the number that matters is the one
below the current size. Choosing a cap at or above today's count is the same mistake as the
500-line cap in step 1 that never fired.

### Progressive disclosure, in that order

`CLAUDE.md` → a skill; `SKILL.md` → `references/`; incidents and rationale → an ordinary
`docs/` file the agent does *not* auto-read.

### Gate the shape, not only the size

Size is a proxy; shape is the failure. A 180-line flat bullet list is worse than a 250-line
file with sections and tables. So the gate has two halves:

- **budget check** — tier 1 and tier 2 against their numbers.
- **structure check** — required `##` sections, present and in a defined order; required `###`
  subsections under the section that attracts sprawl; at least one structural marker (a table,
  a fenced block) so the file cannot regress to a flat list. Name the check after what it
  prevents, e.g. `prevent flat-list regression`.

### The gate lives in the commit path

A pre-commit hook, **plus** the repo's own `check` recipe so CI covers a clone without the
hook installed. Using the `pre-commit` framework keeps the hooks declarative:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: agent-docs
        name: "agent docs: budgets, routing, structure"
        entry: python3 skills/clean-my-prompt/scripts/check_agent_docs.py --skills skills
        language: system
        files: '^(AGENTS\.md|CLAUDE\.md|skills/.*\.md)$'
        pass_filenames: false
```

Without a gate you have re-run step 1's falsified experiment.

### A content bar for what gets to stay

The one that survives contact: *only what is core, foundational and slow-changing deserves to
sit in agent context.* A corollary worth proposing: an incident is worth recording only if it
can be **bound to a machine-executable check** (a test, a lint rule, an alert). If it cannot,
it is prose that only works when someone happens to read it — send it to `docs/` or leave it
in `git log`.

The same bar applies to the volatile lists that cause most drift — routes, commands,
components, tool names, prices, version numbers. Hand-copying any of those into an instruction
file guarantees it goes stale; state where the source of truth is instead, and say so in the
file (see the authority block in [target-shape.md](target-shape.md)).

## 6. Report with the slope

Report before/after **and the mechanism that changes the derivative**. "Cut from 386 to 250"
is half a result; "cut to 250 and the pre-commit hook now blocks 251" is the whole one. If the
user declined the gate, say plainly that the slope is unchanged and name the date the file
returns to its old size — you have the slope, so you can compute it.
