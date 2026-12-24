import json
from pathlib import Path

from fjell_schema import domain

from fjell_time import as_of, history


def load(n):
    return json.loads((Path(__file__).parents[1] / "fixtures" / (n + ".json")).read_text())


d = domain(load("ledger"))
x = load("history")
h = history(d, x["scope"], x["events"])
for case in x["queries"]:
    r = as_of(d, h, x["scope"], x["key"], case["effective"], case["knownAt"])
    print(case["effective"], case["knownAt"], r and r["amountMinor"])
