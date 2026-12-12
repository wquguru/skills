# Repository Guidelines

## Authority and Conflict Resolution

- This file holds only the constraints every task in this repo must obey. Anything longer-form belongs in a skill's `references/`, and anything that is an incident or a rationale belongs in `git log`, not here.
- `CLAUDE.md` is a symlink to this file. **Only edit `AGENTS.md`.**
- Each skill's own `SKILL.md` is authoritative for how that skill works; this file never restates it.
- `Justfile`, `external.yml` / `external.lock`, and `.github/workflows/` are the source of truth for commands, vendored pins, and CI. When this file disagrees with one of them, the other one wins — fix this file in the same change.
- Do not hand-copy volatile lists here or into a `SKILL.md`: recipe names, skill inventories, version numbers, file counts. Name where the source of truth is instead. `just check` fails on a command this repo documents but does not define.

## Project Structure & Module Organization

This repository is a **public** collection of Agent Skills (shareable; `npx skills add` / GitHub). Self-authored skills live in `skills/<skill-name>/`, and each skill must include a `SKILL.md`. Optional skill resources belong under the same skill folder, commonly `scripts/`, `references/`, `assets/`, and `agents/openai.yaml`. Third-party vendored skills are declared in `external.yml`, materialized into `external/` under a name prefix (e.g. `3rd-dashboarding`, `matt-grilling`), and pinned in `external.lock`. Site files for the public index live at the repository root (`index.html`, `styles.css`, `assets/`).

This repo must stay **self-contained**: contributors clone it alone and run `just add` / `just vendor` without any private sibling. Do not hard-depend on personal tooling (e.g. a private toolbox checkout).

## Build, Test, and Development Commands

- `just`: list available recipes.
- `just vendor`: fetch third-party skills from `external.yml` into `external/` and update `external.lock`.
- `just add`: symlink all local and vendored skills into `~/.claude/skills`, `~/.codex/skills`, and `~/.grok/skills`.
- `just remove`: remove only symlinks that point back to this repository.
- `just status`: show whether each skill is linked in all destinations.
- `just check`: gate this repo's own agent docs — budgets, routing completeness, structure.

`add` never clobbers foreign symlinks or real directories (safe next to other personal installers).

There is no package build step. For a new or edited skill, run the system validator when available:

```bash
python3 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py skills/<skill-name>
```

## Public Site & Deployment

The public site is a static GitHub Pages index at `https://wquguru.github.io/skills/`. Keep `main` as the source of truth for site edits, and publish from the `gh-pages` branch root with `.nojekyll` preserved.

Prefer branch-based Pages for this repo. Do not reintroduce an Actions-based Pages workflow unless intentionally changing the deploy strategy; `actions/deploy-pages` has a 10 minute deploy timeout, and repeated `deployment_queued` statuses usually mean a GitHub Pages backend queue issue rather than a site-code problem.

When a deployment stalls, inspect Pages state before changing site files:

```bash
gh api repos/wquguru/skills/pages
gh run list --limit 8
gh api 'repos/wquguru/skills/deployments?per_page=8'
gh api repos/wquguru/skills/deployments/<id>/statuses
```

To publish new site changes, update `gh-pages` from `origin/main` in a temporary worktree, keep `.nojekyll`, push `gh-pages`, and verify the live URL. Treat deployment as complete only after Pages reports `built`, the Pages run succeeds, the live HTML contains the expected title/content, and referenced assets return 200.

## Coding Style & Naming Conventions

Name skill folders with lowercase hyphen-case, for example `youtube-toolkit` or `agent-compat-sync`. Keep `SKILL.md` concise and task-focused, with YAML frontmatter containing `name` and `description`. Put deterministic automation in executable scripts under `scripts/`; prefer Bash for repository plumbing and Python for structured validation or filesystem logic. Avoid adding extra docs such as standalone installation guides unless they are directly used by the skill.

## Testing Guidelines

Validate every changed skill with `quick_validate.py`. If a skill includes scripts, run a representative smoke test in a temporary directory or against harmless sample input. For symlink or filesystem automation, test both success and conflict paths before committing.

Run `just check` before committing any `.md` change. It gates three things. **Budgets**, by how often the file is loaded: `AGENTS.md` under 120 lines (every session), each `SKILL.md` under 200 (on invoke), each frontmatter `description` under 900 chars (every session, and the platform truncates at 1024); `references/` are uncapped but must be routed from their `SKILL.md` and carry a `## Navigation` block past 100 lines. **Structure**, so an instruction file cannot regress to a flat bullet list. **Drift**, which is the only part that catches a false statement: a documented `just` recipe that does not exist, a cited repo path that does not exist, a missing or malformed `agents/openai.yaml`, a `CLAUDE.md`/`AGENTS.md` pair where neither is a symlink.

The same check runs in CI (`.github/workflows/agent-docs.yml`), so a clone without `pre-commit install` still fails. `.agentdocs-exempt` suppresses named findings and should stay near-empty — prefer paying the debt to recording it, and never exempt a finding you have not understood.

### Security auditing

Skills are executed by agents, so a malicious or careless skill is a supply-chain risk. CI audits every changed skill with [NVIDIA SkillSpector](https://github.com/NVIDIA/skillspector), a static scanner for prompt injection, data exfiltration (with taint tracking), unicode/zero-width deception, unsafe code, and supply-chain issues. To scan locally before committing:

```bash
uv tool install git+https://github.com/NVIDIA/skillspector.git   # or: pipx install …
skillspector scan skills/<skill-name> --no-llm   # exit 1 == DO_NOT_INSTALL (risk > 50)
```

The scan runs offline (`--no-llm`, no API key), gates the build when a skill scores DO_NOT_INSTALL (risk > 50), and uploads SARIF to the repo Security tab. SkillSpector is pinned to a commit SHA in `.github/workflows/security-audit.yml`; bump it deliberately to adopt upstream changes. Gitleaks (secrets) and shellcheck (shell scripts) also run there. To save compute, PR/push runs scan only the changed skills; the weekly schedule and manual `workflow_dispatch` run a full scan.

The static ruleset is deliberately aggressive and can false-positive on legitimate content (e.g. cautionary prose that mentions `rm -rf`, or `yt-dlp --cookies-from-browser`). When a skill trips the gate on reviewed false positives, accept them into a committed per-skill baseline that the workflow picks up automatically:

```bash
skillspector baseline skills/<skill-name> --no-llm \
  -o skills/<skill-name>/.skillspector-baseline.yaml --reason "why these are safe"
```

Baselines suppress only the listed findings, so the gate still fires on any *new* risk. Review each entry before committing — never baseline a finding you haven't understood.

A third AI layer, Anthropic's security review, catches prompt injection in `SKILL.md` prose. It only activates when a `CLAUDE_API_KEY` repository secret is set; to route it through a third-party Anthropic-compatible gateway, also set an `ANTHROPIC_BASE_URL` secret and use the gateway's key as `CLAUDE_API_KEY`.

## Commit & Pull Request Guidelines

Use concise Conventional Commit-style messages, matching recent history: `feat(scope): ...` or `docs(scope): ...`. Examples include `feat(skills): add english swe daily practice skill` and `docs(readme): add positioning and install guide`.

Pull requests should describe the changed skill, list validation commands run, and note any generated or vendored changes such as `external.lock`. Include screenshots only for changes to `index.html` or visual site assets.

## Agent-Specific Instructions

When creating or updating a skill, use the `skill-creator` guidance. Do not overwrite user-owned skill directories in `~/.claude/skills`, `~/.codex/skills`, or `~/.grok/skills`; use this repo's `just add` and `just remove` so symlinks remain auditable.
