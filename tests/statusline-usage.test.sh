#!/bin/bash
set -euo pipefail
export HOME=$(mktemp -d)
trap 'rm -rf "$HOME"' EXIT
sed -n "/<< 'CLAUDESTATUSLINE'/,/^CLAUDESTATUSLINE$/p" install/ccc-provision-workstation.sh | sed '1d;$d' > "$HOME/status"
mkdir "$HOME/bin"
install -m 0755 install/ccc-usage-collect "$HOME/bin/ccc-usage-collect"
export PATH="$HOME/bin:$PATH"
run() { bash "$HOME/status" <<< "$1"; }
file=$HOME/.cache/ccc/claude-usage.json
echo '{"oauthAccount":{"accountUuid":"u-1","emailAddress":"a@b","organizationName":"Org"}}' > "$HOME/.claude.json"
[[ $(run '{}') != *5h:* && ! -e $file ]]
[[ -n $(run 'not json') ]]
line=$(run '{"rate_limits":{"five_hour":{"used_percentage":31,"resets_at":4102444800},"seven_day":{"used_percentage":81,"resets_at":4103049600}}}')
[[ $line == *'[5h:31% wk:81%!]'* ]]
jq -e '.five_hour.used==31 and .seven_day.used==81 and .account=={"uuid":"u-1","email":"a@b","org":"Org"}' "$file"
# Simultaneous idle sessions must not replace fresher windows on this account.
for used in 94 53 73 81; do
  run "{\"rate_limits\":{\"seven_day\":{\"used_percentage\":$used,\"resets_at\":4103049600}}}" >/dev/null &
done
wait
jq -e '.five_hour.used==31 and .seven_day.used==94' "$file"
repaint=$(run '{"rate_limits":{"seven_day":{"used_percentage":73,"resets_at":4103049600}}}')
[[ $repaint == *'[5h:31% wk:94%!]'* ]]
# A newer reset allows a lower percentage. Explicit API times take precedence.
run '{"rate_limits":{"seven_day":{"used_percentage":5,"resets_at":4103654400,"response_timestamp":1796900000}}}' >/dev/null
run '{"rate_limits":{"seven_day":{"used_percentage":98,"resets_at":4103654400,"response_timestamp":1796899999}}}' >/dev/null
jq -e '.seven_day.used==5 and .five_hour.used==31' "$file"
run '{"rate_limits":{"seven_day":{"used_percentage":3,"resets_at":4103654400,"response_timestamp":1796900001}}}' >/dev/null
jq -e '.seven_day.used==3 and .seven_day.seen_at==1796900001' "$file"
echo '{"oauthAccount":{"accountUuid":"other"}}' > "$HOME/.claude.json"
run '{"rate_limits":{"seven_day":{"used_percentage":1,"resets_at":4103049600}}}' >/dev/null
jq -e '.five_hour==null and .seven_day.used==1' "$file"
expired=$(run '{"rate_limits":{"five_hour":{"used_percentage":10,"resets_at":1}}}')
[[ $expired == *'5h:stale'* ]]
