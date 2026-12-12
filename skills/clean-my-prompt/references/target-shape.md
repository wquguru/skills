# Target shape — what the corpus looks like when you stop

A cleaning pass that only subtracts produces a shorter file with the same architecture, and
the same architecture is what regrew it. This file is the end state to aim at: five
conditions, each observed holding in a real repo, each checkable by
[`scripts/check_agent_docs.py`](../scripts/check_agent_docs.py).

Propose these; do not install them silently. Every one of them adds a rule, and adding rules
is the side of the asymmetry that needs sign-off.

## Navigation

- [Why these five](#why-these-five)
- [1. One fact, one home — and one real file](#1-one-fact-one-home--and-one-real-file)
- [2. An authority block, written into the file](#2-an-authority-block-written-into-the-file)
- [3. A router skill, not a knowledge skill](#3-a-router-skill-not-a-knowledge-skill)
- [4. References: unlimited length, mandatory reachability](#4-references-unlimited-length-mandatory-reachability)
- [5. Three gates in the commit path](#5-three-gates-in-the-commit-path)
- [Reading the shape off an unfamiliar repo](#reading-the-shape-off-an-unfamiliar-repo)

---

## Why these five

A dated observation from one production repo, reconstructed from `git log` on its instruction
file. Four eras, same file:

| era | lines | slope | what was in place |
|---|---|---|---|
| after a hand cut | 205 → 413 in 35d | **+5.9/day** | nothing |
| after a line cap + structure check | 318 → 382 in 83d | **+0.77/day** | cap 500, required sections |
| after a CI drift check + authority block | 201 → 211 in 36d | **+0.28/day** | all three gates |

Two things to take from it. The hand cut alone did nothing to the slope — that is the finding
repo-mode step 1 exists to produce. And **the cap never fired**: it was set to 500, the file
peaked at 382. The 8× slope reduction came from the structure check and the authority block,
not from the number. A budget is worth setting, but it is the weakest of the three gates and
it is worthless when chosen above the file's ceiling.

## 1. One fact, one home — and one real file

Three homes, and every fact belongs to exactly one:

| home | holds | loaded |
|---|---|---|
| the instruction file | rules and machine facts that constrain every task | every session |
| skill references | how this code works, why it is shaped this way | on demand |
| `docs/` | incidents, rationale, decisions, post-mortems | never, unless asked |

Cross-agent compatibility must not create a second home. Keep **one real file** and make the
other a symlink — `CLAUDE.md → AGENTS.md`, `.agents/skills/<name> → .claude/skills/<name>` —
so an edit cannot land in one copy only. State which one is real, in the file:

> `CLAUDE.md` is a symlink to this file; only edit `AGENTS.md`.

Two real files with the same content is the one-fact-two-homes smell with extra steps: they
drift in opposite directions, and the agent reads whichever it reaches first.

## 2. An authority block, written into the file

Home assignment does not survive on its own. Without a written rule, the next session adds
its fact wherever it happens to be typing. A short block near the top of the instruction file
is what makes the split durable — six lines, one for each way facts go wrong:

```markdown
## Authority and Conflict Resolution

- This file holds only the stable constraints that every task must obey.
- `<skill>/references/` explains how the code works and why; paths in this file are relative
  to that directory.
- Code, configuration, migrations and content are the source of truth for current runtime
  facts. When a reference contradicts its source, the source wins — and fix the reference in
  the same change.
- Do not hand-copy volatile lists into this file or a SKILL.md: routes, commands, components,
  tool names, prices, version numbers. Name where the source of truth is instead.
- <NAME> is a symlink to this file; only edit <NAME>.
```

The fourth line does more work than the other five together. Hand-copied volatile lists are
the single largest source of the falsifiable-and-false assertions that repo-mode step 3 hunts:
they are correct on the day they are written and silently wrong a month later.

## 3. A router skill, not a knowledge skill

Past a couple hundred lines a `SKILL.md` should stop holding knowledge and start routing to
it. A router has **two required parts and one optional third**, and nothing else:

```markdown
## Operating Protocol
1. Read <instruction file> for global constraints.
2. Load only the reference files matched below; load every match for cross-domain work.
3. Treat code, config and content as current runtime truth; when a reference conflicts with
   its source, follow the source and update the reference in the same change.
4. Run the validation named by the reference you used, then the repo's own `check`.

## Reference Routing
| Task | Read |
|---|---|
| <a task shape, in the user's words> | `references/<file>.md` |

## Companion Skills        ← optional; see below
| Generic concern | Also use |
|---|---|
| <framework or vendor> | `<skill-name>` |
```

Observed working sizes for that shape: instruction file ~210 lines, router ~75 lines,
references 70–1100 lines. The router stays small precisely because it asserts nothing —
the routing table is the only thing that grows, one row per reference, and a row costs
one line.

**Operating Protocol and Reference Routing are required. Companion Skills is not.** It
earns its place only when the skill sits next to *generic* skills whose territory it
would otherwise seem to claim — a project skill beside `nextjs` and `stripe-one-time`,
say. Without the table there, the router implicitly claims to cover framework questions
it has no content for, and the agent answers from memory instead of loading the skill
that knows. A self-contained skill with no such neighbours should not invent the table
to fill the slot: an empty or padded Companion Skills section is worse than none, because
the next reader treats its rows as vetted routing.

## 4. References: unlimited length, mandatory reachability

A reference costs nothing until it is opened, so length is the wrong thing to police. Two
rules replace the cap:

- **Reachable from exactly one routing table.** Every file under `references/` appears in the
  router's table, and every path in that table resolves. An unrouted reference is dead weight
  that still shows up in searches; a dangling row sends the agent to a file that is not there.
- **Navigable past ~100 lines.** Anything longer opens with a `## Navigation` list of anchors,
  so the agent can jump rather than read linearly.

That second rule holds at 100% in the observed repo — 22 of 22 references over 100 lines carry
a Navigation block — because CI rejects the commit, not because a note asks nicely.

## 5. Three gates in the commit path

| gate | catches | severity |
|---|---|---|
| **budget** | the instruction file and each `SKILL.md` growing past their tier's number | weakest — worthless if the number sits above the file's ceiling |
| **structure** | regression to a flat bullet list: required sections missing, out of order, no subsections, no tables or fenced blocks | strong — shape is the real failure mode, size is a proxy for it |
| **drift** | routing gaps, dangling links, missing Navigation, frontmatter that has grown extra keys, a symlink replaced by a copy, a documented command or cited path that no longer exists | strongest — it is the only one that catches a *false* statement |

Install all three in the commit path **and** in the repo's own `check` recipe, so a clone
without the hook installed still fails in CI.

One caution on the drift gate, learned by porting one: **extract citations conservatively.**
A bare-word command extractor (`\bjust\s+(\w+)`) works in a Chinese-language corpus and
drowns in an English one, where "just the", "just want" and "just because" all match — read
only backticked or fenced occurrences. And documentation legitimately cites paths in *other*
systems (a target host's config, another project's source); check a cited path only when its
parent directory exists in the repo, so a wholly foreign prefix is skipped rather than
reported. The `pre-commit` framework keeps them
declarative; see repo-mode step 5 for the config.

Name the structure hook after what it prevents. `prevent flat-list regression` tells the next
person why the rule exists; `check sections` does not, and gets deleted.

## Reading the shape off an unfamiliar repo

Before proposing any of this, check what the repo already does — it may have its own
discipline, and these defaults apply only where it has none:

```bash
ls -la CLAUDE.md AGENTS.md                     # is one a symlink to the other?
grep -n '^## ' AGENTS.md CLAUDE.md 2>/dev/null # does it have sections at all?
ls .pre-commit-config.yaml .husky/ 2>/dev/null # is there a commit path to hook into?
grep -rn 'wc -l\|MAX_LINES\|line limit' .github/ scripts/ Justfile Makefile 2>/dev/null
```

A repo that already gates something has an opinion about how; match it rather than importing
this one.
