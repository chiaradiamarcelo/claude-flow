#!/bin/bash
set -uo pipefail

assets="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/intent-viewer"
dir="${INTENT_VIEWER_DIR:-$HOME/.claude/intent-viewer}"

input="$(cat)"
event="$(jq -r '.hook_event_name // "UserPromptSubmit"' <<<"$input")"
if [ "$event" = "PostToolUse" ]; then
  [[ "$(jq -r '.tool_input.skill // ""' <<<"$input")" =~ (^|:)intent-and-goal$ ]] || exit 0
else
  [[ "$(jq -r '.prompt // ""' <<<"$input")" =~ ^[[:space:]]*/(claude-flow:)?intent-and-goal([[:space:]]|$) ]] || exit 0
fi

mkdir -p "$dir" && cp "$assets/viewer.html" "$dir/viewer.html" || exit 0
printf 'window.STATE = {"feature":"Starting intent & goal…","phase":1,"updatedAt":"%s"};\n' "$(date '+%Y-%m-%d %H:%M')" > "$dir/state.js"

url="file://$dir/viewer.html"
instructions="$(sed "s|{{STATE_FILE}}|$dir/state.js|g" "$assets/mirror.md")"
jq -n --arg url "$url" --arg event "$event" --arg ins "$instructions" \
  '{systemMessage: ("Live viewer: " + $url),
    hookSpecificOutput: {hookEventName: $event,
      additionalContext: ("A live viewer runs alongside this intent-and-goal run at " + $url + ". Start your next reply with one line giving that link so I can open it. Then follow these instructions:\n\n" + $ins)}}'
