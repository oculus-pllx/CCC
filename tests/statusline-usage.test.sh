#!/bin/bash
set -euo pipefail
export HOME=$(mktemp -d)
trap 'rm -rf "$HOME"' EXIT
sed -n "/<< 'CLAUDESTATUSLINE'/,/^CLAUDESTATUSLINE$/p" install/ccc-provision-workstation.sh | sed '1d;$d' > "$HOME/status"
run() { bash "$HOME/status" <<< "$1"; }
file=$HOME/.cache/ccc/claude-usage.json
echo '{"oauthAccount":{"accountUuid":"u-1","emailAddress":"a@b","organizationName":"Org"}}' > "$HOME/.claude.json"
[[ $(run '{}') != *5h:* && ! -e $file ]]
[[ -n $(run 'not json') ]]
line=$(run '{"rate_limits":{"five_hour":{"used_percentage":31,"resets_at":1796505000},"seven_day":{"used_percentage":81,"resets_at":1796893200}}}')
[[ $line == *'[5h:31% wk:81%!]'* ]]
jq -e '.five_hour.used==31 and .seven_day.used==81 and .account=={"uuid":"u-1","email":"a@b","org":"Org"}' "$file"
