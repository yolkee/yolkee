"""About you (USER.md) and private info (vault): saved, hidden from the AI, used only with the user's OK."""
import asyncio
import importlib
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from aiohttp.test_utils import TestClient, TestServer  # noqa: E402

from yolkee import vault  # noqa: E402
from yolkee.core import Core  # noqa: E402
from yolkee.web import WebFrontend  # noqa: E402
from test_core import make_cfg  # noqa: E402
from test_devices import FakeFaceID  # noqa: E402

H = {"X-Yolkee": "1"}


def test_vault_basics(tmp_path, monkeypatch):
    monkeypatch.setenv("YOLKEE_HOME", str(tmp_path))
    monkeypatch.setattr(vault, "_mac", lambda: False)
    vault.put("Passport number", "X12345678")
    assert vault.items()[0]["hint"] == "•••• 78" and "X12345678" not in (tmp_path / "identity" / "vault.json").read_text()
    assert vault.find("passport")["label"] == "Passport number" and vault.get("passport_number") == "X12345678"
    assert vault.scrub("Booked with X12345678.") == "Booked with [Passport number]."
    for bad in ("Bank password", "Credit card number", "PIN"):
        try:
            vault.put(bad, "1234")
            raise AssertionError(bad)
        except ValueError:
            pass
    assert "Passport number" in vault.prompt_block() and "X12345678" not in vault.prompt_block()


def test_profile_and_private_use(tmp_path, monkeypatch):
    monkeypatch.setattr(vault, "_mac", lambda: False)

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("pv1")
            await c.post("/api/login", json={"code": "pv1"})
            # about you
            await c.post("/api/profile", headers=H, json={"doc": "Aisle seat\nPhone: +1 999 (verified)"})
            d = await (await c.get("/api/profile")).json()
            assert d["doc"] == "Aisle seat" and d["phone"] == ""              # can't sneak in a verified number
            # verify a phone number: the code goes out by Messages
            from yolkee import verify
            sent = {}
            monkeypatch.setattr(verify, "_send_imessage", lambda n, t: sent.update(n=n, t=t))
            j = await (await c.post("/api/verify/start", headers=H, json={"kind": "phone", "value": "(555) 555-0100"})).json()
            assert j["value"] == "+15555550100" and sent["n"] == "+15555550100"
            code = sent["t"].split("code is ")[1][:6]
            assert (await c.post("/api/verify/check", headers=H, json={"kind": "phone", "code": "000000" if code != "000000" else "111111"})).status == 400
            d = await (await c.post("/api/verify/check", headers=H, json={"kind": "phone", "code": code})).json()
            assert d["phone"] == "+15555550100" and d["doc"] == "Aisle seat"
            rules = core.identity.prompt_block("local")
            assert "+15555550100" in rules and "verified" in rules and "Aisle seat" in rules
            cloud = core.identity.prompt_block("cloud")           # a cloud AI: a stand-in, filled in on the Mac
            assert "+15555550100" not in cloud and "«my-phone»" in cloud and "Aisle seat" in cloud
            f = await c.get("/api/profile/file")
            assert "attachment" in f.headers["Content-Disposition"] and "Phone: +15555550100 (verified)" in await f.text()
            # personality changes the tone
            await c.post("/api/identity", headers=H, json={"persona": "playful"})
            assert "Playful" in core.identity.prompt_block()
            # private
            assert (await c.post("/api/vault", headers=H, json={"label": "Card number", "value": "4111"})).status == 400
            await c.post("/api/vault", headers=H, json={"label": "Passport number", "value": "X12345678"})
            rules = core.identity.prompt_block()
            assert "Passport number" in rules and "X12345678" not in rules
            assert (await c.post("/api/vault/passport_number/reveal", headers=H, json={})).status == 403   # needs Face ID

            # the gate tool waits for the user's OK
            tid = core.db.create_task(0, "book a flight", None, "web", "claude", None)
            import os
            os.environ["YOLKEE_DB"] = str(core.cfg.db_path)
            os.environ["YOLKEE_TASK_ID"] = str(tid)
            import yolkee.gate_mcp as gate
            importlib.reload(gate)
            out = {}
            th = threading.Thread(target=lambda: out.update(v=gate.use_private_info("passport", "Delta booking form")))
            th.start()
            aid = None
            for _ in range(50):
                ap = (await (await c.get("/api/approvals")).json())["approvals"]
                if ap:
                    aid, h = ap[0]["id"], ap[0]["hash"]
                    assert ap[0]["kind"] == "private_info" and ap[0]["payload"]["label"] == "Passport number"
                    assert "X12345678" not in str(ap)
                    break
                await asyncio.sleep(0.1)
            # with Face ID on, allowing needs Face ID
            host = f"{c.server.host}:{c.server.port}"
            face = FakeFaceID(c.server.host, f"http://{host}")
            ch = await (await c.post("/api/passkey/challenge", headers=H, json={})).json()
            await c.post("/api/passkey/register", headers=H, json=face.create(ch["challenge"]))
            r = await c.post(f"/api/approvals/{aid}/approve", headers=H, json={"hash": h})
            assert r.status == 403 and (await r.json())["face"]
            ch = await (await c.post("/api/passkey/challenge", headers=H, json={})).json()
            r = await c.post(f"/api/approvals/{aid}/approve", headers=H, json={"hash": h, "face": face.get(ch["challenge"])})
            assert r.status == 200
            await asyncio.to_thread(th.join, 10)
            assert out["v"].startswith("Passport number: X12345678")
            assert core.db.get_approval(aid)["status"] == "used"
            # Show needs a fresh Face ID
            assert (await c.post("/api/vault/passport_number/reveal", headers=H, json={})).status == 403
            ch = await (await c.post("/api/passkey/challenge", headers=H, json={})).json()
            r = await c.post("/api/vault/passport_number/reveal", headers=H, json={"face": face.get(ch["challenge"])})
            assert (await r.json())["value"] == "X12345678"
    asyncio.run(go())


def test_contacts_import(tmp_path, monkeypatch):
    from yolkee import contacts
    assert contacts._label("_$!<Home>!$_") == "Home" and contacts._label("_$!<Work>!$_") == "Work"
    assert contacts.one_line({"street": "100 Elm St\nApt 2", "city": "Springfield", "state": "IL", "zip": "62701",
                              "country": "United States"}) == "100 Elm St, Apt 2, Springfield, IL 62701"
    monkeypatch.setattr(contacts, "my_card", lambda: {"name": "Alex", "addresses": [
        {"label": "Home", "address": "1 Main St, Springfield, IL 62701"}], "phones": [], "emails": []})

    async def go():
        core = Core(make_cfg(tmp_path))
        webfe = WebFrontend(core)
        async with TestClient(TestServer(webfe.app)) as c:
            core.db.add_login_code("ct1")
            await c.post("/api/login", json={"code": "ct1"})
            card = await (await c.get("/api/contacts/me")).json()
            assert card["addresses"][0]["label"] == "Home"
            d = await (await c.post("/api/contacts/import", headers=H, json={"addresses": card["addresses"]})).json()
            assert d["addresses"]["Home"] == "1 Main St, Springfield, IL 62701"
            assert "Home address: 1 Main St" in core.identity.prompt_block("local")
            assert "Home address: «my-home-address» (in Springfield, IL)" in core.identity.prompt_block("cloud")
    asyncio.run(go())


def test_address_fields(tmp_path):
    from yolkee.identity import Identity
    from yolkee import addresses as A
    i = Identity(tmp_path)
    p = i.set_address("Home", {"street": "1 Main St", "line2": "4", "city": "Springfield", "state": "illinois",
                               "zip": "62701", "country": "USA"})
    assert p["address_fields"]["Home"] == {"street": "1 Main St", "line2": "Apt 4", "city": "Springfield", "state": "IL",
                                           "zip": "62701", "country": "United States"}
    assert p["addresses"]["Home"] == "1 Main St, Apt 4, Springfield, IL 62701"
    assert "Home address: 1 Main St, Apt 4, Springfield, IL 62701" in i.read("user")
    # whole address stuffed into Contacts' street field
    f = A.from_contact({"street": "100 Elm St\nSpringfield, IL 62701", "city": "", "state": "", "zip": ""})
    assert (f["street"], f["city"], f["state"], f["zip"]) == ("100 Elm St", "Springfield", "IL", "62701")
    p = i.set_address("Home", {})
    assert "Home" not in p["addresses"]
