#!/usr/bin/env python3
"""Structural gate for an agent-instruction corpus. Zero dependencies.

Checks the three things a machine can settle about a CLAUDE.md / skill corpus, so the
cleaning done by `clean-my-prompt` survives the next month:

  budget     B1 instruction file over its always-loaded budget
             B2 SKILL.md over its on-invoke budget
             B3 frontmatter description over --description-budget
             B4 frontmatter description over the platform's hard 1024-char limit
  structure  S1 instruction file missing a required section
             S2 required sections out of order
             S3 no structural marker (table / fenced block) — flat-list regression
  drift      D1 CLAUDE.md and AGENTS.md are both real files (one must be a symlink)
             D2 reference not reachable from its SKILL.md routing table
             D3 relative link does not resolve
             D4 file past --nav-min lines with no "## Navigation" block
             D5 SKILL.md frontmatter missing, unparseable, or carrying unexpected keys
             D6 frontmatter name does not match the skill directory name
             D7 documented command is not defined in --commands-from
             D8 a file path cited in the docs does not exist
             D9 agents/openai.yaml missing or malformed

D7 and D8 are the only rules that catch a *false statement* rather than a bad shape.
Both extract conservatively — D7 reads only backticked `just x` and command lines inside
fenced blocks, because bare-word extraction matches English prose ("just the", "just
want"); D8 reads only backticked slash-paths with a known code extension.

Usage
  check_agent_docs.py --skills skills --instructions AGENTS.md
  check_agent_docs.py --skills skills --report-cost
  check_agent_docs.py --skills skills --commands-from Justfile --require-structure
  check_agent_docs.py --instructions AGENTS.md \
      --require-section "Authority and Conflict Resolution" --require-section "Skill Routing"

Exit code 1 if any finding is unexempted, so it can gate a commit or a CI job.

Exemptions live in a file (default `.agentdocs-exempt`), one per line:

    B2  skills/legacy-skill/SKILL.md   pre-dates the budget; router split scheduled

Rule id and path must both match. Exempting a rule you have not understood defeats the
point of having it.
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

# ---------------------------------------------------------------- frontmatter

FM_RE = re.compile(r"\A---\n(.*?)\n---\n", re.S)


def parse_frontmatter(text: str) -> tuple[dict[str, str] | None, str | None]:
    """Minimal YAML-subset parser: scalars plus >- / > / | folded blocks.

    Returns (mapping, error). Deliberately not pyyaml — this script must run in any repo
    with nothing installed.
    """
    m = FM_RE.match(text)
    if not m:
        return None, "no YAML frontmatter"

    out: dict[str, str] = {}
    lines = m.group(1).split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith("#"):
            i += 1
            continue
        if line[:1].isspace():
            return None, f"unexpected indentation at {line.strip()!r}"
        if ":" not in line:
            return None, f"cannot parse {line.strip()!r}"

        key, _, value = line.partition(":")
        key, value = key.strip(), value.strip()

        if value in (">", ">-", "|", "|-"):
            block: list[str] = []
            i += 1
            while i < len(lines) and (not lines[i].strip() or lines[i][:1].isspace()):
                block.append(lines[i].strip())
                i += 1
            joiner = "\n" if value.startswith("|") else " "
            out[key] = joiner.join(b for b in block if b).strip()
            continue

        out[key] = value.strip("\"'")
        i += 1

    return out, None


# ---------------------------------------------------------------------- links

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
# Routing tables cite references as bare paths as often as as markdown links —
# `references/foo.md` in backticks or in prose counts as routing to it.
BARE_RE = re.compile(r"(?<![\w/(\[])((?:\.{1,2}/)?(?:[\w.-]+/)*[\w.-]+\.md)\b")
SKIP_SCHEME = ("http://", "https://", "mailto:", "#")


def local_links(text: str) -> list[str]:
    """Explicit markdown link targets, anchors stripped."""
    found = []
    for raw in LINK_RE.findall(text):
        if raw.startswith(SKIP_SCHEME):
            continue
        found.append(raw.split("#", 1)[0])
    return [f for f in found if f]


def cited_paths(text: str) -> list[str]:
    """Every relative .md path the file points at, linked or merely named."""
    out = list(local_links(text))
    for raw in BARE_RE.findall(text):
        if not raw.startswith(SKIP_SCHEME):
            out.append(raw)
    return out


def line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


# ------------------------------------------------------- commands and paths

RECIPE_RE = re.compile(r"^([A-Za-z][A-Za-z0-9_-]*)(?:\s+[^:]*)?:(?!=)", re.M)
FENCE_RE = re.compile(r"^```.*?^```", re.M | re.S)
CODE_EXT = (".py", ".sh", ".bash", ".ts", ".tsx", ".js", ".mjs", ".yaml", ".yml",
            ".json", ".toml", ".sql", ".rb", ".go", ".rs")


def defined_commands(text: str) -> set[str]:
    """Recipe / target names defined in a Justfile or Makefile."""
    return set(RECIPE_RE.findall(text))


def documented_commands(text: str, prefix: str) -> set[str]:
    """`prefix x` cited in backticks, or as a command line inside a fenced block.

    Bare-word extraction is deliberately NOT done: in English prose "just the",
    "just want" and "just because" all match, and the false positives swamp the
    real findings.
    """
    found = set()
    pat = re.compile(rf"{re.escape(prefix)}\s+([a-z][a-z0-9_-]*)")
    for span in re.findall(rf"`{re.escape(prefix)}\s+[a-z][a-z0-9_-]*`", text):
        found.update(pat.findall(span))
    for block in FENCE_RE.findall(text):
        for line in block.split("\n")[1:-1]:
            m = pat.match(line.strip())
            if m:
                found.add(m.group(1))
    return found


def cited_files(text: str) -> set[str]:
    """Backticked relative paths with a code extension — conservative on purpose.

    Skips globs, absolute paths and `~`-rooted paths. Markdown link targets are
    stripped first: a backticked label inside a link is display text, and the target
    itself is already covered by D3.
    """
    text = LINK_RE.sub(" ", text)
    out = set()
    for raw in re.findall(r"`([^`\s]+)`", text):
        if "/" not in raw or raw.startswith(("/", "~", "http")):
            continue
        if any(c in raw for c in "*?{}[]<>()"):
            continue
        if not raw.endswith(CODE_EXT):
            continue
        out.add(raw)
    return out


def check_citations(
    md: Path, rep: Report, roots: list[Path], commands: set[str] | None, prefix: str
) -> None:
    """D7/D8 on one markdown file.

    `roots` are the places a relative path may legitimately resolve against: the repo
    root, the skill package root, and the file's own directory.

    Skill documentation routinely cites paths in *other* systems — a Grafana host's
    `provisioning/…`, a Codex config's `.codex/…`, another project's `src/…`. Those
    are not this repo's files and must not be reported. The discriminator: a citation
    is only checked when its parent directory exists in one of the roots. A path whose
    whole prefix is foreign is someone else's filesystem; a path whose directory is
    ours with the file missing is a real broken citation.
    """
    text = md.read_text(encoding="utf-8")
    rel = str(md)

    if commands is not None:
        for name in sorted(documented_commands(text, prefix)):
            if name not in commands:
                rep.add("D7", rel, f"documents a command that is not defined: {prefix} {name}")

    for cited in sorted(cited_files(text)):
        candidates = [r / cited for r in roots]
        if any(c.exists() for c in candidates):
            continue
        if not any(c.parent.is_dir() for c in candidates):
            continue  # foreign path — its directory is not ours to check
        rep.add("D8", rel, f"cites a file that does not exist: {cited}")


# ------------------------------------------------------------- openai.yaml


def check_openai_yaml(path: Path, skill_name: str, rep: Report) -> None:
    rel = str(path)
    if not path.exists():
        rep.add("D9", rel, "missing agents/openai.yaml (cross-agent UI metadata)")
        return

    fields: dict[str, str] = {}
    inside = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^interface:\s*$", line):
            inside = True
            continue
        if inside:
            if line.strip() and not line[:1].isspace():
                break
            m = re.match(r"\s+([a-z_]+):\s*(.*)$", line)
            if m:
                fields[m.group(1)] = m.group(2).strip().strip("\"'")

    if not inside:
        rep.add("D9", rel, "no top-level 'interface:' block")
        return
    for key in ("display_name", "short_description", "default_prompt"):
        if not fields.get(key):
            rep.add("D9", rel, f"interface.{key} is missing or empty")
    prompt = fields.get("default_prompt", "")
    if prompt and f"${skill_name}" not in prompt:
        rep.add("D9", rel, f"interface.default_prompt must mention ${skill_name}")


# ------------------------------------------------------------------ findings


class Report:
    def __init__(self, exempt: list[tuple[str, str]]) -> None:
        self.findings: list[tuple[str, str, str]] = []
        self.exempted: list[tuple[str, str, str]] = []
        self.notes: list[str] = []
        self._exempt = exempt

    def add(self, rule: str, path: str, message: str) -> None:
        path = path.replace(os.sep, "/")
        if any(r == rule and p == path for r, p in self._exempt):
            self.exempted.append((rule, path, message))
        else:
            self.findings.append((rule, path, message))

    def note(self, message: str) -> None:
        self.notes.append(message)


def load_exempt(path: Path) -> list[tuple[str, str]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) >= 2:
            out.append((parts[0], parts[1].replace(os.sep, "/")))
    return out


# --------------------------------------------------------------- instructions


def check_instructions(
    path: Path, rep: Report, budget: int, required: list[str], require_structure: bool,
    root: Path, commands: set[str] | None, prefix: str
) -> None:
    rel = str(path)
    if not path.exists():
        rep.add("D1", rel, "instruction file does not exist")
        return

    text = path.read_text(encoding="utf-8")
    n = len(text.splitlines())
    if budget and n > budget:
        rep.add("B1", rel, f"{n} lines, always-loaded budget is {budget}")

    # One real file, one symlink.
    sibling = path.with_name("CLAUDE.md" if path.name == "AGENTS.md" else "AGENTS.md")
    if sibling.exists() and not sibling.is_symlink() and not path.is_symlink():
        rep.add(
            "D1",
            rel,
            f"{path.name} and {sibling.name} are both real files; one must be a symlink to the other",
        )

    headings = re.findall(r"^## (.+?)\s*$", text, re.M)
    if required:
        missing = [s for s in required if s not in headings]
        if missing:
            rep.add("S1", rel, "missing required sections: " + ", ".join(missing))
        found = [s for s in headings if s in required]
        expected = [s for s in required if s in found]
        if found != expected:
            rep.add("S2", rel, f"required sections out of order: {found} != {expected}")

    if require_structure:
        has_table = re.search(r"^\|.*\|.*\|", text, re.M)
        has_fence = re.search(r"^```", text, re.M)
        if not (has_table or has_fence):
            rep.add(
                "S3",
                rel,
                "no table or fenced block — reads as a flat list; give it structure",
            )

    for target in local_links(text):
        if not (path.parent / target).exists():
            rep.add("D3", rel, f"link does not resolve: {target}")

    check_citations(path, rep, [root, path.parent], commands, prefix)


# --------------------------------------------------------------------- skills


def reachable_refs(skill_dir: Path, skill_md: Path) -> set[Path]:
    """Files transitively linked from SKILL.md, so a reference may route to another."""
    seen: set[Path] = set()
    queue = [skill_md]
    while queue:
        current = queue.pop()
        if current in seen or not current.exists() or current.suffix != ".md":
            seen.add(current)
            continue
        seen.add(current)
        for target in cited_paths(current.read_text(encoding="utf-8")):
            nxt = (current.parent / target).resolve()
            if nxt not in seen:
                queue.append(nxt)
    return seen


def check_skill(skill_dir: Path, rep: Report, budget: int, nav_min: int, keys: set[str],
                desc_budget: int, root: Path, commands: set[str] | None, prefix: str,
                want_openai: bool) -> int:
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        rep.add("D5", str(skill_dir), "no SKILL.md")
        return 0

    text = skill_md.read_text(encoding="utf-8")
    rel = str(skill_md)

    n = len(text.splitlines())
    if budget and n > budget:
        rep.add("B2", rel, f"{n} lines, on-invoke budget is {budget}; make it a router")

    fm, err = parse_frontmatter(text)
    desc_len = 0
    if fm is None:
        rep.add("D5", rel, f"frontmatter: {err}")
    else:
        extra = sorted(set(fm) - keys)
        if extra:
            rep.add("D5", rel, "unexpected frontmatter keys: " + ", ".join(extra))
        if fm.get("name") != skill_dir.name:
            rep.add("D6", rel, f"frontmatter name {fm.get('name')!r} != directory {skill_dir.name!r}")
        desc = fm.get("description", "")
        desc_len = len(desc)
        if not desc.strip():
            rep.add("D5", rel, "frontmatter description is empty")
        else:
            if desc_len > 1024:
                rep.add("B4", rel, f"description {desc_len} chars, over the platform's hard limit of 1024")
            elif desc_budget and desc_len > desc_budget:
                rep.add("B3", rel, f"description {desc_len} chars, budget is {desc_budget} "
                                   f"(platform truncates at 1024)")

    if want_openai:
        check_openai_yaml(skill_dir / "agents" / "openai.yaml", skill_dir.name, rep)

    # Every reference must be reachable from SKILL.md's routing table (directly or via
    # another reference), and every markdown link must resolve.
    reach = reachable_refs(skill_dir, skill_md)
    refs_dir = skill_dir / "references"
    for md in sorted(refs_dir.rglob("*.md")) if refs_dir.is_dir() else []:
        if md.resolve() not in reach:
            rep.add("D2", str(md), "not reachable from SKILL.md's routing table")

    for md in sorted(skill_dir.rglob("*.md")):
        body = md.read_text(encoding="utf-8")
        for target in local_links(body):
            if not (md.parent / target).exists():
                rep.add("D3", str(md), f"link does not resolve: {target}")
        check_citations(md, rep, [root, skill_dir, md.parent], commands, prefix)
        # A SKILL.md navigates through its routing table, not a Navigation block.
        if nav_min and md.name != "SKILL.md" and len(body.splitlines()) > nav_min:
            if not re.search(r"^## Navigation\s*$", body, re.M):
                rep.add(
                    "D4",
                    str(md),
                    f"{len(body.splitlines())} lines and no '## Navigation' block",
                )

    return desc_len


# ----------------------------------------------------------------------- main


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skills", type=Path, help="directory holding <skill-name>/SKILL.md")
    ap.add_argument("--instructions", type=Path, action="append", default=[],
                    help="CLAUDE.md / AGENTS.md (repeatable)")
    ap.add_argument("--instructions-budget", type=int, default=0,
                    help="line budget for an instruction file (0 = off)")
    ap.add_argument("--skill-budget", type=int, default=0,
                    help="line budget for a SKILL.md (0 = off)")
    ap.add_argument("--nav-min", type=int, default=100,
                    help="markdown past this many lines needs a '## Navigation' block")
    ap.add_argument("--require-section", action="append", default=[],
                    help="'## <name>' the instruction file must contain, in the order given")
    ap.add_argument("--require-structure", action="store_true",
                    help="instruction file must contain a table or fenced block")
    ap.add_argument("--frontmatter-key", action="append",
                    default=["name", "description", "allowed-tools", "license", "version",
                             "metadata"],
                    help="allowed SKILL.md frontmatter key (repeatable; adds to the default set)")
    ap.add_argument("--description-budget", type=int, default=0,
                    help="frontmatter description char budget (0 = off; 1024 always fails)")
    ap.add_argument("--commands-from", type=Path,
                    help="Justfile/Makefile whose recipes are the source of truth for "
                         "commands the docs cite")
    ap.add_argument("--command-prefix", default="just",
                    help="the command word documented commands start with (default: just)")
    ap.add_argument("--require-openai-yaml", action="store_true",
                    help="every skill must carry a valid agents/openai.yaml")
    ap.add_argument("--root", type=Path, default=Path("."),
                    help="repo root that cited paths resolve against (default: cwd)")
    ap.add_argument("--exempt-file", type=Path, default=Path(".agentdocs-exempt"))
    ap.add_argument("--report-cost", action="store_true",
                    help="print the standing always-loaded cost of skill descriptions")
    args = ap.parse_args()

    if not args.skills and not args.instructions:
        ap.error("nothing to check: pass --skills and/or --instructions")

    rep = Report(load_exempt(args.exempt_file))

    commands: set[str] | None = None
    if args.commands_from:
        if not args.commands_from.exists():
            print(f"FAIL D7  {args.commands_from}: command source of truth is missing",
                  file=sys.stderr)
            return 1
        commands = defined_commands(args.commands_from.read_text(encoding="utf-8"))

    for path in args.instructions:
        check_instructions(
            path, rep, args.instructions_budget, args.require_section, args.require_structure,
            args.root, commands, args.command_prefix
        )

    total_desc = 0
    n_skills = 0
    if args.skills:
        if not args.skills.is_dir():
            print(f"FAIL: --skills {args.skills} is not a directory", file=sys.stderr)
            return 1
        for skill_dir in sorted(p for p in args.skills.iterdir() if p.is_dir()):
            if skill_dir.name.startswith("."):
                continue
            n_skills += 1
            total_desc += check_skill(
                skill_dir, rep, args.skill_budget, args.nav_min, set(args.frontmatter_key),
                args.description_budget, args.root, commands, args.command_prefix,
                args.require_openai_yaml
            )

    if args.report_cost and n_skills:
        print(
            f"always-loaded: {n_skills} skill descriptions, {total_desc} chars "
            f"(~{total_desc // 4} tokens) in context every session, whether or not any is used"
        )

    for rule, path, message in rep.findings:
        print(f"FAIL {rule}  {path}: {message}")
    for rule, path, message in rep.exempted:
        print(f"exempt {rule}  {path}: {message}")

    if rep.findings:
        print(f"\n{len(rep.findings)} finding(s).")
        return 1

    checked = []
    if n_skills:
        checked.append(f"{n_skills} skill(s)")
    if args.instructions:
        checked.append(f"{len(args.instructions)} instruction file(s)")
    print("OK: " + ", ".join(checked) + " clean" + (
        f" ({len(rep.exempted)} exempted)" if rep.exempted else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
