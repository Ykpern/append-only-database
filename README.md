# Append-Only Database Engine

[![Tests](https://github.com/Ykpern/append-only-database/actions/workflows/tests.yml/badge.svg)](https://github.com/Ykpern/append-only-database/actions/workflows/tests.yml)

An append-only data journal makes state changes easy to replay, but grows when keys are overwritten repeatedly. The project demonstrates why compaction needs an equivalence check.

## How it works

The database replays set/delete/get records against a local journal. The independent compactor keeps only the final live key-values, writes a compact sequence of put records and replays that sequence to verify equivalent final state.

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

## Getting started

**Requirements:** Python 3.12 (CI version). The repository has no third-party package installation step.

```sh
git clone https://github.com/Ykpern/append-only-database.git
cd append-only-database
```

Run the complete example without starting a server:

```sh
python report_cli.py --input examples/scenario.json --output report.json
```

For the interactive workbench, start the local service:

```sh
python server.py --port 8000
```

Visit <http://127.0.0.1:8000>. The page loads a sample scenario, lets you edit its JSON, sends it to the local workflow and displays the returned report. Use the export feature to save a JSON result.

## Input and sample results

`operations` contains `put`, `delete` and `get` actions keyed by name, with values on put operations.

| Field | Shape in the fixture |
| --- | --- |
| `operations` | array (5 items; object) |

The shipped input in `examples/scenario.json` is reproduced below.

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

### What to look for in the report

The values below come from an actual local run of the shipped fixture. Arrays and long objects are summarized where necessary; the full command output contains every field. Timings, random IDs or platform-dependent measurements can vary.

| Result field | Meaning | Sample result |
| --- | --- | --- |
| `state` | Reconstructed current state | `{"a": 2}` |
| `engineering_analysis.compacted_writes` | Number of retained write records | `1` |
| `engineering_analysis.equivalent` | Replay equivalence | `true` |

The `engineering_analysis` section comes from `log_compaction.py`. It uses the assumptions described in the implementation notes above.

### Experiment

Write a key twice, delete another, and verify that compaction retains only the live final value.

## Repository map

| File or directory | Responsibility |
| --- | --- |
| [`log_database.py`](log_database.py) | Replay append-only events. |
| [`database_replay.py`](database_replay.py) | Parse the current scenario and assemble the primary and independent reports. |
| [`log_compaction.py`](log_compaction.py) | Compact and verify snapshot. |
| [`examples/scenario.json`](examples/scenario.json) | Reproducible input used by the report and tests. |
| `report_cli.py` | Offline JSON entry point, validation and optional atomic report output. |
| `server.py` | Loopback HTTP API and static workbench assets. |
| `client.py` | Local HTTP client with JSON responses and structured errors. |
| `batch_runner.py` / `examples/batch.json` | Bounded concurrent execution and its runnable input. |
| `dashboard/` | HTML, CSS and JavaScript for the scenario editor and report view. |
| `test_*` | Standalone core tests plus scenario, analysis and integration verification. |
| `.github/workflows/tests.yml` | CI commands for the repository. |

## Local API and batch execution

The service listens on loopback; it is for development rather than public deployment. While the server is running, the Python client can execute the same scenario through HTTP:

```sh
python client.py --port 8000 --input examples/scenario.json --output report.json
```

| Method | Endpoint | Behavior |
| --- | --- | --- |
| `GET` | `/api/info` | Project title and request-size metadata. |
| `GET` | `/api/scenario` | Complete sample scenario. |
| `POST` | `/api/run` | Accept one JSON scenario and return its report. |
| `POST` | `/api/batch` | Accept `{ "items": [...], "workers": 2 }` and return ordered per-scenario results. |

Example of an equivalent request in PowerShell (with the server running):

```powershell
curl.exe -s -H "Content-Type: application/json" --data-binary "@examples/scenario.json" http://127.0.0.1:8000/api/run
```

Run several scenarios locally without HTTP:

```sh
python batch_runner.py examples/batch.json --workers 2
```

Each batch entry includes a unique ID and a scenario object. The batch runner accepts up to sixteen scenarios and four workers, preserves input order, isolates invalid entries and includes a SHA-256 fingerprint of each successful input. No report is written unless an output path is explicitly requested.

## Tests

The scenario and `log_compaction.py` tests check sample-specific behavior, the merged report and preservation of the input. Server and client tests make real loopback HTTP requests; the batch tests cover bounded execution, order and failure isolation.

A regression check from [`test_log_compaction.py`](test_log_compaction.py) pins the following sample expectations (excerpt):

```python
self.assertTrue(report['equivalent'])
self.assertEqual(report['compacted_writes'], 1)
```

Run the same standalone test scripts configured in GitHub Actions:

```sh
python test_log_database.py
python test_database_replay.py
python test_server.py
python test_log_compaction.py
python test_client.py
python test_batch_runner.py
```

## Scope and trade-offs

This is not a transactional storage engine or crash-recovery guarantee; no indexes or concurrent process coordination are provided.
