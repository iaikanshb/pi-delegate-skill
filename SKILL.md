---
name: agy-pi-delegate
description: >-
  Install, configure, or update the Hybrid Delegation setup for Google
  Antigravity (agy) + pi-durabletask-mcp. Use when a user with Google AI Pro
  wants Antigravity (Gemini or Claude) to act as the conductor while delegating
  discovery, audits, and bounded write slices to a fast/cheap Pi worker model.
---

# Antigravity + Pi Hybrid Delegation Installer

Sets up a two-tier workflow for Google AI Pro users running Antigravity (`agy`):

- **Conductor (Antigravity — Gemini / Claude):** architecture, task contracts, synthesis, UI/copy, `git diff` + final verification, and privileged/destructive commands.
- **Field-Tech (Pi via `pi-durabletask-mcp`):** multi-file repo exploration, shell/log probing, bulk audits, and bounded test-gated implementation slices (`<=3` files per worker).

This repository bundles:
- `plugin/` — ready-to-install Antigravity plugin (`plugin.json`, `rules/AGENTS.md`, `hooks.json`, `hooks/agy-claude-delegation.py`)
- `templates/mcp_config.snippet.json` — `pi` MCP server block for `~/.gemini/config/mcp_config.json`

---

## Step 1: Verify Prerequisites

Check that the required tools are installed before editing any config:

```bash
agy --version
node --version
npm --version
pi --version
which pi-durabletask-mcp || true
```

1. **Antigravity (`agy`):** Required (included with Google AI Pro).
2. **Pi coding agent (`pi`):** Required by `pi-durabletask-mcp`, with at least one provider authenticated in `~/.pi/agent/auth.json` or via environment variables (for example `opencode-go`, `openrouter`, `google`, or a local OpenAI-compatible endpoint).
3. **`pi-durabletask-mcp >= 0.7.12`:** Install or upgrade globally if missing or older than `0.7.12` (versions `>= 0.7.12` support `$HOME` and `/` working directories natively without wrapper scripts):
   ```bash
   npm install -g pi-durabletask-mcp@latest
   ```
   Resolve the installed binary path with `command -v pi-durabletask-mcp`. If npm's global bin directory is not on non-interactive `PATH`, use the resolved absolute path in `mcp_config.json`.

---

## Step 2: Confirm Worker Model & Hook Preference

Before writing configs, ask the user two short questions (skip if already specified):

1. **Worker `provider/model`** (must be configured in their Pi setup), e.g.:
   - `opencode-go/deepseek-v4.1-flash`
   - `openrouter/<provider>/<model>`
   - `google/gemini-2.5-flash`
   - Any other `provider/model` returned by `pi`
2. **Enable the Claude `PreInvocation` hook?** (Default: yes. It only fires when `modelName` contains `claude` and injects a once-per-conversation delegation reminder; non-Claude models pass through with `{}`.)

---

## Step 3: Register the `pi` MCP Server

Merge the `pi` entry from `templates/mcp_config.snippet.json` into `~/.gemini/config/mcp_config.json` (preserve any existing `mcpServers` entries; create the file if absent):

```json
{
  "mcpServers": {
    "pi": {
      "command": "pi-durabletask-mcp",
      "env": {
        "PI_DELEGATE_ALLOW_WRITE": "1",
        "PI_DELEGATE_MODEL": "<chosen provider/model>",
        "PI_DELEGATE_MODEL_ALLOWLIST": "<chosen provider/model>",
        "PI_DELEGATE_RUN_DURATION_MS": "150000",
        "PI_DELEGATE_RUN_TURNS": "25",
        "PI_DELEGATE_STALL_MS": "120000",
        "PI_DELEGATE_STRICT_SCOPE": "1"
      },
      "timeoutSeconds": 1800
    }
  }
}
```

Notes:
- Keep `PI_DELEGATE_RUN_DURATION_MS` at `150000` (2.5 min) so single-shot `run` calls finish cleanly under Antigravity's `180s` MCP call timeout.
- Never paste API keys into `mcp_config.json`; Pi reads credentials from `~/.pi/agent/auth.json` or your shell environment.
- If the user wants read-only delegation only, set `"PI_DELEGATE_ALLOW_WRITE": "0"`.

---

## Step 4: Install and Enable the `pi-delegate` Plugin

Copy this skill's bundled `plugin/` directory to `~/.gemini/config/plugins/pi-delegate/`:

```bash
mkdir -p ~/.gemini/config/plugins/pi-delegate
cp -R "<skill-dir>/plugin/." ~/.gemini/config/plugins/pi-delegate/
chmod +x ~/.gemini/config/plugins/pi-delegate/hooks/agy-claude-delegation.py
```

If the user opted **out** of the Claude `PreInvocation` hook, remove `~/.gemini/config/plugins/pi-delegate/hooks.json` and `~/.gemini/config/plugins/pi-delegate/hooks/`.

If the user's chosen worker model does **not** support `thinking: "max"`, update the `thinking` line in `~/.gemini/config/plugins/pi-delegate/rules/AGENTS.md` to match their model (or remove `thinking` from the cheatsheet examples).

Validate and enable the plugin:

```bash
agy plugin validate ~/.gemini/config/plugins/pi-delegate
agy plugin enable pi-delegate
```

---

## Step 5: Verify End-to-End

Run these checks and confirm every one passes before reporting success:

```bash
agy plugin list --json
agy mcp list
```

Expected:
- `pi-delegate` appears enabled with `rules: ["AGENTS.md"]` (and `hooks: ["claude-delegation"]` if enabled).
- `pi` appears in `agy mcp list` without errors.
- Optional hook smoke test:
  ```bash
  printf '{"modelName":"claude-sonnet","conversationId":"smoke-test","invocationNum":1}\n' \
    | python3 ~/.gemini/config/plugins/pi-delegate/hooks/agy-claude-delegation.py
  ```
  Should output JSON containing `injectSteps`. Running the same command with `"modelName":"gemini-pro"` should output `{}`.
- In a fresh `agy` session, run a quick read-only `pi` probe (`call_mcp_tool(ServerName="pi", ToolName="run", ...)` listing the current directory) to confirm the MCP server and worker model respond.

---

## Uninstall / Disable

```bash
agy plugin disable pi-delegate
rm -rf ~/.gemini/config/plugins/pi-delegate
# Optionally remove the "pi" entry from ~/.gemini/config/mcp_config.json
```
