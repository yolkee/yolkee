"""WHOOP, Oura and Withings through their official APIs, read-only.

Each company lets anyone make a free personal "app" on its developer site (a couple of minutes, no approval for your
own data). You paste that app's Client ID and Secret into Yolkee once; you then sign in on the company's own page and
allow reading; Yolkee keeps the keys in the Mac's Keychain and brings in your sleep, recovery, heart and body numbers
(a week at a time) into Health. Nothing is ever written back. Garmin and Fitbit don't offer this to individuals.
"""
from __future__ import annotations

import json
import re
import secrets
import time
import urllib.parse
from datetime import date, datetime, timedelta

from . import connectors, healthrecords

SERVICE = "Yolkee wearables"

PROVIDERS = {
    "whoop": {
        "name": "WHOOP", "icon": "whoop.com", "dev": "https://developer-dashboard.whoop.com/",
        "auth": "https://api.prod.whoop.com/oauth/oauth2/auth", "token": "https://api.prod.whoop.com/oauth/oauth2/token",
        "scope": "offline read:recovery read:cycles read:sleep read:workout read:profile read:body_measurement",
        "scopes_note": "Tick every read box",
        "create": "Tap Create App",
    },
    "oura": {
        "name": "Oura", "icon": "ouraring.com", "dev": "https://developer.ouraring.com/applications",
        "auth": "https://cloud.ouraring.com/oauth/authorize", "token": "https://api.ouraring.com/oauth/token",
        "scope": "email personal daily heartrate workout spo2",
        "scopes_note": "Tick all five boxes",
        "create": "Tap New Application",
    },
    "withings": {
        "name": "Withings", "icon": "withings.com", "dev": "https://developer.withings.com/dashboard/",
        "auth": "https://account.withings.com/oauth2_user/authorize2", "token": "https://wbsapi.withings.net/v2/oauth2",
        "scope": "user.metrics,user.activity",
        "scopes_note": "Choose the Public API; no other settings needed",
        "create": "Create an application",
    },
}
NOT_OFFERED = {
    "garmin": "Garmin only gives its API to companies. In the Garmin Connect app, turn on Apple Health sharing and it "
              "comes in through Apple Health.",
    "fitbit": "Google is switching off Fitbit's API (Oct 30, 2026). In the Google Health app: your picture → Partner "
              "apps → Apple Health, and it comes in through Apple Health. For older years, drop a Google Takeout file "
              "into Records.",
}

_flows: dict[str, dict] = {}


class WearableError(Exception):
    pass


def _get(pid: str) -> dict:
    from . import keychain
    try:
        raw = keychain.get(SERVICE, pid)
        return json.loads(raw) if raw else {}
    except Exception:
        return {}


def _set(pid: str, value: dict | None) -> None:
    from . import keychain
    if value is None:
        try:
            keychain.delete(SERVICE, pid)
        except Exception:
            pass
        return
    keychain.set(SERVICE, pid, json.dumps(value), f"Yolkee: {PROVIDERS[pid]['name']} connection")


def status() -> list[dict]:
    out = []
    for pid, p in PROVIDERS.items():
        s = _get(pid)
        out.append({"id": pid, "name": p["name"], "icon": p["icon"], "dev": p["dev"], "scopes": p["scopes_note"],
                    "create": p["create"], "auto": pid in ("oura", "whoop"),
                    "has_app": bool(s.get("client_id")), "connected": bool(s.get("refresh") or s.get("access")),
                    "synced": s.get("synced", 0), "error": s.get("error", "")})
    return out


def set_app(pid: str, client_id: str, client_secret: str) -> None:
    if pid not in PROVIDERS:
        raise WearableError("Unknown app.")
    client_id, client_secret = (client_id or "").strip(), (client_secret or "").strip()
    if len(client_id) < 6 or len(client_secret) < 6:
        raise WearableError("Paste both the Client ID and the Client Secret.")
    _set(pid, {"client_id": client_id, "client_secret": client_secret})


def disconnect(pid: str) -> None:
    _set(pid, None)


def owns(state: str) -> bool:
    return state in _flows


def start(pid: str, redirect: str) -> str:
    """The company's sign-in page; it comes back to Yolkee's /connect/callback with a one-time code."""
    s = _get(pid)
    if not s.get("client_id"):
        raise WearableError("Add your app's Client ID and Secret first.")
    for k in [k for k, v in _flows.items() if time.time() - v["t"] > 600]:
        _flows.pop(k, None)
    state = secrets.token_urlsafe(18)
    _flows[state] = {"pid": pid, "redirect": redirect, "t": time.time()}
    p = PROVIDERS[pid]
    q = {"response_type": "code", "client_id": s["client_id"], "redirect_uri": redirect, "scope": p["scope"],
         "state": state}
    return p["auth"] + "?" + urllib.parse.urlencode(q)


def _token(pid: str, form: dict) -> dict:
    p, s = PROVIDERS[pid], _get(pid)
    form = {**form, "client_id": s["client_id"], "client_secret": s["client_secret"]}
    if pid == "withings":
        form["action"] = "requesttoken"
    st, _, body = connectors._http(p["token"], data=urllib.parse.urlencode(form).encode(), method="POST",
                                   headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
    try:
        j = json.loads(body or b"{}")
    except ValueError:
        j = {}
    if pid == "withings":
        if j.get("status") != 0:
            raise WearableError(f"Withings said no ({j.get('error') or j.get('status')}).")
        j = j.get("body") or {}
    if st >= 400 or not j.get("access_token"):
        raise WearableError(f"{p['name']} didn't give access ({j.get('error_description') or j.get('error') or st}).")
    s.update(access=j["access_token"], refresh=j.get("refresh_token") or s.get("refresh", ""),
             expires=time.time() + int(j.get("expires_in") or 3600) - 60, error="")
    _set(pid, s)
    return s


def finish(state: str, code: str) -> str:
    f = _flows.pop(state, None)
    if not f:
        raise WearableError("This sign-in expired. Try again.")
    _token(f["pid"], {"grant_type": "authorization_code", "code": code, "redirect_uri": f["redirect"]})
    return f["pid"]


def _access(pid: str) -> str:
    s = _get(pid)
    if not s.get("access"):
        raise WearableError(f"{PROVIDERS[pid]['name']} isn't connected.")
    if time.time() > s.get("expires", 0) and s.get("refresh"):
        s = _token(pid, {"grant_type": "refresh_token", "refresh_token": s["refresh"]})
    return s["access"]


def _api(pid: str, url: str, data: dict | None = None) -> dict:
    h = {"Authorization": f"Bearer {_access(pid)}", "Accept": "application/json"}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        h["Content-Type"] = "application/x-www-form-urlencoded"
    st, _, b = connectors._http(url, data=body, headers=h, method="POST" if data is not None else "GET")
    if st == 401:
        raise WearableError("Sign in again (access ended).")
    if st >= 400:
        raise WearableError(f"{PROVIDERS[pid]['name']} answered {st}.")
    return json.loads(b or b"{}")


# ---- reading: every source becomes {day: {"Sleep": h, "HRV": ms, ...}} ------------------------------------------
def _day(iso: str, offset: str = "") -> str:
    """The person's own date for a WHOOP time: WHOOP gives UTC ("…Z") plus the wearer's offset ("-05:00"), so a
    7 AM wake-up in Shanghai (23:00 UTC the day before) still counts as this morning."""
    try:
        t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        if t.tzinfo is None:
            return str(iso)[:10]
        m = re.fullmatch(r"([+-])(\d{2}):?(\d{2})", offset or "")
        if m:
            sign = 1 if m.group(1) == "+" else -1
            return (t + sign * timedelta(hours=int(m.group(2)), minutes=int(m.group(3)))).date().isoformat()
        return t.astimezone().date().isoformat()                # no offset given: this Mac's time zone
    except (TypeError, ValueError):
        return (iso or "")[:10]


def _whoop(days: int) -> dict:
    base, start = "https://api.prod.whoop.com/developer", (datetime.utcnow() - timedelta(days=days)).strftime("%Y-%m-%dT00:00:00.000Z")
    out: dict = {}

    def pages(path):
        nxt, n = "", 0
        while n < 20:
            q = {"start": start, "limit": 25, **({"nextToken": nxt} if nxt else {})}
            j = _api("whoop", f"{base}{path}?" + urllib.parse.urlencode(q))
            yield from j.get("records") or []
            nxt, n = j.get("next_token") or "", n + 1
            if not nxt:
                break
    for r in pages("/v2/recovery"):
        sc = r.get("score") or {}
        d = out.setdefault(_day(r.get("created_at"), r.get("timezone_offset", "")), {})
        if sc.get("recovery_score") is not None:
            d["Readiness"] = sc["recovery_score"]
        if sc.get("hrv_rmssd_milli") is not None:
            d["HRV"] = round(sc["hrv_rmssd_milli"], 1)
        if sc.get("resting_heart_rate") is not None:
            d["Resting heart rate"] = sc["resting_heart_rate"]
        if sc.get("spo2_percentage") is not None:
            d["Oxygen"] = round(sc["spo2_percentage"], 1)
    try:
        for r in pages("/v2/cycle"):                          # the day's strain and energy
            sc = r.get("score") or {}
            d = out.setdefault(_day(r.get("start"), r.get("timezone_offset", "")), {})
            if sc.get("strain") is not None:
                d["Strain"] = round(sc["strain"], 1)
            if sc.get("kilojoule") is not None:
                d["Energy"] = round(sc["kilojoule"] / 4.184)
            if sc.get("average_heart_rate") is not None:
                d["Heart rate"] = sc["average_heart_rate"]
    except WearableError as e:
        if "Sign in again" in str(e):
            raise
    nights: dict[str, list] = {}                          # asleep, woke up, asleep again: one night, both parts
    for r in pages("/v2/activity/sleep"):
        if r.get("nap"):
            continue
        st = (r.get("score") or {}).get("stage_summary") or {}
        asleep = sum(st.get(k, 0) for k in ("total_light_sleep_time_milli", "total_slow_wave_sleep_time_milli",
                                            "total_rem_sleep_time_milli"))
        nights.setdefault(_wake_day(r.get("end"), r.get("timezone_offset", "")), []).append((asleep, r.get("score") or {}))
    for day, parts in nights.items():
        d = out.setdefault(day, {})
        if sum(a for a, _ in parts):
            d["Sleep"] = round(sum(a for a, _ in parts) / 3_600_000, 2)
        sc = max(parts, key=lambda x: x[0])[1]             # the score of the main part
        if sc.get("sleep_performance_percentage") is not None:
            d["Sleep score"] = sc["sleep_performance_percentage"]
    return out


def _wake_day(iso: str, offset: str = "") -> str:
    """The morning a piece of sleep belongs to: its own date, or the next one when it ends in the evening (asleep at
    9 PM, awake at 11 PM, asleep again at 1 AM is all one night)."""
    day = _day(iso, offset)
    try:
        t = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
        m = re.fullmatch(r"([+-])(\d{2}):?(\d{2})", offset or "")
        if m and t.tzinfo:
            t = t + (1 if m.group(1) == "+" else -1) * timedelta(hours=int(m.group(2)), minutes=int(m.group(3)))
        if t.hour >= 18:
            return (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    except (TypeError, ValueError):
        pass
    return day


def _oura_night(r: dict) -> str | None:
    """Which morning an Oura sleep period counts for, or None when it isn't the night's sleep (a nap, a rest, a
    deleted one). Oura splits a night you woke up in into parts, the longer one "long_sleep"; a short "sleep" part
    counts when it started in the evening or the night, not when it's an afternoon nap."""
    kind = r.get("type")
    try:
        start = datetime.fromisoformat(str(r.get("bedtime_start")))
        end = datetime.fromisoformat(str(r.get("bedtime_end")))
    except (TypeError, ValueError):
        return r.get("day") if kind in ("long_sleep", None) else None
    if kind not in ("long_sleep", "sleep", None) or (kind == "sleep" and 11 <= start.hour < 18):
        return None
    return (end.date() + timedelta(days=1 if end.hour >= 18 else 0)).isoformat()


def _oura(days: int) -> dict:
    s, e = (date.today() - timedelta(days=days)).isoformat(), (date.today() + timedelta(days=1)).isoformat()   # Oura's end is exclusive: tomorrow brings today in
    q = "?" + urllib.parse.urlencode({"start_date": s, "end_date": e})
    base = "https://api.ouraring.com/v2/usercollection"
    out: dict = {}
    for r in _api("oura", f"{base}/daily_sleep{q}").get("data") or []:
        out.setdefault(r["day"], {})["Sleep score"] = r.get("score")
    for r in _api("oura", f"{base}/daily_readiness{q}").get("data") or []:
        out.setdefault(r["day"], {})["Readiness"] = r.get("score")
    for r in _api("oura", f"{base}/daily_activity{q}").get("data") or []:
        out.setdefault(r["day"], {})["Steps"] = r.get("steps")
        if r.get("active_calories") is not None:
            out[r["day"]]["Energy"] = r.get("active_calories")
    try:
        for r in _api("oura", f"{base}/daily_spo2{q}").get("data") or []:
            v = (r.get("spo2_percentage") or {}).get("average")
            if v:
                out.setdefault(r["day"], {})["Oxygen"] = round(v, 1)
    except WearableError:
        pass
    nights: dict[str, list] = {}                          # a night you woke up in comes in parts: add them up
    for r in _api("oura", f"{base}/sleep{q}").get("data") or []:
        day = _oura_night(r)
        if day:
            nights.setdefault(day, []).append(r)
    for day, parts in nights.items():
        d = out.setdefault(day, {})
        total = sum(p.get("total_sleep_duration") or 0 for p in parts)
        if total:
            d["Sleep"] = round(total / 3600, 2)
        r = max(parts, key=lambda p: p.get("total_sleep_duration") or 0)   # heart and breathing from the main part
        if r.get("average_hrv"):
            d["HRV"] = r["average_hrv"]
        if r.get("lowest_heart_rate"):
            d["Resting heart rate"] = r["lowest_heart_rate"]
        if r.get("average_breath"):
            d["Respiratory rate"] = round(r["average_breath"], 1)
    return {k: {n: v for n, v in d.items() if v is not None} for k, d in out.items()}


def _oura_now() -> dict:
    """Today, as it happens: your heart since midnight (every few minutes, as the ring last synced) and the latest."""
    midnight = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).astimezone()
    j = _api("oura", "https://api.ouraring.com/v2/usercollection/heartrate?"
             + urllib.parse.urlencode({"start_datetime": midnight.isoformat(timespec="seconds")}))
    rows = [r for r in j.get("data") or [] if r.get("bpm") and r.get("timestamp")]
    if not rows:
        return {"hr_day": date.today().isoformat(), "hr_series": []}
    series, last_slot = [], ""
    for r in rows:                                        # one point per 5 minutes is plenty for a day's line
        slot = r["timestamp"][:15]                        # ten-minute slots, by the clock in the timestamp
        if slot != last_slot:
            series.append([r["timestamp"], r["bpm"]])
            last_slot = slot
    r = rows[-1]
    return {"hr": r["bpm"], "hr_at": r["timestamp"], "hr_how": r.get("source", ""), "hr_day": date.today().isoformat(),
            "hr_series": series[-300:]}


def _withings(days: int) -> dict:
    j = _api("withings", "https://wbsapi.withings.net/measure",
             {"action": "getmeas", "meastypes": "1,9,10,11", "category": 1,
              "startdate": int(time.time() - days * 86400), "enddate": int(time.time())})
    out: dict = {}
    for g in (j.get("body") or {}).get("measuregrps") or []:
        d = out.setdefault(date.fromtimestamp(g["date"]).isoformat(), {})
        m = {x["type"]: x["value"] * (10 ** x["unit"]) for x in g.get("measures") or []}
        if 1 in m:
            d["Weight"] = round(m[1], 1)
        if 10 in m and 9 in m:
            d["Blood pressure"] = f"{round(m[10])}/{round(m[9])}"
        if 11 in m:
            d["Heart rate"] = round(m[11])
    return out


UNITS = {"Sleep": "h", "HRV": "ms", "Resting heart rate": "bpm", "Heart rate": "bpm", "Weight": "kg",
         "Blood pressure": "mmHg", "Oxygen": "%", "Energy": "kcal", "Respiratory rate": "/min"}
KEYS = {"Sleep": "sleep", "HRV": "hrv", "Resting heart rate": "resting", "Heart rate": "heart", "Weight": "weight",
        "Oxygen": "oxygen", "Readiness": "readiness", "Sleep score": "sleepscore", "Steps": "steps", "Strain": "strain",
        "Energy": "energy", "Respiratory rate": "respiratory"}   # → Health's own numbers (health.py)


def weeks(days: dict) -> dict:
    """Days → weeks (Monday start): each number averaged, blood pressure from the last reading of the week."""
    by: dict = {}
    for d, vals in days.items():
        try:
            day = date.fromisoformat(d)
        except ValueError:
            continue
        wk = (day - timedelta(days=day.weekday())).isoformat()
        by.setdefault(wk, []).append((d, vals))
    out = {}
    for wk, rows in by.items():
        rows.sort()
        names = {n for _, v in rows for n in v}
        avg = {}
        for n in names:
            xs = [v[n] for _, v in rows if n in v]
            if isinstance(xs[-1], str):
                avg[n] = xs[-1]
            else:
                xs = [float(x) for x in xs if isinstance(x, (int, float))]
                if xs:
                    a = sum(xs) / len(xs)
                    avg[n] = round(a, 1) if a < 100 else round(a)
        out[wk] = {"last": rows[-1][0], "values": avg}
    return out


def sync(pid: str, days: int = 56) -> int:
    """Bring the last 8 weeks into Health: one record per week, updated in place. Returns how many weeks."""
    reader = {"whoop": _whoop, "oura": _oura, "withings": _withings}[pid]
    name = PROVIDERS[pid]["name"]
    s = _get(pid)
    try:
        data = reader(days)
    except WearableError as e:
        s = _get(pid)                                     # read again: the sync may have saved new tokens meanwhile
        s["error"] = str(e)
        _set(pid, s)
        raise
    from . import health
    health.save_wearable(name, {d: {KEYS[k]: v for k, v in vals.items() if k in KEYS and isinstance(v, (int, float))}
                                for d, vals in data.items()}, {KEYS[k]: UNITS.get(k, "") for k in KEYS})
    if pid == "oura":
        try:
            health.save_now(name, _oura_now())
        except Exception:
            pass
    have = {r["full_title"]: r["id"] for r in healthrecords.items() if r["source"] == name}
    n = 0
    for wk, w in sorted(weeks(data).items()):
        if not w["values"]:
            continue
        title = f"{name} · week of {wk}"
        vals = [{"name": k, "value": str(v), "unit": UNITS.get(k, "")} for k, v in w["values"].items()]
        text = f"{title}\n" + "\n".join(f"{v['name']}: {v['value']} {v['unit']}".strip() for v in vals)
        rid = have.get(title) or healthrecords.add_text(title, text, w["last"], name)["id"]
        healthrecords.save_reading(rid, title, w["last"], f"{name} weekly averages", vals, "vitals")
        n += 1
    s = _get(pid)
    s.update(synced=time.time(), error="")
    _set(pid, s)
    return n


def check(pid: str) -> dict:
    """Right after connecting: bring the numbers in and say what came (so you know it worked)."""
    from . import health
    sync(pid, 56)
    name = PROVIDERS[pid]["name"]
    snap = health.today_card().get("wear") or {}
    return {"name": name, "ok": bool(snap.get("values")), "values": snap.get("values", {}), "day": snap.get("day", "")}


def welcome(c: dict) -> str:
    """The message in Chat once it's connected: what came in, or what to do if nothing has yet."""
    v, n = c.get("values") or {}, c["name"]
    if not c.get("ok"):
        return (f"🎉 {n} is connected. Nothing has come in yet: open the {n} app on your phone so it syncs, and your "
                f"numbers show up in Health within a few minutes.")
    bits = []
    if v.get("sleep"):
        h = float(v["sleep"])
        bits.append(f"{int(h)}h {round((h % 1) * 60)}m of sleep" + (f" (score {round(v['sleepscore'])})" if v.get("sleepscore") else ""))
    if v.get("readiness") is not None:
        bits.append(f"{'recovery' if n == 'WHOOP' else 'readiness'} {round(v['readiness'])}")
    if v.get("hrv"):
        bits.append(f"HRV {round(v['hrv'])} ms")
    if v.get("resting"):
        bits.append(f"resting heart rate {round(v['resting'])}")
    return (f"🎉 {n} is connected. Last night: " + ", ".join(bits) + ". It's all in [Health](#/health) now, kept up to "
            "date all day.")


def sync_now() -> bool:
    """Bring every connected ring or band up to date right now. True when something is connected."""
    any_on = False
    for r in status():
        if r["connected"]:
            any_on = True
            if time.time() - (r.get("synced") or 0) < 240:      # just fetched: the cloud has nothing newer yet
                continue
            try:
                sync(r["id"], 3)
            except Exception:
                pass
    return any_on


def last_night_in() -> bool:
    """Has last night's sleep reached Yolkee (dated today, the day you woke up)?"""
    from datetime import date
    from . import health
    card = health.today_card().get("wear") or {}
    return (card.get("days") or {}).get("sleep") == date.today().isoformat()


async def loop() -> None:
    """While something is connected: every 2 minutes from 5 to 10 (when last night lands), 5 in the day, 30 at night. (The ring itself reaches
    the company's cloud through its own app, so this is as fresh as the cloud is.)"""
    import asyncio
    import logging
    from datetime import datetime as _dt
    log = logging.getLogger("yolkee.wearables")
    await asyncio.sleep(90)
    while True:
        for r in status():
            if r["connected"]:
                try:
                    await asyncio.to_thread(sync, r["id"], 3 if time.time() - (r["synced"] or 0) < 6 * 3600 else 56)
                except Exception as e:
                    log.info("wearable %s: %s", r["id"], e.__class__.__name__)
        h = _dt.now().hour                      # every 2 minutes when you wake (last night lands then), 5 in the day
        await asyncio.sleep(120 if 5 <= h < 10 else 300 if h < 23 else 1800)
