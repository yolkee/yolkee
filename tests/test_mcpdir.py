"""Other apps: the well-known companies' own MCP servers, kept current from the official MCP Registry (only servers
published under the company's own domain, https only, the last good list kept if the Registry is down), and what
connecting an app means, in plain words."""
import json

import pytest

from yolkee import connectors, mcpdir, switches


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(switches, "home", lambda: tmp_path)
    monkeypatch.setattr(mcpdir, "brands", lambda: [{"name": "Stripe", "ns": "com.stripe", "what": "Payments"},
                                                   {"name": "Figma", "ns": "com.figma", "what": "Designs"}])
    return tmp_path


def srv(name, url, kind="streamable-http"):
    return {"server": {"name": name, "remotes": [{"type": kind, "url": url}]}}


def test_only_the_companys_own_servers(home):
    reg = {"com.stripe": {"servers": [srv("com.stripe/mcp", "https://mcp.stripe.com"), srv("com.stripe-fan.tools/x", "https://evil.example/mcp"),
                                      srv("com.stripe/old", "http://mcp.stripe.com")]},
           "com.figma": {"servers": [srv("com.figma.mcp/mcp", "https://mcp.figma.com/mcp"), srv("app.vercel.figma-helper/x", "https://x.vercel.app/mcp"),
                                     srv("com.figma.mcp/t", "https://{env}.figma.com/mcp")]}}
    got = mcpdir.refresh(lambda ns: reg[ns])
    assert [(g["name"], g["url"]) for g in got] == [("Stripe", "https://mcp.stripe.com"), ("Figma", "https://mcp.figma.com/mcp")]
    at, rows = mcpdir.servers()
    assert at > 0 and len(rows) == 2
    monkeypatch_fail = lambda ns: (_ for _ in ()).throw(OSError("down"))
    assert mcpdir.refresh(monkeypatch_fail) == [] and len(mcpdir.servers()[1]) == 2     # the Registry is down: the last good list stays


def test_other_lists_each_company_once(home, monkeypatch):
    mcpdir.refresh(lambda ns: {"servers": [srv(f"{ns}/mcp", f"https://mcp.{ns.split('.')[1]}.com/mcp"), srv(f"{ns}/beta", f"https://beta.{ns.split('.')[1]}.com/mcp")]})
    monkeypatch.setattr(connectors, "CATALOG", [{"id": "stripe", "name": "Stripe", "url": "https://mcp.stripe.com/mcp"}])
    d = mcpdir.listing()
    assert [x["name"] for x in d["items"]] == ["Figma", "Stripe"] and [x["tile"] for x in d["items"]] == [False, True]
    assert d["items"][0]["url"] == "https://mcp.figma.com/mcp" and d["items"][0]["site"] == "figma.com"


def test_the_shipped_list_is_well_formed():
    d = json.loads((mcpdir.Path(mcpdir.__file__).parent / "extensions" / "mcp_directory.json").read_text())
    assert len(d["brands"]) >= 50 and all(s["url"].startswith("https://") for s in d["servers"]) and all(b["about"] for b in d["brands"])
    assert all(any(mcpdir.official(s["server"], b["ns"]) for b in d["brands"] if b["name"] == s["name"]) for s in d["servers"])


def test_what_connecting_means(home, monkeypatch):
    connectors._update("github", id="github", name="GitHub", url="https://api.githubcopilot.com/mcp/", auth="token", connected=True,
                       what="Repos, issues and pull requests",
                       tools=[{"name": "search_repositories", "read": True, "description": "Find repositories. Use the query syntax."},
                              {"name": "create_pull_request", "read": False, "description": "Open a pull request"}])
    a = connectors.about("github")
    assert a["host"] == "api.githubcopilot.com" and a["how"].startswith("With a token")
    assert a["reads"] == [{"name": "search_repositories", "label": "Search repositories", "desc": "Find repositories."}]   # its first sentence
    assert [c["label"] for c in a["changes"]] == ["Create pull request"]
    assert connectors.humanize("listIssues") == "List issues" and connectors.about("nope") is None
