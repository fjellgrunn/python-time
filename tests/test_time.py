import json
from pathlib import Path

import pytest
from fjell_schema import Invalid, domain

from fjell_time import TimeError, append, as_of, history, snapshot_at, timeline


def load(n):
    return json.loads((Path(__file__).parents[1] / "fixtures" / (n + ".json")).read_text())


d = domain(load("ledger"))
x = load("history")
scope, k, events = x["scope"], x["key"], x["events"]
h = history(d, scope, events)


@pytest.mark.parametrize("case", x["queries"])
def test_at(case):
    r = as_of(d, h, scope, k, case["effective"], case["knownAt"])
    assert (r and r["amountMinor"]) == case["amountMinor"]


def test_segments():
    segments = timeline(
        d,
        h,
        scope,
        k,
        "2026-11-01T00:00:00.000Z",
        "2026-11-12T00:00:00.000Z",
        "2026-11-07T00:00:00.000Z",
    )
    assert [(r["status"], r["record"] and r["record"]["amountMinor"]) for r in segments] == [
        ("missing", None),
        ("live", -1150),
        ("live", -900),
        ("deleted", None),
    ]
    assert segments[1]["recorded"] == events[6]["recorded"]
    assert len(snapshot_at(d, h, scope, events[7]["effective"], events[7]["recorded"])) == 4
    segments[1]["record"]["amountMinor"] = 0
    assert h["events"][6]["record"]["amountMinor"] == -1150


def test_replay_and_closed_graph():
    assert append(d, h, scope, events[2]) == h
    assert append(d, history(d, scope, events[:-1]), scope, events[-1]) == h
    for code, rows in [
        ("ORDER", events[::-1]),
        ("AMBIGUOUS", [events[2], events[2]]),
        ("INTERVAL", [events[0] | {"until": events[0]["effective"]}]),
        ("CLOCK", [events[7] | {"effective": events[0]["effective"]}]),
    ]:
        with pytest.raises(TimeError, match=code):
            history(d, scope, rows)
    with pytest.raises(TimeError, match="SCOPE"):
        as_of(d, h, "other", k, events[0]["effective"], events[0]["recorded"])
    with pytest.raises(Invalid):
        snapshot_at(
            d,
            history(d, scope, [events[2]]),
            scope,
            events[0]["effective"],
            events[0]["recorded"],
        )
    for bad in ["2026-02-29T00:00:00.000Z", "2026-11-02T00:00:00Z", "2026-11-02T24:00:00.000Z"]:
        with pytest.raises(TimeError, match="CLOCK"):
            as_of(d, h, scope, k, bad, events[0]["recorded"])


def test_finite_correction():
    short = history(d, scope, [events[2], events[6]])
    assert (
        as_of(d, short, scope, k, events[6]["until"], events[6]["recorded"])["amountMinor"]
        == -1250
    )
    adjacent = [
        events[2] | {"until": events[5]["effective"]},
        events[2] | {"effective": events[5]["effective"]},
    ]
    assert len(history(d, scope, adjacent)["events"]) == 2


@pytest.mark.parametrize("field", ["effective", "until", "recorded"])
def test_midnight_spelling_in_event(field):
    with pytest.raises(TimeError, match="CLOCK"):
        history(d, scope, [events[0] | {field: "2026-11-02T24:00:00.000Z"}])


def test_bounded_corrections_and_reversed_intervals():
    def stamp(n):
        return f"2027-01-{n:02d}T00:00:00.000Z"

    def fact(first, end, known, amount):
        return {
            "record": events[2]["record"] | {"amountMinor": amount},
            "effective": stamp(first),
            "until": stamp(end) if end else None,
            "recorded": stamp(known),
        }

    records = [
        fact(8, None, 1, 80),
        fact(2, 8, 1, 20.0),
        fact(3, 9, 2, 30),
        fact(5, 6, 3, 50),
        fact(1, 12, 11, 110),
    ]
    log = history(d, scope, records)
    assert type(log["events"][1]["record"]["amountMinor"]) is int
    cuts = timeline(d, log, scope, k, stamp(1), stamp(11), stamp(10))
    assert [
        (c["from"][8:10], c["record"]["amountMinor"] if c["record"] else None) for c in cuts
    ] == [("01", None), ("02", 20), ("03", 30), ("05", 50), ("06", 30), ("09", 80)]
    for c in cuts:
        assert as_of(d, log, scope, k, c["from"], stamp(10)) == c["record"]
    assert len(timeline(d, log, scope, k, stamp(2), stamp(10), stamp(11))) == 1
    with pytest.raises(TimeError, match="AMBIGUOUS"):
        history(d, scope, [*records[:2], fact(7, 10, 1, 70)])
