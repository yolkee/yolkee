"""Notes you dictate or type, saved to Apple Notes (folder "Yolkee"), so they're on your iPhone and Mac too."""
from __future__ import annotations

import html
import subprocess

_ADD = r'''
on run argv
  set t to item 1 of argv
  set b to item 2 of argv
  tell application "Notes"
    if not (exists folder "Yolkee") then make new folder with properties {name:"Yolkee"}
    make new note at folder "Yolkee" with properties {name:t, body:b}
  end tell
  return "ok"
end run
'''


class NotesError(RuntimeError):
    pass


def add(title: str, text: str, keep: bool = True) -> str:
    """Saves to Apple Notes, and (keep=True) a copy in Yolkee's own notebook, so the Notes tab has it too."""
    title = " ".join(str(title).split())[:120] or "Note"
    if keep:
        try:
            from . import notebook
            notebook.save_note(title, str(text)[:20000])
        except Exception:
            pass
    body = f"<h1>{html.escape(title)}</h1>" + "".join(f"<div>{html.escape(l) or '<br>'}</div>"
                                                      for l in str(text)[:20000].splitlines())
    try:
        p = subprocess.run(["osascript", "-e", _ADD, title, body], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise NotesError("Notes didn't respond.") from e
    if p.returncode != 0:
        if "-1743" in p.stderr or "Not authorized" in p.stderr:
            raise NotesError("Yolkee isn't allowed to use Notes yet. Allow it in Settings → Allow All.")
        raise NotesError("Couldn't save the note.")
    return f"Saved to Notes (folder Yolkee): {title}"
