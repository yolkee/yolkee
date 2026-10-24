"""Fresh start: put away chats, history and memory so Yolkee feels brand new (used by test builds).

Nothing is deleted. Everything moves to ~/Yolkee/.previous/<date>/ (the last 3 are kept).
Kept as is: AI sign-ins and API keys, the private link, voice add-on, Yolkee's helper tools.
  python3 -m yolkee.fresh
"""
from __future__ import annotations

import shutil
import sys
import time
from pathlib import Path

PUT_AWAY = ["yolkee.db", "yolkee.db-wal", "yolkee.db-shm", "chats", "tasks", "uploads", "identity", "switches.json", "push"]
PUT_AWAY_GLOB = ["task-*"]          # folders from very old versions


def fresh_start(home: Path) -> Path | None:
    items = [home / n for n in PUT_AWAY if (home / n).exists()]
    for pat in PUT_AWAY_GLOB:
        items += [p for p in home.glob(pat) if p.is_dir()]
    if not items:
        return None
    dest = home / ".previous" / time.strftime("%Y-%m-%d-%H%M%S")
    dest.mkdir(parents=True, exist_ok=True)
    for p in items:
        shutil.move(str(p), str(dest / p.name))
    old = sorted((home / ".previous").iterdir())
    for p in old[:-3]:
        shutil.rmtree(p, ignore_errors=True)
    return dest


if __name__ == "__main__":
    home = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else Path.home() / "Yolkee"
    where = fresh_start(home)
    print(f"Put away in {where}" if where else "Nothing to put away")
