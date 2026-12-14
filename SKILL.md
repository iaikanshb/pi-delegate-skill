---
name: pi-delegate-skill
description: >-
  Install, configure, or update the Hybrid Delegation setup across Google
  Antigravity (agy), Claude Code (claude), and OpenAI Codex CLI (codex) using
  pi-durabletask-mcp. Use when a user on a $20/mo frontier subscription (Google
  AI Pro, Claude Pro, or ChatGPT Plus) wants their frontier model to act as the
  conductor while delegating repo discovery, audits, and bounded write slices to
  a cheap, high-volume Pi worker (e.g. OpenCode Go, CommandCode Go, DeepSeek
  Flash).
---

# Frontier + Pi Hybrid Delegation Installer

Sets up a two-tier workflow for **Google Antigravity (`agy`)**, **Claude Code (`claude`)**, and **OpenAI Codex CLI (`codex`)**:

- **Conductor ($20/mo Frontier Sub — Google AI Pro, Claude Pro, or ChatGPT Plus):** architecture, task contracts, synthesis, UI/copy, `git diff` + final verification, and privileged/destructive commands.
- **Field-Tech (Cheap, High-Volume Worker Sub via `pi-durabletask-mcp`):** multi-file repo exploration, shell/log probing, bulk audits, and bounded test-gated implementation slices (`<=3` files per worker) on fast, high-volume models (e.g. **OpenCode Go**, **CommandCode Go**, or similar plans running **DeepSeek Flash**).

This repository bundles:
- `plugin/` — native Antigravity plugin (`plugin.json`, `rules/AGENTS.md`, `hooks.json`, `hooks/agy-claude-delegation.py`)
- `templates/antigravity/` — `~/.gemini/config/mcp_config.json` snippet
- `templates/claude-code/` — `~/.claude.json` MCP snippet + `~/.claude/CLAUDE.md` policy block
- `templates/codex/` — `~/.codex/config.toml` MCP snippet + `~/.codex/AGENTS.md` policy block

---

## Step 1: Detect Installed Harnesses & Verify Prerequisites

Check which conductor CLI(s) and worker prerequisites are installed:

```bash
for bin in agy claude codex node npm pi pi-durabletask-mcp; do
  printf '%-20s %s\n' "$bin" "$(command -v "$bin" || echo MISSING)"
done
```

1. **At least one conductor CLI:** `agy` (Google AI Pro), `claude` (Claude Pro/Max), or `codex` (ChatGPT Plus/Pro).
2. **Pi coding agent (`pi`):** Required by `pi-durabletask-mcp`, authenticated with your worker provider in `~/.pi/agent/auth.json` or via environment variables (e.g. OpenCode Go, CommandCode Go, OpenRouter, or any Pi-supported provider).
3. **`pi-durabletask-mcp >= 0.7.12`:** Install or upgrade globally if missing or older than `0.7.12` (versions `>= 0.7.12` handle `$HOME` and `/` working directories natively):
   ```bash
   npm install -g pi-durabletask-mcp@latest
   ```
   Resolve the binary with `command -v pi-durabletask-mcp`. If npm's global bin directory is not on non-interactive `PATH`, write the resolved absolute path into the MCP config.

---

## Step 2: Confirm Target Harness(es) & Worker Model

Ask the user (skip any already specified):

1. **Which conductor(s) to configure?** (Default to all detected from `agy`, `claude`, `codex`.)
2. **Worker `provider/model`** (must be configured in Pi), e.g.:
   - `opencode-go/deepseek-v4.1-flash`
   - `<commandcode-go-provider>/<fast-model>`
   - Any other high-volume `provider/model` in their Pi config
3. **If configuring Antigravity (`agy`):** enable the model-aware Claude `PreInvocation` hook? (Default: yes — injects a once-per-conversation delegation reminder only when `modelName` matches Claude; passes `{}` for Gemini.)

---

## Step 3: Configure Selected Harness(es)

Notes common to all harnesses:
- Set both `PI_DELEGATE_MODEL` and `PI_DELEGATE_MODEL_ALLOWLIST` to the chosen `provider/model`.
- Keep `PI_DELEGATE_RUN_DURATION_MS=150000` (2.5 min) so single-shot `run` calls finish cleanly under MCP tool timeouts.
- Never paste API keys into MCP configs; Pi reads credentials from `~/.pi/agent/auth.json` or your shell environment.
- For read-only delegation only, set `PI_DELEGATE_ALLOW_WRITE=0`.
- If the chosen worker model does **not** support `thinking: "max"`, update or remove `thinking` in the installed rules file.

### A. Google Antigravity (`agy`)

1. **MCP server:** Merge `templates/antigravity/mcp_config.snippet.json` into `~/.gemini/config/mcp_config.json` (preserve existing `mcpServers` entries; keep `"timeoutSeconds": 1800`).
2. **Plugin (always-on rules + optional Claude hook):**
   ```bash
   mkdir -p ~/.gemini/config/plugins/pi-delegate
   cp -R "<skill-dir>/plugin/." ~/.gemini/config/plugins/pi-delegate/
   chmod +x ~/.gemini/config/plugins/pi-delegate/hooks/agy-claude-delegation.py
   ```
   If the user declined the Claude hook, delete `~/.gemini/config/plugins/pi-delegate/hooks.json` and `~/.gemini/config/plugins/pi-delegate/hooks/`.
3. **Validate & enable:**
   ```bash
   agy plugin validate ~/.gemini/config/plugins/pi-delegate
   agy plugin enable pi-delegate
   ```

### B. Claude Code (`claude`)

1. **MCP server:** Merge `templates/claude-code/mcp_config.snippet.json` into `~/.claude.json` under `mcpServers` (or register with `claude mcp add --transport stdio --scope user pi ... -- pi-durabletask-mcp`).
2. **Tool timeout:** Ensure `MCP_TOOL_TIMEOUT` is at least `300000` (ms) in `~/.claude/settings.json` (`"env": { "MCP_TOOL_TIMEOUT": "300000" }`) or the user's shell so `150s` `run`/`wait` calls never time out prematurely.
3. **Always-on rules:** Append `templates/claude-code/CLAUDE.md` to `~/.claude/CLAUDE.md` (avoid duplicating if a `## Hybrid Delegation Policy` section already exists).

### C. OpenAI Codex CLI (`codex`)

1. **MCP server:** Merge `templates/codex/config.snippet.toml` into `~/.codex/config.toml` (keep `startup_timeout_sec = 30` and `tool_timeout_sec = 300`, since Codex defaults to `60s`).
2. **Always-on rules:** Append `templates/codex/AGENTS.md` to `~/.codex/AGENTS.md` (avoid duplicating if a `## Hybrid Delegation Policy` section already exists).

---

## Step 4: Verify End-to-End

Run the checks for each configured harness before reporting success:

- **Antigravity:**
  ```bash
  agy plugin list --json
  agy mcp list
  ```
  Confirm `pi-delegate` is enabled (`rules: ["AGENTS.md"]`, plus `hooks: ["claude-delegation"]` if enabled) and `pi` appears in `agy mcp list`.
- **Claude Code:**
  ```bash
  claude mcp list
  ```
  Confirm `pi` is registered and `~/.claude/CLAUDE.md` contains the `Hybrid Delegation Policy` section.
- **Codex CLI:**
  ```bash
  codex mcp list
  ```
  Confirm `pi` is listed with `tool_timeout_sec = 300` in `~/.codex/config.toml` and `~/.codex/AGENTS.md` contains the `Hybrid Delegation Policy` section.
- **Smoke test:** In a fresh conductor session, run a quick read-only `pi` `run` probe listing the current directory to confirm the MCP server and worker model respond.

---

## Uninstall / Disable

- **Antigravity:** `agy plugin disable pi-delegate && rm -rf ~/.gemini/config/plugins/pi-delegate` (and optionally remove `"pi"` from `~/.gemini/config/mcp_config.json`).
- **Claude Code:** `claude mcp remove pi` and remove the `## Hybrid Delegation Policy` block from `~/.claude/CLAUDE.md`.
- **Codex CLI:** Remove `[mcp_servers.pi]` from `~/.codex/config.toml` and the `## Hybrid Delegation Policy` block from `~/.codex/AGENTS.md`.
