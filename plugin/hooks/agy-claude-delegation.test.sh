#!/bin/sh
# Regression check for the Claude-only delegation injection hook.
# Pure stdin/stdout assertions: no agy process, no model call.
set -u
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
H="${HOOK_PATH:-$SCRIPT_DIR/agy-claude-delegation.py}"
export HOME="/tmp/agy-claude-delegation-test-home-$$"
rm -rf "$HOME"; mkdir -p "$HOME"
fail=0

run() { printf '%s' "$1" | python3 "$H"; }

expect_empty() {
  out=$(run "$2")
  if [ "$out" = "{}" ]; then printf 'ok    %s\n' "$1"; else printf 'FAIL  %s -> %s\n' "$1" "$out"; fail=1; fi
}
expect_inject() {
  out=$(run "$2")
  case $out in
    *'"systemMessage"'*) printf 'ok    %s\n' "$1" ;;
    *) printf 'FAIL  %s -> %s\n' "$1" "$out"; fail=1 ;;
  esac
}

P() { printf '{"hookEventName":"%s","modelName":"%s","conversationId":"%s"}' "$1" "$2" "$3"; }

expect_empty  "gemini  PreInvocation           " "$(P PreInvocation gemini-3-pro conv-g1)"
expect_empty  "gemini  PreToolUse               " "$(P PreToolUse gemini-3-pro conv-g1)"
expect_inject "claude  PreInvocation (first)   " "$(P PreInvocation claude-sonnet-4 conv-c1)"
expect_empty  "claude  PreInvocation (repeat)   " "$(P PreInvocation claude-sonnet-4 conv-c1)"
expect_inject "claude  new conversation         " "$(P PreInvocation claude-opus-4 conv-c2)"
expect_empty  "claude  PreToolUse               " "$(P PreToolUse claude-sonnet-4 conv-c3)"
expect_empty  "gpt-oss PreInvocation            " "$(P PreInvocation gpt-oss-120b conv-o1)"
expect_empty  "empty stdin                      " ""
expect_empty  "malformed json                   " "not json"
expect_empty  "traversal conversationId         " '{"hookEventName":"PreInvocation","modelName":"claude-sonnet-4","conversationId":"../escape"}'
expect_empty  "missing conversationId           " '{"hookEventName":"PreInvocation","modelName":"claude-sonnet-4"}'
expect_empty  "modelName missing                " '{"hookEventName":"PreInvocation","conversationId":"conv-x"}'

if [ -e "$HOME/../escape" ]; then echo "FAIL  traversal wrote outside marker dir"; fail=1; fi
if ls "$HOME"/.local/state/agy-claude-delegation/ 2>/dev/null | grep -qv '^conv-c[12]$'; then
  echo "FAIL  unexpected marker files: $(ls "$HOME"/.local/state/agy-claude-delegation/)"; fail=1
else
  echo "ok    markers exactly: $(ls "$HOME"/.local/state/agy-claude-delegation/ 2>/dev/null | tr '\n' ' ')"
fi
rm -rf "$HOME"
[ "$fail" -eq 0 ] && echo "PASS" || echo "FAILURES PRESENT"
exit "$fail"
