# Skills sync — public monorepo installer (self-contained).
# Symlink local skills into Claude Code / Codex / Grok skill dirs.
# Does NOT depend on any private sibling repo.

skills_dir   := justfile_directory() / "skills"
external_dir := justfile_directory() / "external"
home         := env_var('HOME')
claude_dir   := home / ".claude" / "skills"
codex_dir    := home / ".codex" / "skills"
grok_dir     := home / ".grok" / "skills"

# Show available recipes
default:
    @just --list

# Pull third-party skills declared in external.yml into ./external/ (git-ignored),
# recording resolved commit SHAs in external.lock. Run `just add` afterwards.
vendor:
    @scripts/vendor.sh

# Symlink every skill in ./skills and ./external into agent skill dirs
add:
    #!/usr/bin/env bash
    set -euo pipefail
    for dest in "{{claude_dir}}" "{{codex_dir}}" "{{grok_dir}}"; do
        mkdir -p "$dest"
        for src in "{{skills_dir}}"/*/ "{{external_dir}}"/*/; do
            [ -d "$src" ] || continue
            src="${src%/}"
            name="$(basename "$src")"
            # Require SKILL.md for skill dirs
            if [ ! -f "$src/SKILL.md" ]; then
                echo "  warn    $name (no SKILL.md), skip"
                continue
            fi
            target="$dest/$name"
            if [ -L "$target" ]; then
                if [ "$(readlink "$target")" = "$src" ]; then
                    echo "  ok      $target"
                else
                    # Public installer: never steal links owned by another tree.
                    echo "  skip    $target -> $(readlink "$target") (foreign symlink)"
                fi
                continue
            fi
            if [ -e "$target" ]; then
                echo "  skip    $target (exists, not a symlink)"
                continue
            fi
            ln -s "$src" "$target"
            echo "  linked  $target -> $src"
        done
    done

# Remove only the symlinks that point back into this repo
remove:
    #!/usr/bin/env bash
    set -euo pipefail
    for dest in "{{claude_dir}}" "{{codex_dir}}" "{{grok_dir}}"; do
        for src in "{{skills_dir}}"/*/ "{{external_dir}}"/*/; do
            [ -d "$src" ] || continue
            src="${src%/}"
            name="$(basename "$src")"
            target="$dest/$name"
            if [ -L "$target" ] && [ "$(readlink "$target")" = "$src" ]; then
                rm "$target"
                echo "  removed $target"
            fi
        done
    done

# Show install status for each skill in all destinations
status:
    #!/usr/bin/env bash
    set -euo pipefail
    for dest in "{{claude_dir}}" "{{codex_dir}}" "{{grok_dir}}"; do
        echo "$dest:"
        for src in "{{skills_dir}}"/*/ "{{external_dir}}"/*/; do
            [ -d "$src" ] || continue
            src="${src%/}"
            name="$(basename "$src")"
            target="$dest/$name"
            if [ -L "$target" ] && [ "$(readlink "$target")" = "$src" ]; then
                echo "  linked  $name"
            elif [ -e "$target" ]; then
                echo "  other   $name"
            else
                echo "  missing $name"
            fi
        done
    done

# Budgets: AGENTS.md <= 120 lines (always loaded), each SKILL.md <= 200 (loaded on invoke).
# references/ are uncapped but must be routed from their SKILL.md and carry a
# "## Navigation" block past 100 lines. Also checks that every documented `just` recipe
# and cited repo path really exists, and that each skill carries valid UI metadata.
# Check agent-doc budgets, routing and structure (dogfoods clean-my-prompt)
check:
    @python3 skills/clean-my-prompt/scripts/check_agent_docs.py \
        --skills skills \
        --instructions AGENTS.md \
        --skill-budget 200 \
        --instructions-budget 120 \
        --description-budget 900 \
        --commands-from Justfile \
        --require-structure \
        --require-openai-yaml \
        --report-cost
