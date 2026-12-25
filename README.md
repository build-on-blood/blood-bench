# Blood Bench

> A reproducible, hardware-tagged benchmark harness for the [Blood programming language](https://github.com/anomalyco/blood).

Maintained by [Build on Blood (BoB)](https://github.com/build-on-blood). **Blood in, Blood out.**

Correctness comes first: every implementation of a workload must print byte-identical output before any timing is reported. Results are labeled **MEASURED** and record hardware, toolchain versions, and the reproduction command. See [SCHEMA.md](SCHEMA.md) for the receipt format and the organization evidence rules in [ORG-RULES.md](https://github.com/build-on-blood/.github/blob/main/ORG-RULES.md).

## Workloads

| Workload | Implementations | What it computes |
| --- | --- | --- |
| [checksum_bench](workloads/checksum_bench/) | Blood 0.0.22 (`--release --opt 2`), C (Clang `-O2`), Python 3 | Fills N bytes from a 64-bit LCG, then computes FNV-1a 64 over those bytes for R rounds. |
| [token_scan_bench](workloads/token_scan_bench/) | Blood 0.0.22 (`--release --opt 2`), C (Clang `-O2`), Node.js, Python 3 | Fills N bytes with structured token and delimiter bytes from a 64-bit LCG, then counts delimiter-separated tokens and computes an FNV-1a 64 digest for R rounds. |
| [stream_validate_bench](workloads/stream_validate_bench/) | Blood 0.0.22 (--release --opt 3), C (Clang -O2), Node.js, Python 3 | Generates a seeded mixed NDJSON and CSV stream, then validates JSON structure and CSV column/quote rules. |

## Run

Requires Blood `0.0.22`, Clang, and Python 3.10+. `token_scan_bench` also requires Node.js. Blood is resolved from `BLOOD_BIN`, then `blood` on `PATH`, then `~/.blood/toolchains/v0.0.22/blood`.

```sh
python3 run_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2
python3 run_token_scan_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2
python3 run_stream_validate_bench.py --bytes 4194304 --rounds 4 --runs 9 --warmup 2
```

The harness builds Blood and C from source into a temporary directory, runs every implementation of the selected workload with the same arguments, checks that outputs are byte-identical, times repeated interleaved runs, and writes a JSON receipt to `results/`.

## Measured results: checksum_bench

Evidence class: **MEASURED**. Receipt: [results/checksum_bench-x86_64-20261225.json](results/checksum_bench-x86_64-20261225.json).

- Parameters: `bytes=1048576`, `rounds=16`, `runs=9`, `warmup=2`
- Reproduction command: `python3 run_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2`
- Hardware: Intel(R) Xeon(R) Processor, 8 logical CPUs, 16002 MiB memory, Linux 6.12.115+ x86_64
- Toolchains: `blood 0.0.22 (#22a8a91f, store vintage #97d9c993)`, Debian clang version 19.1.7 (3+b1), Python 3.13.5
- Timing: wall clock per process, including process startup; implementations interleaved; median of 9 runs

Correctness: all three implementations printed the same line:

```text
checksum=8944424696091104219 bytes=1048576 rounds=16 sink=1641448291504777776
```

| Implementation | Median (ms) | Min (ms) | Max (ms) | MiB/s (median) | Median ratio vs C |
| --- | --- | --- | --- | --- | --- |
| Blood 0.0.22 (`--release --opt 2`) | 23.715 | 23.521 | 24.029 | 674.66 | 1.012 |
| C (Clang `-O2`) | 23.428 | 23.258 | 23.575 | 682.93 | 1.000 |
| Python 3.13.5 | 1501.574 | 1486.364 | 1600.766 | 10.66 | 64.093 |

These numbers describe one workload on one machine. They include process startup and are not a general language ranking.

## Measured results: token_scan_bench

Evidence class: **MEASURED**. Receipt: [results/token_scan_bench-x86_64-20261225.json](results/token_scan_bench-x86_64-20261225.json).

- Parameters: `bytes=1048576` (1 MiB generated payload), `rounds=16`, `runs=9`, `warmup=2`
- Reproduction command: `python3 run_token_scan_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2`
- Hardware: Intel(R) Xeon(R) Processor, 8 logical CPUs, 16002 MiB memory, Linux 6.12.115+ x86_64
- Toolchains: `blood 0.0.22 (#22a8a91f, store vintage #97d9c993)`, Debian clang version 19.1.7 (3+b1), Node.js v24.24.0, Python 3.13.5
- Timing: wall clock per process, including process startup; implementations interleaved; median of 9 runs

Correctness: all four implementations printed the same line:

```text
tokens=115043 digest=15217536190285936553 bytes=1048576 rounds=16 sink=519813594913604352
```

| Implementation | Median (ms) | Min (ms) | Max (ms) | MiB/s (median) | Median ratio vs C |
| --- | --- | --- | --- | --- | --- |
| Blood 0.0.22 (`--release --opt 2`) | 33.059 | 32.667 | 35.208 | 483.98 | 0.645 |
| C (Clang `-O2`) | 51.220 | 50.048 | 53.075 | 312.38 | 1.000 |
| Node.js v24.24.0 | 1124.425 | 1084.572 | 1143.290 | 14.23 | 21.953 |
| Python 3.13.5 | 2161.533 | 2126.908 | 2212.692 | 7.40 | 42.201 |

On this workload Blood's median was lower than Clang `-O2` C (ratio 0.645). The C source is a straightforward port with a separate delimiter helper and was not hand-tuned, so this is a result for these two source files on this machine, not a general claim that Blood is faster than C. These numbers describe one workload on one machine. They include process startup and are not a general language ranking.


## Measured results: stream_validate_bench

Evidence class: **MEASURED**. Receipt: [results/stream_validate_bench-x86_64-20261225.json](results/stream_validate_bench-x86_64-20261225.json).

- Parameters: `bytes=4194304`, `rounds=4`, `runs=9`, `warmup=2`
- Reproduction command: `python3 run_stream_validate_bench.py --bytes 4194304 --rounds 4 --runs 9 --warmup 2`
- Hardware: Intel(R) Xeon(R) Processor, 8 logical CPUs, 16002 MiB memory, Linux 6.12.115+ x86_64
- Toolchains: `blood 0.0.22 (#22a8a91f, store vintage #97d9c993)`, Debian clang version 19.1.7 (3+b1), Node.js v24.24.0, Python 3.13.5
- Timing: wall clock per process, including process startup; implementations interleaved; median of 9 runs

Correctness: all four implementations printed the same line:

```text
stream_validate records=123372 valid_json=61717 bad_json=15427 valid_csv=30685 bad_csv=15543 bytes=4194332 digest=6495373632529972942 sink=16004892999709933928
```

| Implementation | Median (ms) | Min (ms) | Max (ms) | MiB/s (median) | Median ratio vs C |
| --- | --- | --- | --- | --- | --- |
| Blood 0.0.22 (`--release --opt 3`) | 61.467 | 60.162 | 70.303 | 260.30 | 0.890 |
| C (Clang `-O2`, straightforward port) | 69.073 | 66.987 | 85.209 | 231.64 | 1.000 |
| Node.js v24.24.0 | 704.287 | 690.386 | 753.588 | 22.72 | 10.196 |
| Python 3.13.5 | 4501.620 | 4426.721 | 4683.595 | 3.55 | 65.172 |

The C source is a straightforward port and was not hand-tuned, so this is a result for these source files on this machine, not a general claim that Blood is faster than C. These numbers describe one workload on one machine. They include process startup and are not a general language ranking.

## License

[MIT](LICENSE)
