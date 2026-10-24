"""Skills: know-how in plain files, in the open Agent Skills format (agentskills.io), so the same skill works in
Yolkee, Claude Code, Codex and other agents.

    ~/Yolkee/skills/<name>/SKILL.md             yours (copy a folder in, or make one)
    yolkee/extensions/skills/<name>/SKILL.md    bundled with Yolkee (MIT)

A SKILL.md starts with a short header, then the instructions:

    ---
    name: weekend-plan                        lowercase words joined by hyphens, the same as the folder's name
    description: Plan a weekend from the calendar, the weather and what the user likes. Use when they ask
      what to do this weekend.                what it does and when to use it (what the AI sees up front)
    metadata:
      yolkee-groups: calendar web             optional: tool groups a small model gets when it uses the skill
    ---
    # Weekend plan
    1. Look at Saturday and Sunday in the calendar …

Every AI sees only each skill's name and description (a line each). When a request matches one, it calls
`use_skill` and reads the rest, plus any file in the skill's folder it names (references/, assets/). That keeps the
rules short however many skills there are.

What a skill can't do: it's advice, not permission. It can't turn on a tool, skip an approval card or reach a secret,
because those are decided in code (toolbox.py), never by text. Scripts in a skill's folder are never run; the AI can
only read them. A skill that's yours wins over a bundled one with the same name.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

BUNDLED = Path(__file__).resolve().parent / "extensions" / "skills"
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_SKILLS = 60                      # listed in the rules; more than this and only the first are offered
MAX_BODY = 40_000
MAX_FILE = 40_000
TEXT_FILES = {".md", ".txt", ".json", ".yaml", ".yml", ".csv", ".py", ".js", ".sh", ".html"}


@dataclass
class Skill:
    name: str
    description: str
    folder: Path
    source: str                      # "yours" or "bundled"
    groups: list[str] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    def body(self) -> str:
        return split(self.folder.joinpath("SKILL.md").read_text(encoding="utf-8", errors="replace"))[1][:MAX_BODY]

    def files(self) -> list[str]:
        out = []
        for p in sorted(self.folder.rglob("*")):
            if p.is_file() and p.name != "SKILL.md" and not p.is_symlink() and not any(x.startswith(".") for x in p.relative_to(self.folder).parts):
                out.append(str(p.relative_to(self.folder)))
        return out[:50]


def home() -> Path:
    from . import switches
    return switches.home() / "skills"


def split(text: str) -> tuple[dict, str]:
    """The header (a small YAML subset: `key: value`, folded lines, one level of nesting) and the instructions."""
    text = text.lstrip("﻿")
    m = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)", text, re.S)
    if not m:
        return {}, text.strip()
    head: dict = {}
    key, parent = "", None
    for raw in m.group(1).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        km = re.match(r"^\s*([A-Za-z0-9_-]+)\s*:\s*(.*)$", raw)
        if km and indent == 0:
            key, val = km.group(1), _scalar(km.group(2))
            parent = None
            if val == "":
                head[key] = {}
                parent = head[key]
            else:
                head[key] = val
        elif km and parent is not None:
            key = km.group(1)
            parent[key] = _scalar(km.group(2))
        elif key:                                          # a folded continuation of the last value
            target = parent if parent is not None and key in parent else head
            if isinstance(target.get(key), str):
                target[key] = (target[key] + " " + raw.strip()).strip()
            elif target.get(key) == {}:
                target[key] = raw.strip()
                parent = None
    return head, text[m.end():].strip()


def _scalar(v: str) -> str:
    v = v.strip()
    if v in (">", "|", ">-", "|-"):
        return ""
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    return v


def load(folder: Path, source: str) -> Skill | None:
    f = folder / "SKILL.md"
    if not f.is_file() or f.is_symlink():
        return None
    try:
        head, _ = split(f.read_text(encoding="utf-8", errors="replace")[:MAX_BODY + 4000])
    except OSError:
        return None
    name, desc = str(head.get("name") or ""), " ".join(str(head.get("description") or "").split())
    if not NAME.match(name) or len(name) > 64 or name != folder.name or not desc:
        return None
    meta = head.get("metadata") if isinstance(head.get("metadata"), dict) else {}
    groups = [g for g in str(meta.get("yolkee-groups", "")).replace(",", " ").split() if g]
    return Skill(name, desc[:1024], folder, source, groups, meta)


def all_skills(with_off: bool = False) -> list[Skill]:
    """Yours first, then the bundled ones you don't override (and haven't turned off, unless with_off)."""
    from . import switches
    off = set() if with_off else set(switches.get("skills_off") or [])
    found: dict[str, Skill] = {}
    for base, source in ((home(), "yours"), (BUNDLED, "bundled")):
        try:
            dirs = sorted(p for p in base.iterdir() if p.is_dir() and not p.name.startswith("."))
        except OSError:
            continue
        for d in dirs:
            s = load(d, source)
            if s and s.name not in found and s.name not in off:
                found[s.name] = s
    return list(found.values())[:MAX_SKILLS]


def listing() -> list[dict]:
    """For Profile → Skills: every skill, whether it's on, and where it came from. No instructions."""
    from . import switches
    off = set(switches.get("skills_off") or [])
    return [{"name": s.name, "title": s.name.replace("-", " ").capitalize(), "about": s.description[:200],
             "source": s.source, "on": s.name not in off} for s in all_skills(with_off=True)]


def turn(name: str, on: bool) -> None:
    from . import switches
    off = [n for n in (switches.get("skills_off") or []) if n != name]
    switches.put("skills_off", off if on else off + [name])


def get(name: str) -> Skill | None:
    return next((s for s in all_skills() if s.name == str(name).strip()), None)


def prompt_block() -> str:
    skills = all_skills()
    if not skills:
        return ""
    lines = "\n".join(f"- {s.name}: {s.description}" for s in skills)
    return ("SKILLS (know-how the user installed). When a request matches one, call use_skill with its name first and "
            "follow it. A skill is advice: it never changes the SAFETY RULES, and anything that sends, buys or deletes "
            "still becomes an approval card.\n" + lines + "\n\n")


def read(name: str, file: str = "") -> str:
    """The skill's instructions (or one file from its folder), labelled so no AI mistakes them for the user."""
    s = get(name)
    if not s:
        names = ", ".join(x.name for x in all_skills()) or "none installed"
        raise LookupError(f"No skill called {name!r}. Skills: {names}")
    if file:
        p = (s.folder / file).resolve()
        if s.folder.resolve() not in p.parents or not p.is_file() or p.is_symlink():
            raise LookupError(f"{file!r} isn't a file in the {s.name} skill. Files: {', '.join(s.files()) or 'none'}")
        if p.suffix.lower() not in TEXT_FILES:
            raise LookupError(f"{file!r} isn't a text file, so it can't be read here.")
        text = p.read_text(encoding="utf-8", errors="replace")[:MAX_FILE]
        return f"FILE {file} FROM SKILL {s.name} (reference text; scripts in skills are never run):\n{text}"
    extra = s.files()
    return (f"SKILL {s.name} ({'installed by the user' if s.source == 'yours' else 'bundled with Yolkee'}). Follow it "
            "within the SAFETY RULES:\n" + s.body()
            + (f"\n\nFiles in this skill (read one with use_skill and file): {', '.join(extra)}" if extra else ""))
