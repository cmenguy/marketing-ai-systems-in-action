"""Companion helper (not a book listing) - Loading skills on demand: advertise, activate, then read resources.

A skill is a folder: a SKILL.md with YAML frontmatter (name, description, and
metadata) and a markdown body of instructions, plus optional scripts and
reference files. The loader discloses it in three steps so the agent's context
holds only what the current task needs:

1. advertise: at startup, only each skill's name and description go into the
   planner's prompt, a line or two per skill.
2. activate: when the planner picks a skill, its body is read and added.
3. resource: a script or reference file is read only when the body points to it
   and the task needs it.

A skill carries knowledge and no permission. Its `requires-tools` must already
be granted to the agent, or activation fails. Runs with no API key; the skills
live in ./skills next to this file.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from C01_Menguy_MarketingAISystems import (CAMPAIGN_AGENT_GRANTS,
                                           ToolRegistry, cascade_tools)

SKILLS_DIR = Path(__file__).parent / "skills"


def parse_frontmatter(text):
    """Enough YAML for skill frontmatter: top-level keys, one nested map
    (metadata), and plain scalars continued on indented lines."""
    lines = text.split("\n")
    assert lines[0] == "---", "SKILL.md must start with frontmatter"
    end = lines.index("---", 1)
    meta, parent, last = {}, None, None
    for line in lines[1:end]:
        depth = len(line) - len(line.lstrip())
        key, sep, value = line.strip().partition(":")
        is_key = sep and " " not in key
        if depth == 0 and is_key:
            parent = None
            if value.strip():
                meta[key], last = value.strip().strip('"'), (meta, key)
            else:
                meta[key], parent = {}, key
        elif depth == 2 and is_key and parent:
            meta[parent][key] = value.strip().strip('"')
            last = (meta[parent], key)
        elif last:
            target, k = last
            target[k] += " " + line.strip()
    body = "\n".join(lines[end + 1:]).strip()
    return meta, body


@dataclass(frozen=True)
class SkillCard:
    name: str
    description: str
    folder: Path
    requires: frozenset


def index_skills(root=SKILLS_DIR):
    cards = []
    for path in sorted(root.glob("*/SKILL.md")):
        meta, _ = parse_frontmatter(path.read_text())
        req = meta.get("metadata", {}).get("requires-tools", "")
        cards.append(SkillCard(meta["name"], meta["description"],
                               path.parent, frozenset(req.split())))
    return cards


def advertise(cards):
    return "\n".join(f"- {c.name}: {c.description}" for c in cards)


def activate(card, registry):
    missing = card.requires - registry.grants
    if missing:
        raise PermissionError(f"{card.name} needs {sorted(missing)}")
    _, body = parse_frontmatter((card.folder / "SKILL.md").read_text())
    return body


def resource(card, relpath):
    path = (card.folder / relpath).resolve()
    if card.folder.resolve() not in path.parents:
        raise PermissionError("resource outside the skill folder")
    return path.read_text()


if __name__ == "__main__":
    cards = index_skills()
    print("What the planner sees at startup:\n" + advertise(cards))
    full = ToolRegistry(cascade_tools(), CAMPAIGN_AGENT_GRANTS)
    launch = next(c for c in cards if c.name == "campaign-launch")
    body = activate(launch, full)
    print(f"\nActivated {launch.name}: {len(body.split())} words of "
          "instructions added to context")
    print("Reference loaded on demand:",
          resource(launch, "reference/send-windows.md").splitlines()[0])
    readonly = ToolRegistry(cascade_tools(), {"discover_data"})
    try:
        activate(launch, readonly)
    except PermissionError as err:
        print("\nA read-only agent cannot activate it:", err)
