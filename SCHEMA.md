# Result receipt schema

Each run of `run_bench.py` or `run_token_scan_bench.py`, or `run_stream_validate_bench.py` writes `results/<workload>-<arch>-<YYYYMMDD>.json`.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Receipt schema version, currently 1 |
| `evidence` | string | `MEASURED` for results produced by this harness. `REPORTED` is reserved for externally sourced numbers and requires a source URL. |
| `workload` | string | Workload name |
| `parameters` | object | `bytes`, `rounds`, `runs`, `warmup` |
| `correctness.all_outputs_byte_identical` | boolean | True only if every implementation printed exactly the same output |
| `correctness.checksum`, `correctness.sink` | string | Shared checksum and sink values |
| `correctness.tokens`, `correctness.digest`, `correctness.sink` | string | Shared token count, FNV-1a 64 digest, and sink values (`token_scan_bench`) |
| `correctness.implementations_compared` | integer | Number of implementations compared (`token_scan_bench`) |
| `correctness.records`, `correctness.digest`, `correctness.sink` | string | Shared record count, FNV-1a 64 digest, and sink values (`stream_validate_bench`) |
| `correctness.outputs` | object | Output line per implementation |
| `timing_method` | string | What the timing includes and how runs are ordered |
| `results.<impl>.runs_ms` | array | Per-run wall-clock milliseconds |
| `results.<impl>.median_ms`, `min_ms`, `max_ms` | number | Summary statistics |
| `results.<impl>.mib_per_s_median` | number | `(bytes * rounds / 2^20) / median_seconds` |
| `results.<impl>.median_ratio_vs_c` | number | Median divided by the C median |
| `toolchains` | object | Blood, C compiler, Node.js (where used), and Python versions, build commands with placeholder paths, artifact SHA256 digests |
| `hardware` | object | CPU model, logical CPUs, memory in MiB, OS, architecture. Never a hostname. |
| `sources_sha256` | object | SHA256 of each workload source file, keyed by repository-relative path |
| `measured_at_utc` | string | UTC timestamp |
| `repro_command` | string | Command that reproduces the run |

## Rules

1. A receipt is valid only when `correctness.all_outputs_byte_identical` is true.
2. Receipts must not contain hostnames, usernames, or absolute machine paths.
3. `REPORTED` numbers must carry `source_url` and `read_at` and must not be mixed into `MEASURED` comparisons.
