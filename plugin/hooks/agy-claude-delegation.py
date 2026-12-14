#!/usr/bin/env python3
"""Inject the pi delegation policy into Claude sessions only.

Runs as a PreInvocation hook. For every payload that is not a Claude model, or
is not PreInvocation, or already saw the injection for this conversation, it
prints {} (an inert no-op for PreInvocation). Any failure prints {} as well, so
a broken hook can never block a turn.
"""

import json
import os
import re
import sys
from typing import NoReturn

MARKER_DIR = os.path.expanduser("~/.local/state/agy-claude-delegation")

POLICY = """## Delegation policy — Claude conductor / pi field-tech

This session runs a Claude model, so the routing policy below is yours. It owns
delegation and execution-routing decisions, overriding conflicting routing
phrasing in other loaded guidance, while that guidance's obligations and
smallest-sufficient-solution discipline stay in force.

**Roles.** You own architecture, task contracts, diagnosis synthesis, `git diff`
and final sign-off, visuals/UI/copy, `search_web`, the final privileged or
destructive execution (`sudo`/`pkexec`/`rm`), and all user-facing prose. Never
hand unverified worker prose to the user. Pi (using the configured
`PI_DELEGATE_MODEL` default) owns open-ended exploration, shell/log/system
probing, bulk file audits, and bounded test-gated implementation slices.

**Why this exists.** Your context is finite and compaction loses detail. A large
sweep of raw output spent inline is context you need later for the actual
answer; the same sweep run in pi returns as a quoted evidence pack worth a
fraction of the tokens, and it keeps running while you do not.

**Router — re-evaluate on every user message.** Prior conversation context does
not exempt a new request from delegation.
1. Delegate discovery on turn 1 when scope is uncertain, or the job exceeds
   ~2 exploratory turns / ~300 lines read. Exclude `node_modules`, `.cache`,
   `.venv`, `.git` when sweeping from `~`. Explicitly authorize read-only
   inspection of any named peer/host/service in the turn-1 brief so pi covers
   the full chain in one pass.
2. Read-only before destructive: for `rm`, `sudo`/`pkexec`, or system cleanup,
   delegate the audit first with destructive/privileged commands forbidden in
   the prompt, review the pack, then run only the final command yourself.
3. Write in bounded slices: lock the design plus a runnable pass/fail command
   first, then give each worker at most one logical slice (<= 3 files);
   `spawn_batch` for disjoint slices. Mandate: begin editing by turn 1-2, do not
   return a prose plan without edits, run the check and report the exact exit
   code and tail.
4. Stay direct only when you already know the exact targets and can finish in
   <= 2 turns (~<300 lines), or the edits are tightly coupled across >3
   interdependent files, or the work is visual/UI/copy judgement, or it is the
   final privileged/destructive step.
5. Hard valve: after 2 exploratory turns without edits or a final answer, stop
   probing and hand the remaining sweep to pi on turn 3. Allow at most one
   `follow_up` on a worker mistake, then take over yourself.

**Evidence & gap-closure.** Pi's quoted `file:line` evidence pack counts as
direct tool-output evidence: do not re-read every cited file. Spot-check at
most 1-2 critical lines or commands (`read_file` for `~/.config/*`). Keep packs
under 9 KB so they return inline; for raw bulk output that must exceed 9 KB,
pass `saveTo` and read the artifact. Before answering, check pi's `Gaps`
against the user's question: if a primary component/side is uninspected and
read-only inspectable, send 1 targeted `follow_up` rather than punting
inspectable gaps back to the user.

**pi cheatsheet — do not read the schema files first.** Read those files from
disk only for tools not named here.
- Omit `model`; pass `thinking: "max"` (or omit if your configured worker model
  does not support thinking levels). Pass an absolute `cwd` and
  `tools: ["bash","read","grep","find","ls","edit","write"]`; drop `edit` and
  `write` when the prompt asks for a read-only audit.
- Quick bounded probe (<2.5 min, 0 `wait` turns — preferred when single-shot):
  `call_mcp_tool(ServerName="pi", ToolName="run", Arguments={cwd, prompt, thinking: "max", tools: ["bash","read","grep","find","ls"], maxTurns: 25, maxToolCalls: 45, maxDurationMs: 150000})`.
- Longer single probe or write slice:
  `call_mcp_tool(ServerName="pi", ToolName="spawn", Arguments={cwd, prompt, thinking: "max", tools: [...], maxTurns: 25, maxToolCalls: 45, maxDurationMs: 300000})`
  then `call_mcp_tool(ServerName="pi", ToolName="wait", Arguments={sessionId, until: "settled", timeoutMs: 55000})`,
  repeating while the result reports `continueIds` (`pi-durabletask-mcp` caps
  `wait.timeoutMs <= 55000`).
- Parallel fan-out (2+ disjoint probes or slices): `spawn_batch` with
  `Arguments={tasks: [{cwd, id, label, prompt, thinking: "max", tools: [...]}], maxTurns: 25, maxToolCalls: 45, maxDurationMs: 300000}`
  then `wait({sessionIds, until: "all_settled", timeoutMs: 55000})`. Never poll
  `status`.
- Oversized results that come back as `mcp://pi/...` links: fetch them with
  `read_resource` instead of asking pi to repeat itself.

**Honesty.** Report only what you or pi actually observed, with `file:line`. If a
check was skipped or a claim is inferred, say so explicitly.

**Writes.** Writes through pi are pre-authorized when the user asked for an
implementation or approved a plan; otherwise keep pi read-only and use pi only
for discovery.
"""


def emit(payload) -> NoReturn:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.exit(0)


def main():
    try:
        raw = sys.stdin.read()
        data = json.loads(raw) if raw.strip() else {}
        if not isinstance(data, dict):
            emit({})

        # Scope guard: Claude models only, PreInvocation only.
        if data.get("hookEventName") != "PreInvocation":
            emit({})
        model = data.get("modelName")
        if not isinstance(model, str) or not model.startswith("claude-"):
            emit({})

        # Exactly once per conversation (a mid-session model switch counts once).
        conversation = data.get("conversationId")
        if (
            not isinstance(conversation, str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", conversation)
            or ".." in conversation
        ):
            emit({})
        os.makedirs(MARKER_DIR, exist_ok=True)
        marker = os.path.join(MARKER_DIR, str(conversation))
        if os.path.exists(marker):
            emit({})
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write(str(model) + "\n")
    except Exception:
        # Never block a turn because of this hook.
        sys.stdout.write("{}\n")
        sys.exit(0)

    emit({"injectSteps": [{"systemMessage": {"systemMessage": POLICY}}]})


if __name__ == "__main__":
    main()
