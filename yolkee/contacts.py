"""Your own card from Apple Contacts ("My Card"): addresses, phones and emails, so you don't retype them.
Read on the Mac with Apple's Contacts framework (the "Contacts" switch in Privacy & Security); the scripting
bridge is only a fallback for Macs without it."""
from __future__ import annotations

import json
import re
import subprocess

JXA = r"""
const C = Application("Contacts");
const me = C.myCard();
function lab(x){ try { return String(x.label() || ""); } catch(e) { return ""; } }
function val(f){ try { const v = f(); return v ? String(v) : ""; } catch(e) { return ""; } }
const out = {name: val(() => me.name()), phones: [], emails: [], addresses: []};
try { me.phones().forEach(p => out.phones.push({label: lab(p), value: val(() => p.value())})); } catch(e) {}
try { me.emails().forEach(p => out.emails.push({label: lab(p), value: val(() => p.value())})); } catch(e) {}
try { me.addresses().forEach(a => out.addresses.push({label: lab(a), street: val(() => a.street()), city: val(() => a.city()),
      state: val(() => a.state()), zip: val(() => a.zip()), country: val(() => a.country()),
      code: val(() => a.countryCode())})); } catch(e) {}
JSON.stringify(out);
"""


class ContactsError(RuntimeError):
    pass


def _label(raw: str) -> str:
    l = re.sub(r"[_$!<>]", "", raw or "").strip().lower()
    return {"home": "Home", "work": "Work"}.get(l, "Other")


US_STATES = {"alabama": "AL", "alaska": "AK", "arizona": "AZ", "arkansas": "AR", "california": "CA", "colorado": "CO",
             "connecticut": "CT", "delaware": "DE", "florida": "FL", "georgia": "GA", "hawaii": "HI", "idaho": "ID",
             "illinois": "IL", "indiana": "IN", "iowa": "IA", "kansas": "KS", "kentucky": "KY", "louisiana": "LA",
             "maine": "ME", "maryland": "MD", "massachusetts": "MA", "michigan": "MI", "minnesota": "MN",
             "mississippi": "MS", "missouri": "MO", "montana": "MT", "nebraska": "NE", "nevada": "NV",
             "new hampshire": "NH", "new jersey": "NJ", "new mexico": "NM", "new york": "NY", "north carolina": "NC",
             "north dakota": "ND", "ohio": "OH", "oklahoma": "OK", "oregon": "OR", "pennsylvania": "PA",
             "rhode island": "RI", "south carolina": "SC", "south dakota": "SD", "tennessee": "TN", "texas": "TX",
             "utah": "UT", "vermont": "VT", "virginia": "VA", "washington": "WA", "west virginia": "WV",
             "wisconsin": "WI", "wyoming": "WY", "district of columbia": "DC"}
HOME_COUNTRY = {"us", "usa", "united states", "united states of america", ""}


def one_line(a: dict) -> str:
    """Tidy, delivery-ready: '1 Main St, Apt 4, Springfield, IL 62701' (country only when it isn't the US)."""
    clean = lambda v: " ".join(str(v or "").split()).strip(" ,")
    street = ", ".join(clean(x) for x in (a.get("street") or "").replace("\r", "\n").splitlines() if clean(x))
    city, state, zip_ = clean(a.get("city")), clean(a.get("state")), clean(a.get("zip"))
    country = clean(a.get("country"))
    us = (a.get("code") or "").lower() == "us" or country.lower() in HOME_COUNTRY
    if us:
        state = US_STATES.get(state.lower(), state.upper() if len(state) == 2 else state)
    tail = " ".join(x for x in (state, zip_) if x)
    parts = [street, city, tail] if us else [street, city, tail, country]
    return ", ".join(p for p in parts if p)


def normal_phone(v: str) -> str:
    v = v.strip()
    d = re.sub(r"\D", "", v)
    if v.startswith("+"):
        return "+" + d
    if len(d) == 10:
        return "+1" + d
    if len(d) == 11 and d.startswith("1") and d[1] in "23456789" and not re.match(r"1[3-9]\d{9}$", d):
        return "+" + d
    if re.match(r"1[3-9]\d{9}$", d):                     # mainland China mobile
        return "+86" + d
    return "+" + d


def _cn():
    try:
        import Contacts  # noqa: F401
        return Contacts
    except Exception:
        return None


def allowed() -> bool | None:
    """Live answer from macOS (no cached flag). None when it can't be checked here."""
    C = _cn()
    if C is None:
        return None
    return int(C.CNContactStore.authorizationStatusForEntityType_(0)) in (3, 4)   # authorized / limited


def ask() -> bool:
    """Shows macOS's Contacts prompt the first time; afterwards it just reports the current answer."""
    C = _cn()
    if C is None:
        return False
    if allowed():
        return True
    import threading
    done, out = threading.Event(), {}

    def cb(granted, err):
        out["ok"] = bool(granted)
        done.set()
    C.CNContactStore.alloc().init().requestAccessForEntityType_completionHandler_(0, cb)
    done.wait(60)
    return bool(out.get("ok")) or bool(allowed())


def _native() -> dict | None:
    C = _cn()
    if C is None:
        return None
    if not allowed() and not ask():
        raise ContactsError("Yolkee isn't allowed to read Contacts yet. On your Mac: System Settings → Privacy & "
                            "Security → Contacts → turn on Yolkee.")
    keys = [C.CNContactGivenNameKey, C.CNContactFamilyNameKey, C.CNContactPhoneNumbersKey,
            C.CNContactEmailAddressesKey, C.CNContactPostalAddressesKey]
    store = C.CNContactStore.alloc().init()
    try:
        me, err = store.unifiedMeContactWithKeysToFetch_error_(keys, None)
    except Exception:
        me, err = None, True
    if me is None:
        raise ContactsError("Your Mac doesn't have a \"My Card\" in Contacts yet. In Contacts, select your own card "
                            "and choose Card → Make This My Card.")
    lab = lambda x: str(x.label() or "")
    out = {"name": " ".join(str(v) for v in (me.givenName(), me.familyName()) if v), "phones": [], "emails": [],
           "addresses": []}
    for p in me.phoneNumbers() or []:
        out["phones"].append({"label": lab(p), "value": str(p.value().stringValue())})
    for e in me.emailAddresses() or []:
        out["emails"].append({"label": lab(e), "value": str(e.value())})
    for a in me.postalAddresses() or []:
        v = a.value()
        out["addresses"].append({"label": lab(a), "street": str(v.street() or ""), "city": str(v.city() or ""),
                                 "state": str(v.state() or ""), "zip": str(v.postalCode() or ""),
                                 "country": str(v.country() or ""), "code": str(v.ISOCountryCode() or "")})
    return out


def _scripted() -> dict:
    try:
        p = subprocess.run(["osascript", "-l", "JavaScript", "-e", JXA], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ContactsError("Couldn't open Contacts on your Mac.") from e
    if p.returncode != 0:
        err = p.stderr
        if "-1743" in err or "Not authorized" in err:
            raise ContactsError("Yolkee isn't allowed to read Contacts yet. On your Mac, allow it in System Settings → "
                                "Privacy & Security → Automation → Contacts, then try again.")
        if "myCard" in err or "Can't get" in err or "-1728" in err:
            raise ContactsError("Your Mac doesn't have a \"My Card\" in Contacts yet. In Contacts, select your own card "
                                "and choose Card → Make This My Card.")
        raise ContactsError("Couldn't read your card from Contacts.")
    return json.loads(p.stdout.strip() or "{}")


def my_card() -> dict:
    data = _native()
    if data is None:
        data = _scripted()
    from . import addresses as A
    rows = []
    for a in data.get("addresses", []):
        f = A.from_contact(a)
        if A.one_line(f):
            rows.append({"label": _label(a.get("label")), "fields": f, "address": A.one_line(f)})
    data["addresses"] = rows
    seen = set()
    addrs = []
    for a in data["addresses"]:                     # one per label, no duplicates
        if a["address"].lower() in seen:
            continue
        seen.add(a["address"].lower())
        addrs.append(a)
    data["addresses"] = addrs
    phones, emails = [], []
    for x in data.get("phones", []):
        n = normal_phone(x.get("value", ""))
        if len(n) > 8 and n not in [p["value"] for p in phones]:
            phones.append({"label": _label(x.get("label")), "value": n})
    for x in data.get("emails", []):
        e = x.get("value", "").strip().lower()
        if "@" in e and e not in [p["value"] for p in emails]:
            emails.append({"label": _label(x.get("label")), "value": e})
    data["phones"], data["emails"] = phones, emails
    return data


# ---------------------------------------------------------------------------------------- everyone (for People)
# Relations as they're labelled on your own card ("Mother: Jane Doe") → how People groups them.
REL_WORD = {"mother": "family", "father": "family", "parent": "family", "brother": "family", "sister": "family",
            "sibling": "family", "child": "family", "son": "family", "daughter": "family", "grandmother": "family",
            "grandfather": "family", "aunt": "family", "uncle": "family", "cousin": "family",
            "spouse": "partner", "partner": "partner", "husband": "partner", "wife": "partner",
            "girlfriend": "partner", "boyfriend": "partner", "friend": "friend"}


def _rel(label: str) -> str:
    l = re.sub(r"[_$!<>]", "", label or "").strip().lower()
    return REL_WORD.get(l, "")


def everyone() -> dict:
    """Read live from Apple Contacts (synced with your iPhone through iCloud): names, phones, emails, birthdays,
    company, and who your own card says is family or a partner. Nothing here is stored; People keeps only what it
    needs (name, birthday, relation) for the people in your life."""
    C = _cn()
    if C is None or not allowed():
        return {"people": [], "relations": {}}
    keys = [C.CNContactIdentifierKey, C.CNContactGivenNameKey, C.CNContactFamilyNameKey, C.CNContactNicknameKey,
            C.CNContactPhoneNumbersKey, C.CNContactEmailAddressesKey, C.CNContactBirthdayKey,
            C.CNContactOrganizationNameKey, C.CNContactImageDataAvailableKey, C.CNContactRelationsKey]
    store = C.CNContactStore.alloc().init()
    out = []

    def each(c, stop):
        name = " ".join(str(v) for v in (c.givenName(), c.familyName()) if v) or str(c.nickname() or "")
        if not name:
            return
        bd = ""
        b = c.birthday()
        if b is not None and 1 <= int(b.month()) <= 12 and 1 <= int(b.day()) <= 31:
            bd = f"{int(b.month()):02d}-{int(b.day()):02d}"
        out.append({"id": str(c.identifier()), "name": name, "company": str(c.organizationName() or ""),
                    "phones": [normal_phone(str(p.value().stringValue())) for p in (c.phoneNumbers() or [])],
                    "emails": [str(e.value()).strip().lower() for e in (c.emailAddresses() or [])],
                    "birthday": bd, "photo": bool(c.imageDataAvailable())})
    try:
        req = C.CNContactFetchRequest.alloc().initWithKeysToFetch_(keys)
        store.enumerateContactsWithFetchRequest_error_usingBlock_(req, None, each)
    except Exception:
        return {"people": [], "relations": {}}
    rel = {}
    try:
        me, _ = store.unifiedMeContactWithKeysToFetch_error_(keys, None)
        for r in (me.contactRelations() or []) if me is not None else []:
            w = _rel(str(r.label() or ""))
            if w:
                rel[str(r.value().name()).strip().lower()] = w
    except Exception:
        pass
    return {"people": out, "relations": rel}


def photo(cid: str) -> bytes | None:
    """A contact's small picture, read live from Contacts for the People page (never saved)."""
    C = _cn()
    if C is None or not allowed() or not re.fullmatch(r"[\w:\-]{4,80}", cid or ""):
        return None
    try:
        store = C.CNContactStore.alloc().init()
        c, _ = store.unifiedContactWithIdentifier_keysToFetch_error_(cid, [C.CNContactThumbnailImageDataKey], None)
        d = c.thumbnailImageData() if c is not None else None
        return bytes(d) if d else None
    except Exception:
        return None
