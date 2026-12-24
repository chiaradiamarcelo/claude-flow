set -uo pipefail

hook="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/intent-viewer.sh"
viewer_dir="$(mktemp -d)"
trap 'rm -rf "$viewer_dir"' EXIT

pass=0
fail=0

prompt() {
  jq -nc --arg p "$1" '{hook_event_name: "UserPromptSubmit", prompt: $p}' \
    | INTENT_VIEWER_DIR="$viewer_dir" bash "$hook" 2>/dev/null
}

skill() {
  jq -nc --arg s "$1" '{hook_event_name: "PostToolUse", tool_name: "Skill", tool_input: {skill: $s}}' \
    | INTENT_VIEWER_DIR="$viewer_dir" bash "$hook" 2>/dev/null
}

check() {
  local label="$1" actual="$2" expected="$3"
  if [ "$actual" = "$expected" ]; then
    pass=$((pass + 1)); printf '  ok   %s\n' "$label"
  else
    fail=$((fail + 1)); printf '  FAIL %s — expected %s, got: %s\n' "$label" "$expected" "${actual:-<nothing>}"
  fi
}

link="Live viewer: file://$viewer_dir/viewer.html"

printf 'shows the viewer link when intent-and-goal starts\n'
check 'typed as a slash command'           "$(prompt '/intent-and-goal deposit money' | jq -r .systemMessage)" "$link"
check 'typed with the plugin prefix'       "$(prompt '/claude-flow:intent-and-goal x' | jq -r .systemMessage)" "$link"
check 'started by Claude as a skill'       "$(skill 'claude-flow:intent-and-goal' | jq -r .systemMessage)" "$link"
check 'declares the prompt event key'      "$(prompt '/intent-and-goal x' | jq -r .hookSpecificOutput.hookEventName)" 'UserPromptSubmit'
check 'declares the tool event key'        "$(skill 'intent-and-goal' | jq -r .hookSpecificOutput.hookEventName)" 'PostToolUse'
check 'points the session at the state file' \
  "$(prompt '/intent-and-goal x' | jq -r .hookSpecificOutput.additionalContext | grep -c "$viewer_dir/state.js")" '1'

printf 'sets up the viewer directory\n'
prompt '/intent-and-goal x' >/dev/null
check 'copies the viewer page'             "$(test -f "$viewer_dir/viewer.html" && echo yes)" 'yes'
check 'resets the state for the new run'   "$(grep -c 'Starting intent & goal' "$viewer_dir/state.js")" '1'

printf 'stays silent otherwise\n'
check 'a plain prompt'                     "$(prompt 'fix the flaky test')" ''
check 'a prompt mentioning the skill later' "$(prompt 'later run /intent-and-goal')" ''
check 'a longer command name'              "$(prompt '/intent-and-goals x')" ''
check 'another skill'                      "$(skill 'claude-flow:testing')" ''

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
