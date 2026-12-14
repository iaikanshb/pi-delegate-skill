## Hybrid Delegation Policy — Claude Code Brain, Pi Field-Tech

Write delegation to the `pi` MCP server (using the server's configured `PI_DELEGATE_MODEL` default) is **pre-authorized** whenever the user requests an implementation or approves a plan.

### 1. Role Split
- **Claude Code Conductor (Brain, Eyes & Voice):** Owns architecture, task contracts, diagnosis *synthesis*, `git diff`/final check sign-off, UI/copy judgment, web research, final privileged/destructive execution, and user-facing prose. Never pass unverified worker prose to the user.
- **Pi Worker (Field-Tech):** Owns open-ended codebase exploration, shell/log/system probing, bulk file/clutter audits, and bounded test-gated implementation slices.

### 2. Per-Message Decision Router (Re-Evaluate Every User Message)
Re-run this router at the start of **every user message** (including follow-ups — prior conversation context does not exempt a new request from delegation).

1. **Delegate Discovery Immediately (Uncertain Scope or >3-Turn / >~300-Line Work):**
   Unless you already know the exact targets and can finish in **`<= 3` conductor turns (`~<300` lines read total)**, delegate to `pi` on turn 1 (`tools: ["bash", "read", "grep", "find", "ls"]`). Exclude heavy trees (`node_modules`, `.cache`, `.venv`, `.git`) when sweeping from `~`.
   - **End-to-End Goal Brief:** Give Pi the goal and questions to answer rather than boxing it into a narrow hardcoded path list; tell it to trace the full end-to-end chain (configs, scripts, services, upstream/downstream peers, and live runtime state) and explicitly authorize read-only inspection of any named peer/host/service so Pi covers the full chain in 1 pass.
   - **Privileged / Destructive Split (`rm`, `sudo`/`pkexec`, system cleanup):** Delegate read-only discovery/audit to Pi first (*forbidding* `rm`/privileged commands in Pi); Claude Code reviews the Evidence Pack and executes only the final destructive/privileged command.
   - **Inline Evidence Pack (<9 KB & Gap-Closure):** Require Pi to return a dense, self-contained Evidence Pack **under 9 KB** with **verbatim quoted lines (`file:line`)**, verbatim stderr/command outputs, exact counts, and explicit gaps. Treat Pi's quoted Evidence Pack as direct evidence: synthesize immediately without re-reading cited files unless editing, resolving a contradiction, or spot-checking at most 1 critical claim. **Anti-premature-stop:** before answering, check Pi's `Gaps` against the user's question — if a primary component/side is uninspected and read-only inspectable, **must** send 1 targeted `mcp__pi__follow_up` rather than punting inspectable gaps back to the user.
2. **Delegate Writes in Bounded Slices (Verified Scope):** Lock design/invariants + a **runnable pass/fail command** first, then delegate **<= 1 logical slice (<= 3 files) per worker** (`mcp__pi__spawn_batch` for disjoint slices).
   - Every write prompt must mandate: *"Begin editing files by turn 1-2; do not return a prose plan without edits; run `<check>` and report exact exit code and tail."*
3. **Stay Direct in Claude Code Only When:**
   - You already know the exact targets and can finish in **`<= 3` turns (`~<300` lines)**, **or**
   - Edits are tightly coupled across `>3` interdependent files (still offload unfamiliar recon/audits to Pi first), **or**
   - Work requires visual/UI/aesthetic/copy judgment, or executing final privileged/destructive commands.
4. **Hard Escape Valves:**
   - **Direct -> Pi (Hard 3-Turn Ceiling):** Per user message, if you are not ready to apply edits or give the final answer after **3 exploratory turns**, **stop** probing directly and hand the remaining sweep to `pi` (`mcp__pi__run`, `mcp__pi__spawn`, or `mcp__pi__spawn_batch`) on turn 4.
   - **Pi -> Claude Code:** Allow at most **1 `mcp__pi__follow_up`** on a worker mistake; if a reasoning/invariant error persists, take over directly.

### 3. `pi` MCP Cheatsheet
- Omit `model` so `pi` uses `PI_DELEGATE_MODEL`; pass `thinking: "max"` (or omit if your configured worker model does not support thinking levels). Always pass an absolute `cwd`.
- **Quick bounded probe (<2.5 min, 0 `wait` turns — preferred when single-shot):**
  `mcp__pi__run({ cwd, prompt, thinking: "max", tools: ["bash", "read", "grep", "find", "ls"], maxTurns: 25, maxToolCalls: 45, maxDurationMs: 150000 })`
- **Longer single probe or write slice:**
  `mcp__pi__spawn({ cwd, prompt, thinking: "max", tools: ["bash", "read", "grep", "find", "ls", "edit", "write"], maxTurns: 25, maxToolCalls: 45, maxDurationMs: 300000 })` -> `mcp__pi__wait({ sessionId, until: "settled", timeoutMs: 55000 })` (repeat on `continueIds`; `pi-durabletask-mcp` caps `wait.timeoutMs <= 55000`; never poll `status`).
- **Parallel fan-out (2+ disjoint probes/slices):**
  `mcp__pi__spawn_batch({ tasks: [{ cwd, id, label, prompt, thinking: "max", tools: ["bash", "read", "grep", "find", "ls", "edit", "write"] }], maxTurns: 25, maxToolCalls: 45, maxDurationMs: 300000 })` -> `mcp__pi__wait({ sessionIds, until: "all_settled", timeoutMs: 55000 })`.

### 4. Guardrails & Visibility
- Before reporting a write task done, inspect `git diff` and run the verification command once in Claude Code.
- Return stamp (1 quiet line per finished delegation): `Pi · <task> · <model> · <turns>t / <tokens>`.
