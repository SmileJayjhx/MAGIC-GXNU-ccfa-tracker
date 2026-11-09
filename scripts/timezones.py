"""Convert explicit source wall times to UTC; reject ambiguous local times."""
from datetime import datetime, timedelta, timezone
import re
from zoneinfo import ZoneInfo

SHANGHAI = ZoneInfo("Asia/Shanghai")
ALIASES = {"AOE": "UTC-12", "ANYWHERE ON EARTH": "UTC-12",
           "PT": "America/Los_Angeles", "ET": "America/New_York",
           "PST": "UTC-8", "PDT": "UTC-7", "EST": "UTC-5", "EDT": "UTC-4",
           "CET": "UTC+1", "CEST": "UTC+2", "JST": "UTC+9", "KST": "UTC+9"}


def resolve_zone(name):
    name = (name or "").strip()
    name = ALIASES.get(name.upper(), name)
    if name.upper() in {"UTC", "GMT", "Z"}:
        return timezone.utc
    match = re.fullmatch(r"(?:UTC|GMT)([+-])(\d{1,2})(?::?(\d{2}))?", name, re.I)
    if match:
        sign, hours, minutes = match.groups()
        hours, minutes = int(hours), int(minutes or 0)
        if hours > 14 or minutes > 59 or (hours == 14 and minutes):
            raise ValueError("Invalid UTC offset")
        delta = timedelta(hours=hours, minutes=minutes)
        return timezone(delta if sign == "+" else -delta)
    if "/" not in name:
        raise ValueError("Unknown or ambiguous timezone: " + name)
    return ZoneInfo(name)


def to_utc(raw, zone):
    if not raw or str(raw).strip().upper() in {"TBD", "TBA", "UNKNOWN"}:
        return None
    raw = str(raw).strip()
    if not re.search(r"\d{2}:\d{2}", raw):
        raise ValueError("A date without a published clock time needs an explicit policy")
    local = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if local.tzinfo is not None:
        return local.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    tz = resolve_zone(zone)
    first, second = local.replace(tzinfo=tz, fold=0), local.replace(tzinfo=tz, fold=1)
    valid = [v for v in (first, second) if v.astimezone(timezone.utc).astimezone(tz).replace(tzinfo=None) == local]
    if not valid:
        raise ValueError("Nonexistent local time during DST transition")
    if len({v.utcoffset() for v in valid}) > 1:
        raise ValueError("Ambiguous local time during DST transition; use explicit offset")
    return valid[0].astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def shanghai(utc):
    return datetime.fromisoformat(utc.replace("Z", "+00:00")).astimezone(SHANGHAI).isoformat(timespec="seconds") if utc else None


def milestone(kind, label, raw, zone, *, precision="second", evidence=None):
    utc = to_utc(raw, zone)
    return {"kind": kind, "label": label, "source_local": raw, "source_timezone": zone,
            "deadline_utc": utc, "shanghai": shanghai(utc), "precision": precision,
            "evidence": evidence}
