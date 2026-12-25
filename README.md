# Blood Bench

> A reproducible, hardware-tagged benchmark harness for the [Blood programming language](https://github.com/anomalyco/blood).

Maintained by [Build on Blood (BoB)](https://github.com/build-on-blood). **Blood in, Blood out.**

Correctness comes first: every implementation of a workload must print byte-identical output before any timing is reported. Results are labeled **MEASURED** and record hardware, toolchain versions, and the reproduction command. See [SCHEMA.md](SCHEMA.md) for the receipt format and the organization evidence rules in [ORG-RULES.md](https://github.com/build-on-blood/.github/blob/main/ORG-RULES.md).

## Workloads

| Workload | Implementations | What it computes |
| --- | --- | --- |
| [checksum_bench](workloads/checksum_bench/) | Blood 0.0.22 (`--release --opt 2`), C (Clang `-O2`), Python 3 | Fills N bytes from a 64-bit LCG, then computes FNV-1a 64 over those bytes for R rounds. |

## Run

Requires Blood `0.0.22`, Clang, and Python 3.10+. Blood is resolved from `BLOOD_BIN`, then `blood` on `PATH`, then `~/.blood/toolchains/v0.0.22/blood`.

```sh
python3 run_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2
```

The harness builds Blood and C from source into a temporary directory, runs all three implementations with the same arguments, checks that outputs are byte-identical, times repeated interleaved runs, and writes a JSON receipt to `results/`.

## Measured results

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

## License

[MIT](LICENSE)
