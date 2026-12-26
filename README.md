# Append-Only Database Engine

An append-only data journal makes state changes easy to replay, but grows when keys are overwritten repeatedly. The project demonstrates why compaction needs an equivalence check.

[![Tests](https://github.com/Ykpern/append-only-database/actions/workflows/tests.yml/badge.svg)](https://github.com/Ykpern/append-only-database/actions/workflows/tests.yml)

## The replay invariant is more important than size

The database replays set/delete/get records against a local journal. The independent compactor keeps only the final live key-values, writes a compact sequence of put records and replays that sequence to verify equivalent final state.

Compacting a history intentionally loses earlier values and deletions. Verify the live state after replay before replacing a journal; crash recovery and concurrent writers would require additional durability machinery.

### Journal replay and compaction

The independent compactor retains the final live state rather than the complete operation history and verifies that replaying the new snapshot recreates that state.

```mermaid
flowchart TD
    A["Ordered key-value operations"] --> B{"Next operation?"}
    B -->|Yes| C{"Operation type"}
    C -->|Put| D["Set or overwrite key"]
    C -->|Delete| E["Remove key"]
    C -->|Get| F["Record read result"]
    D --> B
    E --> B
    F --> B
    B -->|No| G["Snapshot final live key-value state"]
    G --> H["Create one put record per live key"]
    H --> I["Replay compacted snapshot"]
    I --> J{"Rebuilt state equals final state?"}
    J -->|Yes| K["Mark equivalent"]
    J -->|No| L["Mark not equivalent"]
    K --> M["Write-count and compaction report"]
    L --> M
```

### Source paths

| Module | Responsibility | Code entry points |
| --- | --- | --- |
| [`log_database.py`](log_database.py) | Replay append-only events | `Database` |
| [`database_replay.py`](database_replay.py) | Database state and journal report (scenario orchestration) | `base_run`, `run` |
| [`log_compaction.py`](log_compaction.py) | Compact and verify snapshot | `replay`, `analyze` |

## Five operations, one live key

The journal writes `a` twice, writes and removes `b`, then reads `a`. The final state is only `a: 2`. Compaction emits one live write and verifies that replay reconstructs that state.

`operations` contains `put`, `delete` and `get` actions keyed by name, with values on put operations.

Input from [`examples/scenario.json`](examples/scenario.json):

```json
{
  "operations": [
    {
      "type": "put",
      "key": "a",
      "value": 1
    },
    {
      "type": "put",
      "key": "a",
      "value": 2
    },
    {
      "type": "put",
      "key": "b",
      "value": 3
    },
    {
      "type": "delete",
      "key": "b"
    },
    {
      "type": "get",
      "key": "a"
    }
  ]
}
```

| Measurement | Result | Report field |
| --- | --- | --- |
| Reconstructed current state | `{"a": 2}` | `state` |
| Number of retained write records | `1` | `engineering_analysis.compacted_writes` |
| Replay equivalence | `true` | `engineering_analysis.equivalent` |

## Reproduce the simulation

**Runtime:** Python 3.12; no external Python packages required.

```sh
git clone https://github.com/Ykpern/append-only-database.git
cd append-only-database
python report_cli.py --input examples/scenario.json --output report.json
```

The report prints to stdout; `--output` also saves JSON.

## Explore a different input

Write a key twice, delete another, and verify that compaction retains only the live final value.

## Model assumptions and limits

This is not a transactional storage engine or crash-recovery guarantee; no indexes or concurrent process coordination are provided.

## Algorithm verification

[`test_log_compaction.py`](test_log_compaction.py) checks the sample invariants, including:

```python
self.assertTrue(report['equivalent'])
self.assertEqual(report['compacted_writes'], 1)
```

Commands in [GitHub Actions](.github/workflows/tests.yml):

```sh
python test_log_database.py
python test_database_replay.py
python test_server.py
python test_log_compaction.py
python test_client.py
python test_batch_runner.py
```

<details>
<summary>Interactive replay — optional local interfaces</summary>

[`server.py`](server.py) and [`dashboard/`](dashboard/) provide the local editor:

```sh
python server.py --port 8000
```

Open <http://127.0.0.1:8000>; edit, run and export JSON.

In another terminal, run the [client](client.py) or [batch runner](batch_runner.py):

```sh
python client.py --port 8000 --input examples/scenario.json --output report.json
python batch_runner.py examples/batch.json --workers 2
```

- Read: `GET /api/info`, `GET /api/scenario`
- Execute: `POST /api/run`, `POST /api/batch` (body: `{"items": [...], "workers": 2}`)
- Batch: ID + scenario per entry; 16 items, 4 workers maximum. Ordered results, isolated failures, successful-input SHA-256 fingerprints.

Raw HTTP request in PowerShell:

```powershell
curl.exe -s -H "Content-Type: application/json" --data-binary "@examples/scenario.json" http://127.0.0.1:8000/api/run
```

These interfaces bind to loopback for local experimentation.

</details>
