# agy-pi-delegate

A **Hybrid Delegation** setup for **Google Antigravity (`agy`)** users with **Google AI Pro**, pairing Antigravity's flagship models (Gemini / Claude) as the **Conductor** with a fast, cheap **Pi Field-Tech** worker over [`pi-durabletask-mcp`](https://github.com/Nyarlathoteppppp/pi-durabletask-mcp).

## Why?

Google AI Pro gives you Antigravity with top-tier reasoning models, but spending conductor turns reading 40 files, grepping logs, or making routine bounded edits burns quota and context fast.

This setup splits the work cleanly:

| Role | Runs on | Owns |
| --- | --- | --- |
| **Conductor (Brain, Eyes & Voice)** | Antigravity (Gemini / Claude) | Architecture, task contracts, synthesis, UI/copy, `git diff` + final verification, privileged/destructive commands |
| **Field-Tech (Worker)** | Pi via `pi-durabletask-mcp` (any model: `opencode-go/deepseek-v4.1-flash`, OpenRouter, Gemini Flash, local, etc.) | Open-ended repo discovery, shell/log probing, bulk audits, bounded test-gated edits (`<=3` files/worker) |

### Key patterns baked into the policy
- **Per-message router & hard 3-turn ceiling:** Anything uncertain or `>3` turns (`>~300` lines) goes to Pi on turn 1.
- **Inline Evidence Packs (<9 KB):** Pi returns dense, verbatim `file:line` quotes and exact command outputs so the conductor synthesizes immediately without re-reading every file.
- **Timeout-safe MCP calls:** Uses `150s` `run`/`wait` windows to stay cleanly under Antigravity's `180s` MCP call timeout.
- **Model-aware Claude hook:** Antigravity rules apply to every model globally; the bundled `PreInvocation` hook (`plugin/hooks/agy-claude-delegation.py`) inspects `modelName` and injects a once-per-conversation delegation reminder when Claude is active (zero-overhead `{}` passthrough for non-Claude models).

---

## Prerequisites

1. **Google AI Pro** with Antigravity (`agy`) installed.
2. **Node.js / npm** and **`pi-durabletask-mcp >= 0.7.12`**:
   ```bash
   npm install -g pi-durabletask-mcp@latest
   ```
   *(Version `>= 0.7.12` handles `$HOME` and `/` working directories natively—no wrapper script needed.)*
3. **Pi CLI** configured with your chosen worker provider/model (e.g. `opencode-go/deepseek-v4.1-flash`, OpenRouter, Gemini Flash, etc.) via `~/.pi/agent/auth.json` or environment variables.

---

## Quick Install (as an Agent Skill)

Install the skill with `npx skills` (or clone into `~/.agents/skills/agy-pi-delegate/` or `~/.gemini/config/skills/agy-pi-delegate/`):

```bash
npx skills add iaikanshb/agy-pi-delegate
```

Then open Antigravity (`agy`) and say:

> *"Set up `agy-pi-delegate` using `<your-provider/model>`."*

Antigravity will follow [`SKILL.md`](./SKILL.md) to merge the MCP config, install and validate the `pi-delegate` plugin, configure the Claude hook, and verify the setup.

---

## Manual Install

1. **Merge [`templates/mcp_config.snippet.json`](./templates/mcp_config.snippet.json)** into `~/.gemini/config/mcp_config.json` and set `PI_DELEGATE_MODEL` and `PI_DELEGATE_MODEL_ALLOWLIST` to your worker model.
2. **Install the plugin:**
   ```bash
   mkdir -p ~/.gemini/config/plugins/pi-delegate
   cp -R plugin/. ~/.gemini/config/plugins/pi-delegate/
   chmod +x ~/.gemini/config/plugins/pi-delegate/hooks/agy-claude-delegation.py
   agy plugin validate ~/.gemini/config/plugins/pi-delegate
   agy plugin enable pi-delegate
   ```
3. **Verify:**
   ```bash
   agy plugin list --json
   agy mcp list
   ```

---

## Repository Layout

```text
.
├── SKILL.md                             # Agent Skill runbook for automated setup
├── README.md
├── LICENSE                              # MIT
├── templates/
│   └── mcp_config.snippet.json          # ~/.gemini/config/mcp_config.json snippet
└── plugin/                              # Native Antigravity plugin
    ├── plugin.json
    ├── hooks.json
    ├── hooks/
    │   └── agy-claude-delegation.py     # Model-aware PreInvocation hook for Claude
    └── rules/
        └── AGENTS.md                    # Always-on Hybrid Delegation Policy
```

## Credits

- Built on top of [`pi-durabletask-mcp`](https://github.com/Nyarlathoteppppp/pi-durabletask-mcp) by [@Nyarlathoteppppp](https://github.com/Nyarlathoteppppp).

## License

[MIT](./LICENSE)
