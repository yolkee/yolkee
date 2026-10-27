import json
"""Local AI: suggestions that fit this Mac, one-tap install, and whatever local AI is already here."""
import asyncio

from yolkee import localai


def test_recommend_by_memory():
    assert localai.recommend(8) == "bonsai-2:4b"                    # an 8 GB MacBook Air
    assert localai.recommend(16) == "bonsai-2:27b"                  # the strongest that fits 16 GB
    assert localai.recommend(32) == "muse-glimmer:30b-mlx"          # Apple silicon: the MLX build
    assert localai.recommend(64, apple=False) == "bonsai-2:27b"     # an Intel Mac: nothing big, plain builds
    assert localai.recommend(0) == "bonsai-2:4b"                    # unknown memory: the light one


def test_recommend_by_free_disk_too():
    assert localai.recommend(32, free=200) == "muse-glimmer:30b-mlx"
    assert localai.recommend(32, free=15) == "bonsai-2:27b"         # 19 GB models don't fit: the strongest that does
    assert localai.recommend(32, free=4) == "bonsai-2:4b"           # tight: the smallest
    info = {"ram": 32, "apple": True, "free_gb": 2}
    rec = next(m for m in localai.suggestions(info) if m["recommended"])
    assert rec["tag"] == "bonsai-2:4b" and rec["fit"] == "disk"   # setup then says how much room it needs


def test_three_tiers_and_what_fits_this_mac(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    rows = {m["name"]: m for m in localai.suggestions({"ram": 16, "apple": True, "free_gb": 12})}
    assert {m["tier"] for m in rows.values()} == {"light", "everyday", "strong"}
    assert rows["Bonsai 2 27B"]["fit"] == "good" and rows["Bonsai 2 27B"]["recommended"]
    assert rows["Muse Glimmer 30B"]["fit"] == "disk"                # 19 GB won't fit in 12 GB free
    assert localai.suggestions({"ram": 24, "apple": True, "free_gb": 200})[-1]["fit"] == "tight"   # 24 GB for a 32 GB model
    assert rows["Gemma 4 12B"]["tag"] == "gemma4:12b-mlx"


def test_the_weekly_check_drops_what_ollama_no_longer_lists(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))

    def page(url):
        fam = url.rsplit("/", 1)[1]
        if fam == "qwen3.6":                                       # gone from the library
            return "<html>Not found</html>"
        tags = [t for m in localai.CATALOG for t in (m["tag"], m["mlx"]) if t and t.startswith(fam + ":")]
        return "".join(f'<a href="/library/{t}"><span>{t}</span></a> <span>MLX</span> <span>21GB</span> ' for t in tags)
    got = localai.check_catalog(page)
    assert got["tags"]["qwen3.6:27b"] is False and got["sizes"]["muse-glimmer:30b-mlx"] == 21.0
    names = [m["name"] for m in localai.suggestions({"ram": 64, "apple": True, "free_gb": 500})]
    assert "Qwen 3.6 27B" not in names and "Muse Glimmer 30B" in names


def test_tags():
    assert localai.valid_tag("qwen3:8b") and localai.valid_tag("llama3.3:70b") and localai.valid_tag("hf.co/org/model:q4")
    assert not localai.valid_tag("qwen3:8b; rm -rf ~") and not localai.valid_tag("") and not localai.valid_tag("../x")


def test_status_sees_what_is_here(monkeypatch):
    def get(url, timeout=2.5):
        if url.endswith("/api/tags"):
            return {"models": [{"name": "bonsai-2:9b", "size": 3.2e9}, {"name": "llama3.3:70b", "size": 43e9}]}
        if url.endswith("/models"):
            return {"data": [{"id": "mistral-small"}, {"id": "nomic-embed"}]}
        return {"version": "1"}
    monkeypatch.setattr(localai, "_get", get)
    monkeypatch.setattr(localai, "mac", lambda: {"ram": 16, "apple": True, "free_gb": 100})
    s = localai.status()
    assert [m["tag"] for m in s["installed"]] == ["bonsai-2:9b", "llama3.3:70b"]    # big ones are supported too
    assert s["lmstudio"] == ["mistral-small"]
    sug = {m["tag"]: m for m in s["suggested"]}
    assert sug["bonsai-2:27b"]["recommended"] and sug["bonsai-2:9b"]["installed"] and not sug["muse-glimmer:30b-mlx"]["fits"]


def test_one_tap_install(tmp_path, monkeypatch):
    monkeypatch.setenv("WORK_ROOT", str(tmp_path))
    from yolkee import actions, providers
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    steps = []
    monkeypatch.setattr(localai, "ollama_running", lambda: False)
    monkeypatch.setattr(localai, "ollama_app", lambda: None)
    monkeypatch.setattr(actions.shutil, "which", lambda n: None)
    monkeypatch.setattr(localai, "install_ollama", lambda say: steps.append("ollama"))
    monkeypatch.setattr(localai, "start_ollama", lambda: steps.append("start") or True)
    monkeypatch.setattr(localai, "pull", lambda tag, say: steps.append("pull " + tag))
    a = actions.Actions.__new__(actions.Actions)
    job = actions.Job("local_ai")
    asyncio.run(a.do_local_ai(job, "qwen3:8b"))
    assert steps == ["ollama", "start", "pull qwen3:8b"]
    assert providers.settings("ollama") == {"enabled": True, "model": "qwen3:8b"} and "Ready" in job.message


def test_a_broken_ollama_app_is_noticed(tmp_path, monkeypatch):
    """An app unpacked without its permissions can't start: Yolkee replaces it instead of waiting on it."""
    app = tmp_path / "Ollama.app"
    (app / "Contents" / "MacOS").mkdir(parents=True)
    exe = app / "Contents" / "MacOS" / "Ollama"
    exe.write_text("#!/bin/sh\n")
    monkeypatch.setattr(localai, "APPS", (app,))
    assert localai.ollama_broken()
    exe.chmod(0o755)
    assert not localai.ollama_broken()


def test_ready_is_ready_even_while_ollama_sleeps(tmp_path, monkeypatch):
    """Installed and chosen = Ready, not Install, even when Ollama isn't running right now; and someone without a
    local AI is told which model fits their Mac's memory."""
    from yolkee import providers
    man = tmp_path / "manifests"
    (man / "bonsai-2").mkdir(parents=True)
    (man / "bonsai-2" / "4b").write_text(json.dumps({"layers": [{"size": 1.6e9}]}))
    monkeypatch.setattr(localai, "MANIFESTS", man)
    monkeypatch.setattr(localai, "_get", lambda *a, **k: (_ for _ in ()).throw(OSError("not running")))
    monkeypatch.setattr(localai, "mac", lambda: {"ram": 8, "apple": True, "free_gb": 100})
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(providers, "CONFIG", tmp_path / "ai.json")
    assert localai.hint() == {"ram": 8, "tag": "bonsai-2:4b", "name": "Bonsai 2 4B", "size_gb": 1.6}
    providers.update("ollama", enabled=True, model="bonsai-2:4b")
    s = localai.status()
    rec = next(m for m in s["suggested"] if m["recommended"])
    assert rec["tag"] == "bonsai-2:4b" and rec["installed"] and rec["in_use"] and s["in_use"] == "bonsai-2:4b"
    assert localai.hint() is None                                    # set up: nothing more to suggest


def test_the_local_ai_sheet_shows_tiers_for_this_mac():
    import shutil
    import subprocess
    from pathlib import Path
    import pytest
    here = Path(__file__).parent
    node = shutil.which("node")
    if not node or subprocess.run([node, "-e", "require('jsdom')"], capture_output=True, cwd=here).returncode:
        pytest.skip("needs node and jsdom")
    out = subprocess.run([node, str(here / "ui" / "localtiers.js"), str(here.parent / "yolkee" / "static" / "index.html")],
                         capture_output=True, text=True, timeout=90, cwd=here).stdout
    assert "all good" in out, out
