#!/usr/bin/env python3
"""blood-bench harness for workloads/stream_validate_bench (four runtimes).

Builds the Blood (blood 0.0.22, --release --opt 3) and C (clang -O2) implementations from
source, runs Blood, C, Node.js, and Python on identical arguments, requires every
implementation to print byte-identical output, then records wall-clock timings
(median / min / max over repeated runs) with hardware and toolchain metadata.

Usage:
  python3 run_stream_validate_bench.py [--bytes 1048576] [--rounds 16] [--runs 9] [--warmup 2]

Toolchain resolution for Blood: BLOOD_BIN, then `blood` on PATH, then
~/.blood/toolchains/v0.0.22/blood. Receipts never contain absolute host paths or hostnames.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "workloads" / "stream_validate_bench"
EXPECTED_BLOOD = "blood 0.0.22"


def resolve_blood() -> str:
    env = os.environ.get("BLOOD_BIN")
    if env and Path(env).is_file():
        return env
    found = shutil.which("blood")
    if found:
        return found
    home = Path.home() / ".blood" / "toolchains" / "v0.0.22" / "blood"
    if home.is_file():
        return str(home)
    raise SystemExit("blood compiler not found (set BLOOD_BIN)")


def out(cmd: list[str], cwd: Path | None = None) -> str:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    return (p.stdout + p.stderr).strip()


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8").splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or "unknown"


def mem_total_mib() -> int | None:
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            if line.startswith("MemTotal:"):
                return round(int(line.split()[1]) / 1024)
    except (OSError, ValueError):
        pass
    return None


def timed_run(cmd: list[str]) -> tuple[float, str]:
    t0 = time.perf_counter()
    p = subprocess.run(cmd, capture_output=True, text=True, check=False)
    dt = (time.perf_counter() - t0) * 1000.0
    if p.returncode != 0:
        raise SystemExit(f"run failed ({p.returncode}): {' '.join(Path(c).name for c in cmd)}\n{p.stderr}")
    return dt, p.stdout


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bytes", type=int, default=4194304)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--runs", type=int, default=9)
    ap.add_argument("--warmup", type=int, default=2)
    a = ap.parse_args()

    blood = resolve_blood()
    blood_version = out([blood, "--version"])
    if not blood_version.startswith(EXPECTED_BLOOD):
        raise SystemExit(f"unexpected Blood toolchain: {blood_version}")
    clang = shutil.which("clang")
    node = shutil.which("node")
    if not clang:
        raise SystemExit("clang not found")
    if not node:
        raise SystemExit("node not found")

    build_dir = Path(tempfile.mkdtemp(prefix="blood-bench-"))
    try:
        blood_bin = build_dir / "stream_validate_bench_blood"
        c_bin = build_dir / "stream_validate_bench_c"
        blood_cmd = ["blood", "build", "--db", "<fresh-temp-db>", "-o", "<tmp>/stream_validate_bench_blood", "--release", "--opt", "3"]
        b = subprocess.run([blood, "build", "--db", str(build_dir / "db"), "-o", str(blood_bin), "--release", "--opt", "3"],
                           cwd=WORK / "blood", capture_output=True, text=True, check=False)
        if b.returncode != 0:
            raise SystemExit(f"blood build failed: {b.stderr or b.stdout}")
        t = subprocess.run([blood, "test"], cwd=WORK / "blood", capture_output=True, text=True, check=False)
        test_line = [ln for ln in (t.stdout + t.stderr).splitlines() if "passed=" in ln]
        if t.returncode != 0:
            raise SystemExit(f"blood test failed: {t.stdout}{t.stderr}")
        c_cmd = ["clang", "-O2", "-std=c11", "-Wall", "-Wextra", "-o", "<tmp>/stream_validate_bench_c", "workloads/stream_validate_bench/c/stream_validate_bench.c"]
        c = subprocess.run([clang, "-O2", "-std=c11", "-Wall", "-Wextra", "-o", str(c_bin), str(WORK / "c" / "stream_validate_bench.c")],
                           capture_output=True, text=True, check=False)
        if c.returncode != 0:
            raise SystemExit(f"clang build failed: {c.stderr}")

        args = [str(a.bytes), str(a.rounds)]
        impls = {
            "blood": {"cmd": [str(blood_bin)] + args, "display": "./stream_validate_bench_blood <bytes> <rounds>"},
            "c-clang-O2": {"cmd": [str(c_bin)] + args, "display": "./stream_validate_bench_c <bytes> <rounds>"},
            "node": {"cmd": [node, str(WORK / "node" / "stream_validate_bench.js")] + args,
                     "display": "node workloads/stream_validate_bench/node/stream_validate_bench.js <bytes> <rounds>"},
            "python3": {"cmd": [sys.executable, str(WORK / "python" / "stream_validate_bench.py")] + args,
                        "display": "python3 workloads/stream_validate_bench/python/stream_validate_bench.py <bytes> <rounds>"},
        }

        outputs: dict[str, str] = {}
        timings: dict[str, list[float]] = {k: [] for k in impls}
        for _ in range(a.warmup):
            for k, v in impls.items():
                timed_run(v["cmd"])
        # Interleave implementations so slow drift affects all equally.
        for _ in range(a.runs):
            for k, v in impls.items():
                dt, stdout = timed_run(v["cmd"])
                timings[k].append(dt)
                if k in outputs and outputs[k] != stdout:
                    raise SystemExit(f"{k} produced inconsistent output across runs")
                outputs[k] = stdout

        identical = len(set(outputs.values())) == 1
        parsed = {k: dict(tok.split("=", 1) for tok in v.split() if "=" in tok) for k, v in outputs.items()}

        results = {}
        for k, ts in timings.items():
            med = statistics.median(ts)
            results[k] = {
                "command": impls[k]["display"],
                "output": outputs[k].strip(),
                "runs_ms": [round(x, 3) for x in ts],
                "median_ms": round(med, 3),
                "min_ms": round(min(ts), 3),
                "max_ms": round(max(ts), 3),
                "mib_per_s_median": round((a.bytes * a.rounds / (1024 * 1024)) / (med / 1000.0), 2),
            }
        base = results["c-clang-O2"]["median_ms"]
        for k in results:
            results[k]["median_ratio_vs_c"] = round(results[k]["median_ms"] / base, 3)

        receipt = {
            "schema_version": 1,
            "evidence": "MEASURED",
            "workload": "stream_validate_bench",
            "parameters": {"bytes": a.bytes, "rounds": a.rounds, "runs": a.runs, "warmup": a.warmup},
            "correctness": {
                "all_outputs_byte_identical": identical,
                "implementations_compared": len(outputs),
                "records": parsed["blood"].get("records"),
                "digest": parsed["blood"].get("digest"),
                "sink": parsed["blood"].get("sink"),
                "outputs": {k: v.strip() for k, v in outputs.items()},
            },
            "timing_method": "wall-clock per process (perf_counter), includes process startup; implementations interleaved; median of runs",
            "results": results,
            "toolchains": {
                "blood": blood_version,
                "blood_build": " ".join(blood_cmd),
                "blood_test": test_line[-1].strip() if test_line else "",
                "blood_artifact_sha256": sha256(blood_bin),
                "c": out([clang, "--version"]).splitlines()[0],
                "c_build": " ".join(c_cmd),
                "c_artifact_sha256": sha256(c_bin),
                "node": "Node.js " + out([node, "--version"]),
                "python": "Python " + platform.python_version(),
            },
            "hardware": {
                "cpu_model": cpu_model(),
                "logical_cpus": os.cpu_count(),
                "memory_mib": mem_total_mib(),
                "os": f"{platform.system()} {platform.release()}",
                "arch": platform.machine(),
            },
            "sources_sha256": {
                "workloads/stream_validate_bench/blood/src/main.blood": sha256(WORK / "blood" / "src" / "main.blood"),
                "workloads/stream_validate_bench/c/stream_validate_bench.c": sha256(WORK / "c" / "stream_validate_bench.c"),
                "workloads/stream_validate_bench/node/stream_validate_bench.js": sha256(WORK / "node" / "stream_validate_bench.js"),
                "workloads/stream_validate_bench/python/stream_validate_bench.py": sha256(WORK / "python" / "stream_validate_bench.py"),
            },
            "measured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "repro_command": f"python3 run_stream_validate_bench.py --bytes {a.bytes} --rounds {a.rounds} --runs {a.runs} --warmup {a.warmup}",
        }
        res_dir = ROOT / "results"
        res_dir.mkdir(exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
        path = res_dir / f"stream_validate_bench-{platform.machine()}-{stamp}.json"
        path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(receipt, indent=2))
        print(f"receipt: results/{path.name}")
        if not identical:
            print("FAIL: outputs differ across implementations", file=sys.stderr)
            return 1
        print("PASS: all four implementations produced byte-identical output")
        return 0
    finally:
        shutil.rmtree(build_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
