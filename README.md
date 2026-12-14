# pi-delegate-skill

**Stretch your $20/mo frontier AI subscription without burning quota on grunt work.**

A **Hybrid Delegation** skill and configuration bundle for **Google Antigravity (`agy`)**, **Claude Code (`claude`)**, and **OpenAI Codex CLI (`codex`)**, powered by [`pi-durabletask-mcp`](https://github.com/Nyarlathoteppppp/pi-durabletask-mcp).

---

## The Stack: $20 Frontier Brain + Cheap High-Volume Worker

$20/mo frontier subscriptions (**Google AI Pro**, **Claude Pro**, **ChatGPT Plus**) give you flagship reasoning models—but their rate limits and usage caps disappear fast when you spend frontier turns grepping 40 files, reading logs, or making routine bounded edits.

Pair your $20/mo frontier sub with a **cheap, high-volume worker subscription** (such as **OpenCode Go**, **CommandCode Go**, or similar high-throughput plans running fast models like **DeepSeek Flash**) and split the work cleanly:

| Role | Subscription / Model | Owns |
| --- | --- | --- |
| **Conductor (Brain, Eyes & Voice)** | **$20/mo Frontier Sub** — Google AI Pro (`agy`), Claude Pro (`claude`), or ChatGPT Plus (`codex`) | Architecture, task contracts, diagnosis synthesis, UI/copy, `git diff` + final verification, privileged/destructive commands |
| **Field-Tech (Worker)** | **Cheap High-Volume Worker Sub** — e.g. OpenCode Go, CommandCode Go, or similar running fast models like DeepSeek Flash via `pi-durabletask-mcp` | Open-ended repo discovery, shell/log probing, bulk audits, bounded test-gated edits (`<=3` files per worker) |

### Key patterns baked into the policy
- **Per-message router & hard 3-turn ceiling:** Anything uncertain or `>3` turns (`>~300` lines) goes to Pi on turn 1.
- **Compact Evidence Packs (<9 KB):** Pi returns dense, verbatim `file:line` quotes and exact command outputs so your frontier model synthesizes immediately without re-reading every file.
- **Timeout-safe MCP windows:** Uses `150s` `run`/`wait` windows so single-shot probes and long jobs never hit conductor MCP timeouts.
- **Bounded write slices + conductor sign-off:** Workers edit `<=3` files per slice and run a pass/fail check; your frontier model always inspects `git diff` and verifies before reporting done.
- **Model-aware Claude hook (Antigravity):** Antigravity mixes Gemini and Claude under one config; the bundled `PreInvocation` hook (`plugin/hooks/agy-claude-delegation.py`) injects a once-per-conversation delegation reminder when Claude is active and passes `{}` for Gemini.

---

## Benchmark: Vanilla Frontier vs. Hybrid (`agy + pi`)

Paired A/B evaluation on 4 multi-file **SWE-bench Verified** tasks (`psf/requests`, `pydata/xarray`, `pylint-dev/pylint`), graded deterministically via SWE-bench's hidden `test_patch` + `pytest`, with exact conductor token counts parsed from `transcript.jsonl` (conductor: Antigravity Gemini 4 Neon Medium; worker: `opencode-go/deepseek-v4.1-flash` with `thinking=max`). See [`bench/`](./bench/README.md) to reproduce.

| Task | Difficulty | Vanilla `agy` | Hybrid `agy + pi` | Frontier Total Tokens | Frontier Non-Cached | Frontier Turns |
| --- | :---: | :---: | :---: | ---: | ---: | ---: |
| `psf__requests-6028` | 15m–1h | **PASS** (17/17) | **PASS** (17/17) | 584K → 164K (**-72.0%**) | 76.0K → 56.5K (**-25.6%**) | 19 → 7 (**-63%**) |
| `pydata__xarray-3095` | 15m–1h | **PASS** (16/16) | **PASS** (16/16) | 1.18M → 334K (**-71.8%**) | 111.5K → 73.3K (**-34.2%**) | 28 → 11 (**-61%**) |
| `pylint-dev__pylint-6386` | 15m–1h | **PASS** (8/8) | **PASS** (8/8) | 2.12M → 629K (**-70.3%**) | 155.7K → 104.6K (**-32.8%**) | 42 → 20 (**-52%**) |
| `pylint-dev__pylint-4551` | 1–4h | FAIL (11/18) | FAIL (10/18) | 2.66M → 758K (**-71.5%**) | 209.4K → 127.8K (**-39.0%**) | 42 → 16 (**-62%**) |
| **Total (4 paired)** | | **3 / 4** | **3 / 4** | **6.54M → 1.89M (-71.2%)** | **553K → 362K (-34.4%)** | **131 → 54 (-58.8%)** |

- **Quality parity:** Matched Vanilla `agy` (**3/4 vs. 3/4** Pass@1).
- **Frontier savings:** **-71.2% total frontier tokens** (70.3%–72.0% across every task), **-34.4% non-cached frontier tokens**, and **-58.8% fewer frontier turns** at ~16% wall-clock overhead (20.0m → 23.2m).

---

## Supported Harnesses

| Harness | Frontier Sub | MCP Config | Always-On Rules |
| --- | --- | --- | --- |
| **Google Antigravity (`agy`)** | Google AI Pro ($20/mo) | `~/.gemini/config/mcp_config.json` | `~/.gemini/config/plugins/pi-delegate/rules/AGENTS.md` (+ optional Claude hook) |
| **Claude Code (`claude`)** | Claude Pro ($20/mo) | `~/.claude.json` (`MCP_TOOL_TIMEOUT=300000`) | `~/.claude/CLAUDE.md` |
| **OpenAI Codex CLI (`codex`)** | ChatGPT Plus ($20/mo) | `~/.codex/config.toml` (`tool_timeout_sec = 300`) | `~/.codex/AGENTS.md` |

---

## Prerequisites

1. **One (or more) conductor CLIs:** `agy`, `claude`, or `codex`.
2. **Node.js / npm** and **`pi-durabletask-mcp >= 0.7.12`**:
   ```bash
   npm install -g pi-durabletask-mcp@latest
   ```
   *(Version `>= 0.7.12` handles `$HOME` and `/` working directories natively—no wrapper script needed.)*
3. **Pi CLI** authenticated with your cheap high-volume worker provider (e.g. OpenCode Go, CommandCode Go, OpenRouter, etc. running DeepSeek Flash or another fast worker model) via `~/.pi/agent/auth.json` or environment variables.

---

## Quick Install (as an Agent Skill)

Install the skill across Antigravity, Claude Code, and/or Codex:

```bash
npx skills add iaikanshb/pi-delegate-skill
```

Then open your agent (`agy`, `claude`, or `codex`) and say:

> *"Set up `pi-delegate-skill` using `<your-provider/model>`."*

Your agent will follow [`SKILL.md`](./SKILL.md) to detect your installed harness(es), configure the `pi` MCP server with safe timeouts, install the always-on delegation policy, and verify the setup.

---

## Manual Install

### Google Antigravity (`agy`)
1. Merge [`templates/antigravity/mcp_config.snippet.json`](./templates/antigravity/mcp_config.snippet.json) into `~/.gemini/config/mcp_config.json` and set `PI_DELEGATE_MODEL` / `PI_DELEGATE_MODEL_ALLOWLIST`.
2. Install and enable the plugin:
   ```bash
   mkdir -p ~/.gemini/config/plugins/pi-delegate
   cp -R plugin/. ~/.gemini/config/plugins/pi-delegate/
   chmod +x ~/.gemini/config/plugins/pi-delegate/hooks/agy-claude-delegation.py
   agy plugin validate ~/.gemini/config/plugins/pi-delegate
   agy plugin enable pi-delegate
   ```

### Claude Code (`claude`)
1. Merge [`templates/claude-code/mcp_config.snippet.json`](./templates/claude-code/mcp_config.snippet.json) into `~/.claude.json` and set `PI_DELEGATE_MODEL` / `PI_DELEGATE_MODEL_ALLOWLIST`.
2. Set `MCP_TOOL_TIMEOUT=300000` in `~/.claude/settings.json` (`"env"`) or your shell.
3. Append [`templates/claude-code/CLAUDE.md`](./templates/claude-code/CLAUDE.md) to `~/.claude/CLAUDE.md`.

### OpenAI Codex CLI (`codex`)
1. Merge [`templates/codex/config.snippet.toml`](./templates/codex/config.snippet.toml) into `~/.codex/config.toml` and set `PI_DELEGATE_MODEL` / `PI_DELEGATE_MODEL_ALLOWLIST`.
2. Append [`templates/codex/AGENTS.md`](./templates/codex/AGENTS.md) to `~/.codex/AGENTS.md`.

---

## Repository Layout

```text
.
├── SKILL.md                                  # Multi-harness Agent Skill installer
├── README.md
├── LICENSE                                   # MIT
├── plugin/                                   # Native Antigravity plugin
│   ├── plugin.json
│   ├── hooks.json
│   ├── hooks/
│   │   └── agy-claude-delegation.py          # Model-aware PreInvocation hook for Claude
│   └── rules/
│       └── AGENTS.md                         # Antigravity delegation policy
└── templates/
    ├── antigravity/
    │   └── mcp_config.snippet.json
    ├── claude-code/
    │   ├── CLAUDE.md
    │   └── mcp_config.snippet.json
    └── codex/
        ├── AGENTS.md
        └── config.snippet.toml
```

## Credits

- Built on top of [`pi-durabletask-mcp`](https://github.com/Nyarlathoteppppp/pi-durabletask-mcp) by [@Nyarlathoteppppp](https://github.com/Nyarlathoteppppp).

## License

[MIT](./LICENSE)
