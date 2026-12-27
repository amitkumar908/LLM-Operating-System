import assert from 'node:assert/strict';
import test from 'node:test';
import {registry,ranked,score,normalize} from '../src/components/commands.ts';

function fixture(canCreate=true){
  const calls=[];
  const action=name=>value=>calls.push([name,value]);
  const commands=registry({canCreate,app:action('app'),settings:action('settings'),newChat:action('new'),
    search:action('search'),help:action('help'),pending:action('pending'),history:action('history'),status:()=>undefined});
  return {calls,commands};
}
test('stable identifiers and aliases select one registered handler',()=>{
  const {commands,calls}=fixture();
  assert.equal(new Set(commands.map(c=>c.id)).size,commands.length);
  for(const [term,id] of [['new chat','chat.new'],['start conversation','chat.new'],['open documents','app.Files'],
    ['find files','search.files'],['check running tasks','tasks.running'],['view approvals','app.Approvals'],
    ['model configuration','settings.AI models'],['change theme','settings.Appearance']]){
    assert.equal(ranked(commands,term)[0].id,id);
  }
  assert.equal(calls.length,0);
  ranked(commands,'model configuration')[0].activate();
  assert.deepEqual(calls,[['settings','AI models']]);
  assert.equal(ranked(fixture(false).commands,'start conversation').length,0);
});
test('exact, prefix, word and substring have deterministic precedence',()=>{
  const terms=['community files','profiles','file','files'];
  const sorted=terms.slice().sort((a,b)=>score(a,[],'file')-score(b,[],'file'));
  assert.deepEqual(sorted,['file','files','community files','profiles']);
  assert.equal(score('क्षेत्र रिपोर्ट',[],'रिपो'),4);
  assert.equal(normalize(' ＦＩＬＥＳ  '),'files');
});
test('local ranking stays within the roadmap latency budget',()=>{
  const {commands}=fixture();
  const times=[];
  for(let i=0;i<300;i++){
    const start=performance.now();ranked(commands,'con');times.push(performance.now()-start);
  }
  const p95=times.sort((a,b)=>a-b)[284];
  console.log('Local command ranking p95 (ms)',p95.toFixed(3));
  assert.ok(p95<100);
});
