# Minimal-Token 2-Stage A/B Benchmark

Measures **both intelligence retention (Pass@1)** and **frontier token savings** across three arms using real, unit-test-graded **SWE-bench Verified** tasks — without burning a weekly subscription cap.

## How it minimizes frontier tokens

1. **Stage 1 (`0` frontier tokens):** Runs the Pi worker standalone (`pi -p --mode json`) on 10 curated pure-Python SWE-bench Verified tasks and automatically selects **4 discriminating tasks**:
   - **2 tasks the worker failed** — tests whether the frontier conductor recovers them in Vanilla & Hybrid.
   - **2 multi-file tasks the worker solved after heavy exploration** — tests whether Hybrid retains Pass@1 while cutting frontier tokens.
2. **Stage 2 (8 frontier runs total):** Runs Antigravity (`agy`) on **only those 4 tasks** in two paired arms (`vanilla` with `pi-delegate` + `pi` MCP disabled vs. `hybrid` with both enabled), restoring your original `agy` state afterward.
3. **Report:** Grades every run deterministically via SWE-bench's hidden `test_patch` + `pytest`, reads exact `input_tokens`, `cache_read_tokens`, `output_tokens`, and turns from `transcript.jsonl`, and outputs a Markdown table.

## Run

```bash
# 1. Fetch 10 pure-Python SWE-bench Verified tasks into bench/tasks.json
python3 bench/run_bench.py fetch

# 2. Run Pi standalone (0 agy tokens) -> writes bench/selected.json (4 tasks)
python3 bench/run_bench.py stage1 --worker-model opencode-go/deepseek-v4.1-flash

# 3. Run Vanilla vs Hybrid on only those 4 tasks (8 agy runs total)
python3 bench/run_bench.py stage2

# 4. Print Markdown summary table
python3 bench/run_bench.py report
```

Notes:
- Requires `uv`, `git`, `pi`, and `agy`. No Docker required (uses fast per-repo `uv venv --python 3.11`).
- Working checkouts, venvs, and raw results stay in `bench/.work/` (gitignored).
- Re-running `stage1` or `stage2` skips already-completed tasks unless `--force` is passed.
