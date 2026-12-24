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
