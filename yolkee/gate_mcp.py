"""The gate (an MCP server): how Claude Code and Codex reach the user's world.

It serves the same tools every AI gets (toolbox.py), checked the same way. request_send_email does NOT send: it
creates an approval card, and the Yolkee service sends exactly what the card shows after the user taps Approve.
Whatever a web page or email tries to make the AI do, it cannot send a message the user hasn't seen.

Started once per task by the runner: python -m yolkee.gate_mcp  (env: YOLKEE_TASK_ID, YOLKEE_DB, YOLKEE_BACKEND)
"""
from __future__ import annotations

import inspect
import os
import typing
from pathlib import Path

from mcp.server.fastmcp import FastMCP

from . import browser_tools as _bt  # noqa: F401  (tests swap its functions)
from . import mailer  # noqa: F401
from . import toolbox
from .db import DB
from .identity import Identity
from .netguard import plain_link  # noqa: F401

TASK_ID = int(os.environ.get("YOLKEE_TASK_ID", "0"))
HOME = Path(os.environ.get("YOLKEE_HOME", str(Path.home() / "Yolkee")))
db = DB(Path(os.environ.get("YOLKEE_DB", str(HOME / "yolkee.db"))))
identity = Identity(HOME)
mcp = FastMCP("gate")

# Once this task has read something private (mail, texts, money, health, files…), what it sends out is narrowed
# (toolbox.Ctx.tainted). The runner also leaves a mark in this file when the AI used its own file or shell tools.
TAINT = {"on": False}
CTX = toolbox.Ctx(db=db, task_id=TASK_ID, identity=identity, backend=os.environ.get("YOLKEE_BACKEND", ""),
                  where="cloud", taint_file=os.environ.get("YOLKEE_TAINT_FILE", ""), flag=TAINT)


def _fresh() -> toolbox.Ctx:
    CTX.taint_file = os.environ.get("YOLKEE_TAINT_FILE", "")      # the runner may mark the task at any time
    return CTX


def _tainted() -> bool:
    return _fresh().tainted()


def _expose(t: toolbox.Tool):
    """One MCP tool per toolbox tool, with the same name, arguments and description."""
    from pydantic import Field
    hints, props = typing.get_type_hints(t.fn), t.params.get("properties", {})

    def ann(name):                                   # the same argument hints the other AIs read
        tp, desc = hints.get(name, str), props.get(name, {}).get("description")
        return typing.Annotated[tp, Field(description=desc)] if desc else tp
    params = [p.replace(annotation=ann(p.name)) for p in list(inspect.signature(t.fn).parameters.values())[1:]]

    def run(*a, **k):
        for p, v in zip(params, a):
            k[p.name] = v
        return toolbox.call(t.name, k, _fresh())
    run.__name__ = run.__qualname__ = t.name
    run.__signature__ = inspect.Signature(params, return_annotation=str)
    run.__annotations__ = {**{p.name: p.annotation for p in params}, "return": str}
    run.__doc__ = t.doc
    return run


for _t in toolbox.REGISTRY.values():                 # callable from Python (tests), whatever the settings
    if not _t.workspace and _t.name != "more_tools":
        globals()[_t.name] = _expose(_t)
for _name in toolbox.gate_names():                   # served to the AI: what the settings allow
    mcp.add_tool(globals()[_name], name=_name, description=toolbox.get(_name).doc)


def names() -> list[str]:
    """Every tool the gate serves (the runner allows exactly these)."""
    return toolbox.gate_names()


if __name__ == "__main__":
    mcp.run()
