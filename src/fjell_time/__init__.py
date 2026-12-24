"""Bitemporal queries over complete snapshots in a trusted, scoped history."""

import re
from copy import deepcopy
from datetime import datetime
from typing import Any

from fjell_schema import Record, domain, identity, item, key, snapshot


class TimeError(ValueError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _check(ok: object, code: str) -> None:
    if not ok:
        raise TimeError(code)


def _stamp(t: Any) -> None:
    _check(
        isinstance(t, str)
        and re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T(?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]\.[0-9]{3}Z",
            t,
        ),
        "CLOCK",
    )
    try:
        datetime.fromisoformat(t)
    except ValueError:
        raise TimeError("CLOCK") from None


def _event(d: Record, x: Any) -> Record:
    _check(
        isinstance(x, dict) and x.keys() == {"effective", "until", "recorded", "record"},
        "EVENT",
    )
    start, end, known = x["effective"], x["until"], x["recorded"]
    _stamp(start)
    _stamp(known)
    if end is not None:
        _stamp(end)
        _check(start < end, "INTERVAL")
    row = item(d, x["record"])
    e = row["events"]
    _check(
        e["created"]["at"] <= e["updated"]["at"] <= known
        and e["deleted"]["at"] in (None, start),
        "CLOCK",
    )
    return {"record": row, "effective": start, "until": end, "recorded": known}


def _overlap(a: Record, b: Record) -> bool:
    return bool(
        (a["until"] is None or b["effective"] < a["until"])
        and (b["until"] is None or a["effective"] < b["until"])
    )


def history(d: Record, scope: str, raw: Any) -> Record:
    """Build an append-only history. Effective bounds are half open."""
    schema = domain(d)
    _check(isinstance(scope, str) and re.fullmatch(r"[A-Za-z0-9_.:/-]{1,128}", scope), "SCOPE")
    _check(isinstance(raw, list), "EVENT")
    changes = []
    at_time: dict[str, list[Record]] = {}
    last = ""
    for value in raw:
        e = _event(schema, value)
        _check(last <= e["recorded"], "ORDER")
        if last != e["recorded"]:
            at_time.clear()
        group = at_time.setdefault(identity(e["record"]["key"]), [])
        _check(not any(_overlap(prev, e) for prev in group), "AMBIGUOUS")
        group.append(e)
        changes.append(e)
        last = e["recorded"]
    return {
        "format": "fjell.history/1",
        "scope": scope,
        "domain": schema["name"],
        "version": schema["version"],
        "events": changes,
    }


def _checked(d: Record, h: Record, scope: str) -> Record:
    _check(
        isinstance(h, dict)
        and h.keys() == {"format", "domain", "version", "scope", "events"}
        and h["format"] == "fjell.history/1"
        and h["domain"] == d["name"]
        and type(h["version"]) is not bool
        and h["version"] == d["version"]
        and h["scope"] == scope,
        "SCOPE",
    )
    return history(d, scope, h["events"])


def append(d: Record, h: Record, scope: str, raw: Any) -> Record:
    """Replaying an identical change returns a detached, unchanged history."""
    log = _checked(d, h, scope)
    c = _event(d, raw)
    if c in log["events"]:
        return log
    return history(d, scope, [*log["events"], c])


def _select(d: Record, h: Record, scope: str, k: Record, known_at: str) -> list[Record]:
    _stamp(known_at)
    token = identity(key(d, k))
    return [
        e
        for e in _checked(d, h, scope)["events"]
        if e["recorded"] <= known_at and identity(e["record"]["key"]) == token
    ]


def _visible(e: Record, t: str) -> bool:
    return bool(e["effective"] <= t and (e["until"] is None or t < e["until"]))


def _winner(rows: list[Record], t: str) -> Record | None:
    return next((r for r in reversed(rows) if _visible(r, t)), None)


def _live(e: Record | None) -> Record | None:
    if e is None or e["record"]["events"]["deleted"]["at"] is not None:
        return None
    result: Record = deepcopy(e["record"])
    return result


def as_of(
    d: Record, h: Record, scope: str, k: Record, effective: str, known_at: str
) -> Record | None:
    _stamp(effective)
    return _live(_winner(_select(d, h, scope, k, known_at), effective))


def snapshot_at(
    d: Record, h: Record, scope: str, effective: str, known_at: str
) -> list[Record]:
    """The graph of all live records must be closed at both selected clocks."""
    _stamp(effective)
    _stamp(known_at)
    index: dict[str, Record] = {}
    for e in _checked(d, h, scope)["events"]:
        if e["recorded"] > known_at or not _visible(e, effective):
            continue
        row = e["record"]
        token = identity(row["key"])
        if row["events"]["deleted"]["at"] is None:
            index[token] = row
        else:
            index.pop(token, None)
    return snapshot(d, list(index.values()))


def timeline(
    d: Record, h: Record, scope: str, k: Record, start: str, until: str, known_at: str
) -> list[Record]:
    _stamp(start)
    _stamp(until)
    _check(start < until, "INTERVAL")
    rows = _select(d, h, scope, k, known_at)
    points = sorted(
        {start, until}
        | {t for r in rows for t in (r["effective"], r["until"]) if t and start < t < until}
    )
    out: list[Record] = []
    last = None
    for left, right in zip(points[:-1], points[1:], strict=True):
        c = _winner(rows, left)
        if out and c is last:
            out[-1]["until"] = right
            continue
        r = _live(c)
        out.append(
            {
                "from": left,
                "until": right,
                "status": "live" if r else "deleted" if c else "missing",
                "recorded": c["recorded"] if c else None,
                "record": r,
            }
        )
        last = c
    return out
