# Contributing to Blood Bench

Thank you for helping build a clean, neutral, open-source ecosystem for Blood.

The organization-wide rules for branches, repository names, topics, labels, releases, licensing, security hygiene, and benchmark evidence are in [ORG-RULES.md](https://github.com/build-on-blood/.github/blob/main/ORG-RULES.md). The organization-wide contributor path is in the [.github CONTRIBUTING](https://github.com/build-on-blood/.github/blob/main/CONTRIBUTING.md). If this file and those ever disagree, `ORG-RULES.md` wins.

## Before you start

1. Read the [Code of Conduct](https://github.com/build-on-blood/.github/blob/main/CODE_OF_CONDUCT.md).
2. For anything larger than a small fix, open an issue or Discussion first so maintainers can confirm the approach.
3. Look for issues labeled `good first issue` or `help wanted`.

## Local setup

Requires Blood `0.0.22`, Clang, and Python 3.10+ (the version this repository's measured results are recorded against; see the README's Run section). `token_scan_bench` also requires Node.js. Blood is resolved from `BLOOD_BIN`, then `blood` on `PATH`, then `~/.blood/toolchains/v0.0.22/blood`.

Run a workload from the repository root:

```sh
python3 run_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2
python3 run_token_scan_bench.py --bytes 1048576 --rounds 16 --runs 9 --warmup 2
python3 run_stream_validate_bench.py --bytes 4194304 --rounds 4 --runs 9 --warmup 2
```

The harness builds Blood and C from source into a temporary directory, runs every implementation of the selected workload with the same arguments, checks that outputs are byte-identical, times repeated interleaved runs, and writes a JSON receipt to `results/`.

## Benchmark evidence rules

- Correctness comes first: every implementation of a workload must print byte-identical output before any timing is reported. A timing without the byte-identical check is not a result.
- Results are labeled **MEASURED** and record hardware, toolchain versions, and the reproduction command. See [SCHEMA.md](SCHEMA.md) for the receipt format.
- Numbers describe one workload on one machine. Do not present them as a general language ranking, and do not edit measured numbers or version pins without a fresh measured run to cite.

## Workflow

1. Fork the repository and create a branch from `main`:
   ```sh
   git switch -c feat/short-description
   ```
2. Make your change. Keep it focused on one thing.
3. Run the workload(s) you touched and paste the receipt summary into the pull request.
4. Open a pull request against `main`. Say what changed, how you verified it, and which Blood version you used.

— BoB Maintainers
