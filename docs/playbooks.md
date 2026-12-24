# Fjell Time playbook · Python

1. Freeze the effective clock on November 4 and move the knowledge clock across
   November 5 at 12:00 UTC. Expect −1250 before and −1150 at the boundary.
2. Verify November 8 returns −900. Confirm a deleted interval discloses no
   record. Distinguish deletion from a gap with `timeline`.
3. Replay the original observation after the correction. The event count must
   stay fixed. Reject overlapping intervals at the same recording time.
4. Remove a merchant in a disposable history and check that a historical
   graph cannot silently resolve against a present-day lookup.

## Verify in a clean checkout

```sh
python -m pip install -e ".[dev]"
ruff check src tests && ruff format --check src tests
mypy src && python -m pytest && python examples/demo.py && python -m build
```

Record the revision and versions used. Keep real customer records and connection
strings out of reports. When the expected behavior changes, add a small failing
fixture to [Conformance](https://github.com/fjellgrunn/conformance) and name the affected guarantee.
