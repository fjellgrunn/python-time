# fjell-time · Python

Append corrections to an Item history and reconstruct a record or snapshot at an effective date and a knowledge date.

[Source release 0.1.0](https://github.com/fjellgrunn/python-time/tree/483c52fea30b11ca0080333fd0f1841737fb1588) · [Tests](tests) · [Integration checks](docs/playbooks.md)

## Read a corrected value

Keep the effective date fixed and issue two reads with different knowledge dates. If a correction was recorded between them, the first read must still return the value known at the earlier time.

**Public API** · `history`, `append`, `as_of`, `snapshot_at`, `timeline`

## Install in an application

Use Python 3.11 or later with Git. Run this in a virtual environment.

```sh
python -m pip install 'fjell-time @ git+https://github.com/fjellgrunn/python-time@483c52fea30b11ca0080333fd0f1841737fb1588'
```

[API reference](https://getfjell.com/time.html?language=python) · [Diagram](https://getfjell.com/diagrams.html?language=python#flow-time) · [Dependencies](https://getfjell.com/architecture.html?language=python#part-time)

**Source release 0.1.0** · [Specification](https://github.com/fjellgrunn/specification) · [Conformance](https://github.com/fjellgrunn/conformance) · [Playbook](docs/playbooks.md) · [Agent guide](AGENTS.md) · [TypeScript](https://github.com/fjellgrunn/time) · [Rust](https://github.com/fjellgrunn/rust-time)

## Run locally

Python 3.11+ and pip in a fresh virtual environment. Git is required for pinned source dependencies. Run at the repository root.

```sh
python -m pip install -e ".[dev]"
ruff check src tests && ruff format --check src tests
mypy src && python -m pytest && python examples/demo.py && python -m build
```

```python
from fjell_time import history, as_of, snapshot_at
log = history(d, scope, events)
row = as_of(d, log, scope, key, effective, known_at)
graph = snapshot_at(d, log, scope, effective, known_at)
```
[Run all eight point queries](examples/demo.py).

## Effective time and knowledge time

A debit of −1250 minor units was effective on November 2. A correction to
−1150 was recorded on November 5 and applies back to the second. A scheduled
price of −900 starts November 8. Query the same entry at different clocks.

| Effective date | Knowledge date | Amount in minor units |
| --- | --- | --- |
| November 4 | November 4 | −1250 |
| November 4 | November 6 | −1150 |
| November 8 | November 4 | −900 |
| November 10 | November 6 | Deleted |

The knowledge clock is inclusive. A version is eligible when its `recorded`
time is at or before that clock and the effective clock is inside
`[effective, until)`. Null `until` is open-ended. The latest eligible recording
wins. A correction with an end time expires at that exact instant. Earlier
versions can then become visible again. Use full UTC millisecond timestamps
and the complete typed key, including the original parent locations.

## Write and read rules

Each event contains exactly `record` (a **full** Item), `effective`, `until`
and `recorded`. Creation ≤ update ≤ recording. A tombstone's deletion time
equals the beginning of its effective interval. A scope selects one trusted
namespace. An authority supplies knowledge timestamps and orders appends.
Identical retries to `append` are idempotent. Reject out-of-order recordings
and overlapping facts for the same key at one recording time. Adjacent
half-open intervals can share the same recording time.

Point queries return the living record or absence. `timeline` includes gaps,
tombstones and the recording instant for each winning interval. It omits
deleted payloads. To ask a historical graph question, materialize the closed
snapshot at **both** clocks and query that snapshot. If a live dependent
record would lose its owner or reference, the snapshot check fails explicitly.

The reference implementation revalidates a bounded history in memory.
Use a durable append log, a single authoritative ordering and a transaction
for concurrent writers. Authorization and retention govern all historical
reads. A tombstone is a logical event. Earlier sensitive data remains in
the underlying log. Establish a separate erasure policy before production.

The synthetic Cup and Ledger records are adapted from [example-team](https://github.com/fjellgrunn/example-team/tree/785acd728d555d5a5e91841f5bb22b3ba64e72cc/fixtures) under Apache-2.0.
