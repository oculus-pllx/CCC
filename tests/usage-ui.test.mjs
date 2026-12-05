import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const ctx = {};
const source = fs.readFileSync('container-code-companion/web/app.js','utf8').split('\nloadTheme();')[0];
vm.runInNewContext(source, ctx);
const now = 1796893200 - 1800;
const window = {seen_at:now-720, used:71, resets_at:1796893200};
assert.match(ctx.formatUsageCell(window,now), /71% used · resets Thu 4:00 AM ET · 12 min ago/);
assert.equal(ctx.formatUsageCell(null,now), 'no data');
assert.match(ctx.formatUsageCell({...window, stale:true},now), /stale/);
assert.match(ctx.formatUsageCell(window,1796893200), /reset since last reading/);
assert.equal(ctx.usageLevel({...window,used:75},'five_hour'), 'low');
assert.equal(ctx.usageLevel({...window,used:79},'weekly'), 'ok');
assert.equal(ctx.usageLevel({...window,used:80},'weekly'), 'low');
const line = ctx.formatUsageMiniLine('terminus',{claude:[{weekly:{...window,used:94}}],codex:null},now);
assert.match(line,/terminus.*Claude.*94%.*low.*Codex.*no data/);

const nowData = {generated_at:now, users:{'<test>':{claude:[{account:{email:'<account>'},seen_at:window.seen_at,weekly:window}],codex:null}}};
assert.match(ctx.usageMarkup(nowData,false,now), /&lt;account&gt;/);
assert.match(ctx.usageMarkup(nowData,true,now), /&lt;test&gt;/);
assert.equal(ctx.currentReading({seen_at:now-3601,five_hour:window},'five_hour',now).stale,true);
const manifest = JSON.parse(fs.readFileSync('container-code-companion/web/usage-manifest.webmanifest','utf8'));
assert.equal(manifest.scope,manifest.start_url);
assert.equal(manifest.display,'standalone');
for (const icon of manifest.icons) assert.ok(fs.statSync('container-code-companion/web'+icon.src).size);
