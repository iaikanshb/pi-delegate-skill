#!/usr/bin/env python3
"""Model-aware PreInvocation hook for Antigravity (agy).

Rules in Antigravity apply globally to every model; lifecycle hooks are the
only model-aware surface (via stdin `modelName`). When a Claude model is
active, this hook injects a concise once-per-conversation system reminder so
Claude follows the same Pi Field-Tech delegation policy without burning
conductor turns on broad repo recon or bulk edits.

Non-Claude models receive `{}` immediately with zero overhead.
Fails open (`{}`) on any unexpected stdin or filesystem error.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

CLAUDE_REMINDER = (
    "Claude-model delegation reminder: You are acting as the Antigravity "
    "conductor under the Hybrid Delegation Policy. Unless a request is a "
    "known-target task finishing in <=3 turns (~<300 lines), offload "
    "discovery, bulk audits, and bounded test-gated write slices (<=3 files "
    "per worker) to the `pi` MCP server (`run` for <=150s single-shot probes, "
    "`spawn`/`spawn_batch` + `wait(..., timeoutMs: 150000)` for longer or "
    "parallel work). Omit `model` so `PI_DELEGATE_MODEL` is used, keep Pi "
    "Evidence Packs under 9 KB, and verify `git diff` + tests in the "
    "conductor before reporting done."
)


def _marker_path(conversation_id: str) -> Path:
    base = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir())
    digest = hashlib.sha256(conversation_id.encode("utf-8")).hexdigest()[:16]
    return base / "agy-claude-delegation" / f"{digest}.seen"


def _already_injected(conversation_id: str) -> bool:
    if not conversation_id:
        return False
    return _marker_path(conversation_id).exists()


def _mark_injected(conversation_id: str) -> None:
    if not conversation_id:
        return
    marker = _marker_path(conversation_id)
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.touch(exist_ok=True)


def main() -> int:
    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except Exception:
        print("{}")
        return 0

    model_name = str(payload.get("modelName") or "")
    if "claude" not in model_name.lower():
        print("{}")
        return 0

    conversation_id = str(payload.get("conversationId") or "")
    if conversation_id:
        try:
            if _already_injected(conversation_id):
                print("{}")
                return 0
            _mark_injected(conversation_id)
        except Exception:
            # Fall back to invocationNum == 1 if marker directory is unwritable.
            if payload.get("invocationNum", 1) != 1:
                print("{}")
                return 0
    elif payload.get("invocationNum", 1) != 1:
        print("{}")
        return 0

    response = {
        "injectSteps": [
            {
                "systemMessage": {
                    "systemMessage": CLAUDE_REMINDER,
                }
            }
        ]
    }
    print(json.dumps(response))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
