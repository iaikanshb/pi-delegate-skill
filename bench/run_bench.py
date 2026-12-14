#!/usr/bin/env python3
"""Minimal-token 2-stage A/B benchmark for pi-delegate-skill.

Stage 1 (0 frontier tokens):
  Runs the Pi worker standalone on 10 curated pure-Python SWE-bench Verified
  tasks and selects the 4 most discriminating tasks:
    - 2 tasks the worker FAILED (tests frontier architectural recovery)
    - 2 tasks the worker PASSED with highest exploration load (tests savings)

Stage 2 (8 frontier runs total: 4 tasks x {vanilla, hybrid}):
  Runs Antigravity (`agy`) with delegation OFF vs ON on those 4 tasks only,
  grades deterministically with SWE-bench's hidden `test_patch` + `pytest`,
  and extracts exact frontier token usage from `transcript.jsonl`.

Usage:
  python3 bench/run_bench.py fetch                 # Fetch 10 pure-Python tasks
  python3 bench/run_bench.py stage1                # Run Pi standalone (0 agy tokens)
  python3 bench/run_bench.py stage2 [--model ...]  # Run 4 tasks: vanilla vs hybrid
  python3 bench/run_bench.py report                # Print Markdown table
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BENCH_DIR = Path(__file__).resolve().parent
WORK_DIR = BENCH_DIR / ".work"
TASKS_FILE = BENCH_DIR / "tasks.json"
SELECTED_FILE = BENCH_DIR / "selected.json"
RESULTS_FILE = WORK_DIR / "results.json"

# Pure-Python pytest-native repos that install fast in `uv venv` without Docker.
PYTEST_REPOS = {
    "pytest-dev/pytest",
    "pallets/flask",
    "psf/requests",
    "sympy/sympy",
    "sphinx-doc/sphinx",
    "pylint-dev/pylint",
    "pydata/xarray",
}
TARGET_DIFFICULTIES = {"15 min - 1 hour", "1-4 hours"}
HF_ROWS_URL = (
    "https://datasets-server.huggingface.co/rows"
    "?dataset=princeton-nlp%2FSWE-bench_Verified&config=default&split=test"
)


def _run(
    cmd: list[str],
    *,
    cwd: Path | None = None,
    timeout: int = 600,
    check: bool = False,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=check,
        env=env,
    )


def _load_results() -> dict[str, Any]:
    if RESULTS_FILE.exists():
        return json.loads(RESULTS_FILE.read_text(encoding="utf-8"))
    return {"stage1": {}, "stage2": {}}


def _save_results(data: dict[str, Any]) -> None:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    RESULTS_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Subcommand: fetch
# ---------------------------------------------------------------------------


def cmd_fetch(args: argparse.Namespace) -> int:
    """Fetch a compact stratified set of pure-Python SWE-bench Verified tasks."""
    selected: list[dict[str, Any]] = []
    per_repo_cap = max(2, (args.count + 2) // 3)
    repo_counts: dict[str, int] = {}

    for offset in range(0, 500, 100):
        if len(selected) >= args.count:
            break
        url = f"{HF_ROWS_URL}&offset={offset}&length=100"
        req = urllib.request.Request(url, headers={"User-Agent": "pi-delegate-bench/1.0"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))

        for entry in payload.get("rows", []):
            row = entry.get("row", {})
            repo = row.get("repo", "")
            diff = row.get("difficulty", "")
            if repo not in PYTEST_REPOS or diff not in TARGET_DIFFICULTIES:
                continue
            if repo_counts.get(repo, 0) >= per_repo_cap:
                continue
            f2p = _parse_test_list(row.get("FAIL_TO_PASS"))
            p2p = _parse_test_list(row.get("PASS_TO_PASS"))
            if not f2p:
                continue
            selected.append(
                {
                    "instance_id": row["instance_id"],
                    "repo": repo,
                    "base_commit": row["base_commit"],
                    "difficulty": diff,
                    "problem_statement": row["problem_statement"],
                    "test_patch": row["test_patch"],
                    "fail_to_pass": f2p,
                    "pass_to_pass": p2p[:15],  # Cap regression tests for speed
                }
            )
            repo_counts[repo] = repo_counts.get(repo, 0) + 1
            if len(selected) >= args.count:
                break

    if not selected:
        print("ERROR: No matching SWE-bench Verified tasks fetched.", file=sys.stderr)
        return 1

    TASKS_FILE.write_text(json.dumps(selected, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(selected)} tasks to {TASKS_FILE}:")
    for t in selected:
        print(f"  - {t['instance_id']} ({t['difficulty']}, {len(t['fail_to_pass'])} F2P tests)")
    return 0


def _parse_test_list(raw: Any) -> list[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw]
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(x) for x in parsed]
        except Exception:
            pass
    return []


# ---------------------------------------------------------------------------
# Repo checkout + pytest grading helpers
# ---------------------------------------------------------------------------


def _prepare_repo(task: dict[str, Any], arm: str) -> tuple[Path, Path]:
    """Clone (cached mirror) and check out a clean worktree + cached uv venv."""
    repo_slug = task["repo"].replace("/", "__")
    mirror = WORK_DIR / "mirrors" / repo_slug
    if not mirror.exists():
        mirror.parent.mkdir(parents=True, exist_ok=True)
        print(f"  [git] cloning https://github.com/{task['repo']}.git ...")
        _run(
            ["git", "clone", f"https://github.com/{task['repo']}.git", str(mirror)],
            check=True,
            timeout=300,
        )

    run_dir = WORK_DIR / "runs" / f"{task['instance_id']}__{arm}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    run_dir.parent.mkdir(parents=True, exist_ok=True)
    _run(["git", "clone", "--no-hardlinks", str(mirror), str(run_dir)], check=True, timeout=120)
    _run(["git", "checkout", "-f", task["base_commit"]], cwd=run_dir, check=True, timeout=60)

    venv_dir = WORK_DIR / "venvs" / repo_slug
    python_bin = venv_dir / "bin" / "python"
    py_ver = "3.10" if task["repo"] == "pylint-dev/pylint" else "3.11"
    if not python_bin.exists():
        venv_dir.parent.mkdir(parents=True, exist_ok=True)
        print(f"  [uv] creating Python {py_ver} venv for {task['repo']} ...")
        _run(["uv", "venv", "--python", py_ver, str(venv_dir)], check=True, timeout=180)
        _run(["uv", "pip", "install", "--python", str(python_bin), "pytest"], check=True, timeout=180)

    # Install this commit editable into the repo venv (fast, no-deps fallback if needed)
    inst = _run(
        ["uv", "pip", "install", "--python", str(python_bin), "--no-build-isolation", "-e", "."],
        cwd=run_dir,
        timeout=180,
    )
    if inst.returncode != 0:
        _run(
            ["uv", "pip", "install", "--python", str(python_bin), "-e", "."],
            cwd=run_dir,
            timeout=240,
        )

    return run_dir, python_bin


def _grade_task(task: dict[str, Any], run_dir: Path, python_bin: Path) -> dict[str, Any]:
    """Apply SWE-bench hidden test_patch and run FAIL_TO_PASS + PASS_TO_PASS."""
    diff_stat = _run(["git", "diff", "--name-only"], cwd=run_dir)
    changed_files = [f for f in diff_stat.stdout.splitlines() if f.strip()]

    # Reset only test files touched by test_patch so agent-added tests don't conflict.
    patch_files = [
        line.split(" b/", 1)[1].strip()
        for line in task["test_patch"].splitlines()
        if line.startswith("diff --git ")
    ]
    if patch_files:
        _run(["git", "checkout", task["base_commit"], "--", *patch_files], cwd=run_dir)

    patch_file = run_dir / ".swebench_test.patch"
    patch_file.write_text(task["test_patch"], encoding="utf-8")
    apply_res = _run(["git", "apply", "--whitespace=nowarn", str(patch_file)], cwd=run_dir)
    patch_file.unlink(missing_ok=True)
    if apply_res.returncode != 0:
        return {
            "passed": False,
            "reason": f"test_patch apply failed: {apply_res.stderr.strip()[:200]}",
            "changed_files": changed_files,
        }

    tests = task["fail_to_pass"] + task.get("pass_to_pass", [])
    pytest_res = _run(
        [str(python_bin), "-m", "pytest", "-o", "addopts=", "-q", "--tb=short", *tests],
        cwd=run_dir,
        timeout=180,
    )
    return {
        "passed": pytest_res.returncode == 0,
        "exit_code": pytest_res.returncode,
        "changed_files": changed_files,
        "tail": (pytest_res.stdout + "\n" + pytest_res.stderr).strip()[-400:],
    }


def _task_prompt(task: dict[str, Any]) -> str:
    return (
        "Fix the following issue in this repository. Inspect the codebase, "
        "implement a minimal clean fix, and verify with pytest before finishing. "
        "Do not ask questions.\n\n"
        f"Issue ({task['instance_id']}):\n"
        f"{task['problem_statement']}"
    )


# ---------------------------------------------------------------------------
# Stage 1: Pure Pi worker (0 agy tokens)
# ---------------------------------------------------------------------------


def _parse_pi_json_output(stdout: str) -> dict[str, Any]:
    """Extract turns, tokens, and cost from `pi -p --mode json` NDJSON output."""
    turns = 0
    input_tok = 0
    output_tok = 0
    cache_read = 0
    cost_usd = 0.0
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except Exception:
            continue
        # Handle both message_end and turn_end / usage shapes
        msg = ev.get("message") if isinstance(ev.get("message"), dict) else ev
        usage = msg.get("usage") if isinstance(msg, dict) else None
        if isinstance(usage, dict):
            if ev.get("type") in ("message_end", "turn_end") or msg.get("role") == "assistant":
                turns += 1
                input_tok += int(usage.get("input") or usage.get("inputTokens") or 0)
                output_tok += int(usage.get("output") or usage.get("outputTokens") or 0)
                cache_read += int(usage.get("cacheRead") or usage.get("cacheReadTokens") or 0)
                c = usage.get("cost")
                if isinstance(c, dict):
                    cost_usd += float(c.get("total") or 0.0)
                elif isinstance(c, (int, float)):
                    cost_usd += float(c)
    return {
        "turns": turns,
        "input_tokens": input_tok,
        "cache_read_tokens": cache_read,
        "output_tokens": output_tok,
        "total_tokens": input_tok + cache_read + output_tok,
        "cost_usd": round(cost_usd, 6),
    }


def cmd_stage1(args: argparse.Namespace) -> int:
    if not TASKS_FILE.exists():
        print(f"Missing {TASKS_FILE}. Run `python3 bench/run_bench.py fetch` first.", file=sys.stderr)
        return 1

    tasks = json.loads(TASKS_FILE.read_text(encoding="utf-8"))[: args.limit]
    results = _load_results()

    for idx, task in enumerate(tasks, 1):
        tid = task["instance_id"]
        if tid in results["stage1"] and not args.force:
            print(f"[{idx}/{len(tasks)}] {tid}: cached (passed={results['stage1'][tid]['passed']})")
            continue

        print(f"\n[{idx}/{len(tasks)}] Stage 1 (Pi standalone): {tid} ({task['difficulty']})")
        run_dir, py = _prepare_repo(task, "pi_only")
        t0 = time.monotonic()
        cmd = [
            "pi",
            "-p",
            "--mode",
            "json",
            "--no-session",
            "--model",
            args.worker_model,
            "--thinking",
            args.thinking,
            _task_prompt(task),
        ]
        try:
            proc = _run(cmd, cwd=run_dir, timeout=args.timeout)
            timed_out = False
        except subprocess.TimeoutExpired as exc:
            proc = subprocess.CompletedProcess(cmd, 124, exc.stdout or "", exc.stderr or "")
            timed_out = True
        elapsed = round(time.monotonic() - t0, 1)

        usage = _parse_pi_json_output(proc.stdout)
        grade = _grade_task(task, run_dir, py)
        record = {
            "instance_id": tid,
            "difficulty": task["difficulty"],
            "passed": grade["passed"],
            "timed_out": timed_out,
            "duration_s": elapsed,
            "changed_files": grade.get("changed_files", []),
            **usage,
        }
        results["stage1"][tid] = record
        _save_results(results)
        status = "PASS" if record["passed"] else "FAIL"
        print(
            f"  -> {status} | {elapsed}s | {usage['turns']}t | "
            f"{usage['total_tokens']:,} tok | ${usage['cost_usd']:.4f}"
        )

    _select_discriminating_tasks(results["stage1"], args.select_failed, args.select_passed)
    return 0


def _select_discriminating_tasks(
    stage1: dict[str, Any], n_failed: int, n_passed: int
) -> list[str]:
    failed = [r for r in stage1.values() if not r["passed"]]
    passed = [r for r in stage1.values() if r["passed"]]

    # Prefer harder failures + highest-exploration passes (best signal for delegation)
    failed.sort(key=lambda r: (r["difficulty"] != "1-4 hours", -r["total_tokens"]))
    passed.sort(key=lambda r: -r["total_tokens"])

    chosen = [r["instance_id"] for r in failed[:n_failed]] + [
        r["instance_id"] for r in passed[:n_passed]
    ]
    SELECTED_FILE.write_text(json.dumps(chosen, indent=2) + "\n", encoding="utf-8")
    print(f"\nSelected {len(chosen)} discriminating tasks -> {SELECTED_FILE}:")
    for tid in chosen:
        r = stage1[tid]
        print(
            f"  - {tid} (worker={'PASS' if r['passed'] else 'FAIL'}, "
            f"{r['turns']}t, {r['total_tokens']:,} tok)"
        )
    return chosen


# ---------------------------------------------------------------------------
# Stage 2: Vanilla vs Hybrid in Antigravity (`agy`)
# ---------------------------------------------------------------------------


def _agy_state() -> tuple[bool, bool]:
    """Return (plugin_enabled, mcp_enabled) before mutating."""
    p_res = _run(["agy", "plugin", "list", "--json"])
    plugin_on = False
    if p_res.returncode == 0:
        try:
            for p in json.loads(p_res.stdout):
                if p.get("name") == "pi-delegate":
                    plugin_on = bool(p.get("enabled"))
        except Exception:
            pass
    m_res = _run(["agy", "mcp", "list"])
    mcp_on = False
    for line in m_res.stdout.splitlines():
        parts = line.split()
        if parts and parts[0] == "pi":
            mcp_on = "disabled" not in line.lower()
            break
    return plugin_on, mcp_on


def _set_agy_delegation(enabled: bool) -> None:
    if enabled:
        _run(["agy", "plugin", "enable", "pi-delegate"])
        _run(["agy", "mcp", "enable", "pi"])
    else:
        _run(["agy", "plugin", "disable", "pi-delegate"])
        _run(["agy", "mcp", "disable", "pi"])


def _extract_agy_usage(
    stdout: str, started_ts: float, pre_existing_convs: set[str]
) -> dict[str, Any]:
    """Parse exact conductor token usage from the run's transcript.jsonl."""
    conv_id = None
    for line in stdout.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                cid = obj.get("conversationId") or obj.get("conversation_id")
                if cid:
                    conv_id = str(cid)
        except Exception:
            pass

    brain_root = Path.home() / ".gemini" / "antigravity-cli" / "brain"
    transcript: Path | None = None
    if conv_id:
        cand = brain_root / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
        if cand.exists():
            transcript = cand
    if transcript is None and brain_root.exists():
        cands = sorted(
            brain_root.glob("*/.system_generated/logs/transcript.jsonl"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for c in cands:
            if c.parents[2].name in pre_existing_convs:
                continue
            if c.stat().st_mtime >= started_ts - 5:
                transcript = c
                break

    turns = input_tok = cache_read = output_tok = pi_calls = 0
    if transcript and transcript.exists():
        for line in transcript.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if row.get("type") == "PLANNER_RESPONSE":
                turns += 1
                input_tok += int(row.get("input_tokens") or 0)
                cache_read += int(row.get("cache_read_tokens") or 0)
                output_tok += int(row.get("output_tokens") or 0)
            if '"ServerName": "pi"' in line or '"ServerName":"pi"' in line:
                pi_calls += 1

    return {
        "conversation_id": conv_id or (transcript.parents[2].name if transcript else None),
        "agy_turns": turns,
        "agy_input_tokens": input_tok,
        "agy_cache_read_tokens": cache_read,
        "agy_output_tokens": output_tok,
        "agy_non_cached_tokens": input_tok + output_tok,
        "agy_total_tokens": input_tok + cache_read + output_tok,
        "pi_mcp_calls": pi_calls,
    }


def cmd_stage2(args: argparse.Namespace) -> int:
    if not TASKS_FILE.exists() or not SELECTED_FILE.exists():
        print("Run `fetch` and `stage1` first (or create bench/selected.json).", file=sys.stderr)
        return 1

    tasks_by_id = {
        t["instance_id"]: t for t in json.loads(TASKS_FILE.read_text(encoding="utf-8"))
    }
    selected_ids = json.loads(SELECTED_FILE.read_text(encoding="utf-8"))
    results = _load_results()

    orig_plugin, orig_mcp = _agy_state()
    try:
        for arm in ("vanilla", "hybrid"):
            _set_agy_delegation(enabled=(arm == "hybrid"))
            for idx, tid in enumerate(selected_ids, 1):
                key = f"{tid}__{arm}"
                if key in results["stage2"] and not args.force:
                    print(f"[{arm} {idx}/{len(selected_ids)}] {tid}: cached")
                    continue

                task = tasks_by_id[tid]
                print(f"\n[{arm.upper()} {idx}/{len(selected_ids)}] {tid}")
                run_dir, py = _prepare_repo(task, arm)
                brain_root = Path.home() / ".gemini" / "antigravity-cli" / "brain"
                pre_existing = (
                    {p.name for p in brain_root.iterdir() if p.is_dir()}
                    if brain_root.exists()
                    else set()
                )
                started_ts = time.time()
                t0 = time.monotonic()

                cmd = [
                    "agy",
                    "-p",
                    _task_prompt(task),
                    "--output-format",
                    "json",
                    "--dangerously-skip-permissions",
                    "--print-timeout",
                    f"{args.timeout}s",
                ]
                if args.model:
                    cmd.extend(["--model", args.model])

                try:
                    proc = _run(cmd, cwd=run_dir, timeout=args.timeout + 30)
                    timed_out = False
                except subprocess.TimeoutExpired as exc:
                    proc = subprocess.CompletedProcess(cmd, 124, exc.stdout or "", exc.stderr or "")
                    timed_out = True
                elapsed = round(time.monotonic() - t0, 1)

                if not timed_out and proc.returncode != 0:
                    err = (proc.stderr or proc.stdout).strip()[:400]
                    raise RuntimeError(
                        f"agy exited with code {proc.returncode} on {tid} ({arm}): {err}"
                    )

                usage = _extract_agy_usage(proc.stdout, started_ts, pre_existing)
                grade = _grade_task(task, run_dir, py)
                rec = {
                    "instance_id": tid,
                    "arm": arm,
                    "passed": grade["passed"],
                    "timed_out": timed_out,
                    "duration_s": elapsed,
                    "changed_files": grade.get("changed_files", []),
                    **usage,
                }
                results["stage2"][key] = rec
                _save_results(results)
                status = "PASS" if rec["passed"] else "FAIL"
                print(
                    f"  -> {status} | {elapsed}s | {usage['agy_turns']} agy turns | "
                    f"{usage['agy_total_tokens']:,} total tok "
                    f"({usage['agy_non_cached_tokens']:,} non-cached) | "
                    f"{usage['pi_mcp_calls']} pi calls"
                )
    finally:
        # Always restore user's original agy delegation state
        if orig_plugin:
            _run(["agy", "plugin", "enable", "pi-delegate"])
        else:
            _run(["agy", "plugin", "disable", "pi-delegate"])
        if orig_mcp:
            _run(["agy", "mcp", "enable", "pi"])
        else:
            _run(["agy", "mcp", "disable", "pi"])

    return 0


# ---------------------------------------------------------------------------
# Subcommand: report
# ---------------------------------------------------------------------------


def cmd_report(_args: argparse.Namespace) -> int:
    results = _load_results()
    s1 = results.get("stage1", {})
    s2 = results.get("stage2", {})
    selected_ids = (
        json.loads(SELECTED_FILE.read_text(encoding="utf-8"))
        if SELECTED_FILE.exists()
        else sorted({k.split("__")[0] for k in s2})
    )

    print("### Benchmark Results (Paired SWE-bench Verified Slice)\n")
    print(
        "| Task | Worker Only | Vanilla `agy` | Hybrid `agy+pi` | "
        "Frontier Total Tokens Saved | Frontier Non-Cached Saved | Frontier Turns |"
    )
    print("| --- | :---: | :---: | :---: | ---: | ---: | ---: |")

    v_tot = h_tot = v_nc = h_nc = v_turns = h_turns = 0
    w_pass = v_pass = h_pass = n_paired = 0

    for tid in selected_ids:
        w = s1.get(tid)
        v = s2.get(f"{tid}__vanilla")
        h = s2.get(f"{tid}__hybrid")
        w_str = ("PASS" if w["passed"] else "FAIL") if w else "—"
        v_str = ("PASS" if v["passed"] else "FAIL") if v else "—"
        h_str = ("PASS" if h["passed"] else "FAIL") if h else "—"
        if w and w["passed"]:
            w_pass += 1
        if v and v["passed"]:
            v_pass += 1
        if h and h["passed"]:
            h_pass += 1

        if v and h and v["agy_total_tokens"] > 0:
            n_paired += 1
            v_tot += v["agy_total_tokens"]
            h_tot += h["agy_total_tokens"]
            v_nc += v["agy_non_cached_tokens"]
            h_nc += h["agy_non_cached_tokens"]
            v_turns += v["agy_turns"]
            h_turns += h["agy_turns"]
            tot_pct = (1 - h["agy_total_tokens"] / v["agy_total_tokens"]) * 100
            nc_pct = (
                (1 - h["agy_non_cached_tokens"] / v["agy_non_cached_tokens"]) * 100
                if v["agy_non_cached_tokens"] > 0
                else 0.0
            )
            tot_s = f"{tot_pct:+.1f}%"
            nc_s = f"{nc_pct:+.1f}%"
            trn_s = f"{v['agy_turns']} -> {h['agy_turns']}"
        else:
            tot_s = nc_s = trn_s = "—"

        print(f"| `{tid}` | {w_str} | {v_str} | {h_str} | {tot_s} | {nc_s} | {trn_s} |")

    if n_paired:
        agg_tot = (1 - h_tot / v_tot) * 100 if v_tot else 0.0
        agg_nc = (1 - h_nc / v_nc) * 100 if v_nc else 0.0
        print(
            f"| **Total ({n_paired} paired)** | **{w_pass}/{len(selected_ids)}** | "
            f"**{v_pass}/{n_paired}** | **{h_pass}/{n_paired}** | "
            f"**{agg_tot:+.1f}%** | **{agg_nc:+.1f}%** | **{v_turns} -> {h_turns}** |"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Minimal-token 2-stage A/B benchmark")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_fetch = sub.add_parser("fetch", help="Fetch pure-Python SWE-bench Verified tasks")
    p_fetch.add_argument("--count", type=int, default=10)
    p_fetch.set_defaults(func=cmd_fetch)

    p_s1 = sub.add_parser("stage1", help="Run Pi standalone (0 agy tokens) to pick 4 tasks")
    p_s1.add_argument("--worker-model", default="opencode-go/deepseek-v4.1-flash")
    p_s1.add_argument("--thinking", default="max")
    p_s1.add_argument("--limit", type=int, default=10)
    p_s1.add_argument("--timeout", type=int, default=300)
    p_s1.add_argument("--select-failed", type=int, default=2)
    p_s1.add_argument("--select-passed", type=int, default=2)
    p_s1.add_argument("--force", action="store_true")
    p_s1.set_defaults(func=cmd_stage1)

    p_s2 = sub.add_parser("stage2", help="Run Vanilla vs Hybrid agy on selected 4 tasks")
    p_s2.add_argument("--model", default="", help="Optional agy --model override")
    p_s2.add_argument("--timeout", type=int, default=600)
    p_s2.add_argument("--force", action="store_true")
    p_s2.set_defaults(func=cmd_stage2)

    p_rep = sub.add_parser("report", help="Print Markdown comparison table")
    p_rep.set_defaults(func=cmd_report)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
