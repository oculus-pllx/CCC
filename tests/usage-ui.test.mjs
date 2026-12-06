import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const ctx = {};
const source = fs.readFileSync('container-code-companion/web/app.js','utf8').split('\nloadTheme();')[0];
vm.runInNewContext(source, ctx);
const now = 1796893200 - 1800;
const window = {seen_at:now-720, used:71, resets_at:1796893200};
assert.match(ctx.usageMeter({weekly:window},'weekly',now,'claude'), /71% used · High/);
assert.match(ctx.usageMeter(null,'weekly',now,'claude'), /no data/);
assert.match(ctx.usageMeter({weekly:{...window, stale:true}},'weekly',now,'codex'), /stale/);
assert.match(ctx.usageMeter({weekly:window},'weekly',1796893200,'claude'), /reset since last reading/);
for (const [used, band] of [[0,'ok'],[49,'ok'],[50,'high'],[89,'high'],[90,'critical'],[100,'critical']]) {
  assert.equal(ctx.usageLevel({...window,used}), band, String(used));
}
assert.equal(ctx.usageLevel(null), 'none');
assert.equal(ctx.usageLevel({...window,used:null}), 'none');
assert.equal(ctx.usageLevel({...window,stale:true}), 'high');

for (const mini of [false,true]) {
  const entry = {seen_at:window.seen_at, five_hour:{...window,used:49}, weekly:{...window,used:90,stale:true}};
  const markup = ctx.usageMarkup({users:{terminus:{claude:[entry],codex:entry}}},mini,now);
  assert.equal((markup.match(/<progress /g)||[]).length,4);
  for (const [used,label] of [[49,'OK'],[90,'Critical']]) {
    assert.ok(markup.includes('value="'+used+'"'));
    assert.match(markup,new RegExp(used+'% used[^<]*'+label));
  }
  assert.match(markup,/stale/i);
  assert.match(markup,/resets Thu 4:00 AM ET/);
  const empty = ctx.usageMarkup({users:{empty:{claude:[],codex:null}}},mini,now);
  assert.match(empty,/no data/);
  assert.doesNotMatch(empty,/<progress /);
}

const nowData = {generated_at:now, users:{'<test>':{claude:[{account:{email:'<account>'},seen_at:window.seen_at,weekly:window}],codex:null}}};
assert.match(ctx.usageMarkup(nowData,false,now), /&lt;account&gt;/);
assert.match(ctx.usageMarkup(nowData,true,now), /&lt;test&gt;/);
assert.equal(ctx.currentReading({seen_at:now-3601,five_hour:window},'five_hour',now).stale,true);
assert.equal(ctx.currentReading({seen_at:now-7200,five_hour:window},'five_hour',now,'claude').stale,false);
assert.equal(ctx.currentReading({weekly:window},'weekly',1796893200,'claude').stale,true);
const manifest = JSON.parse(fs.readFileSync('container-code-companion/web/usage-manifest.webmanifest','utf8'));
assert.equal(manifest.scope,manifest.start_url);
assert.equal(manifest.display,'standalone');
for (const icon of manifest.icons) assert.ok(fs.statSync('container-code-companion/web'+icon.src).size);

// Both windows share one stored display preference, including positions of hidden profiles.
const memory = new Map();
ctx.localStorage = {getItem:key=>memory.get(key) ?? null, setItem:(key,value)=>memory.set(key,value)};
const names = ['oculus','ollama','prime'];
let prefs = ctx.usagePreferences(names);
assert.equal(Array.from(prefs.order).join(','), names.join(','));
ctx.setUsageVisibility(prefs,'ollama',false);
ctx.saveUsagePreferences(prefs);
prefs = ctx.usagePreferences(['new',...names]);
assert.equal(Array.from(prefs.order).join(','),'oculus,ollama,prime,new');
assert.equal(Array.from(prefs.hidden).join(','),'ollama');
assert.equal(ctx.moveUsageProfile(prefs,'prime','ArrowUp'),1);
assert.equal(ctx.moveUsageProfile(prefs,'prime','ArrowUp'),0);
ctx.saveUsagePreferences(prefs);
assert.equal(Array.from(ctx.usagePreferences(names).order).filter(n=>names.includes(n)).join(','),'prime,ollama,oculus');
const profiles = {users:Object.fromEntries(names.map(name=>[name,{claude:[],codex:null}]))};
for(const mini of [false,true]){
  const html=ctx.usageMarkup(profiles,mini,now,prefs);
  assert.doesNotMatch(html,/data-usage-profile="ollama"/);
  assert.ok(html.indexOf('data-usage-profile="prime"')<html.indexOf('data-usage-profile="oculus"'));
  assert.match(html,/aria-label="Reorder prime"/);
}
ctx.setUsageVisibility(prefs,'ollama',true);
assert.equal(prefs.hidden.length,0);

// In browsers that deny writes but return null for reads, keep edits for the session.
ctx.localStorage = {getItem:()=>null,setItem:()=>{throw new Error('storage denied');}};
prefs = ctx.usagePreferences(names);
ctx.setUsageVisibility(prefs,'prime',false);
ctx.saveUsagePreferences(prefs);
assert.ok(ctx.usagePreferences(names).hidden.includes('prime'));

for (const mini of [false, true]) {
  const render = (name, claude, codex) => ctx.usageMarkup({users:{[name]:{claude,codex}}},mini,now);
  const empty = render('ollama', [], null);
  assert.match(empty, /no usage data \(Ollama\)/);
  assert.doesNotMatch(empty, /<progress /);
  assert.doesNotMatch(render('other', [], null), /Ollama/);
  const account = {seen_at:now, weekly:window};
  for (const html of [render('ollama', [account], null), render('ollama', [], account)]) {
    assert.doesNotMatch(html, /no usage data \(Ollama\)/);
    assert.match(html, /71% used/);
  }
}
