// Exercise the shipping store with reordered, repeated authoritative rows.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const {createRequire} = require('node:module');
const load = createRequire(path.resolve(__dirname, '../../../os_frontend/package.json'));
const ts = load('typescript');
const target = path.resolve(__dirname, '../../../os_frontend/src/components/notices.ts');
const common = ts.transpileModule(fs.readFileSync(target,'utf8'), {compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}});
const exportsFromSource = {};
new Function('require','exports',common.outputText)(load,exportsFromSource);
const store = new exportsFromSource.NoticeStore();
const row = seq => ({seq,run:'fixture-'+seq,kind:'completed',at:100});
store.receive({cursor:3,items:[row(3),row(1),row(2),row(3)],external:[]});
const expected=['event-3','event-2','event-1'];
const observed=store.snapshot().map(x=>x.id);
const report={expected,observed,latest:store.latest.id,cursor:store.cursor};
store.dismiss('event-2');
store.receive({cursor:2,items:[row(2),row(1)],external:[]});
report.dismissedStaysDismissed=!store.snapshot().some(x=>x.id==='event-2');
const arm=process.argv[2];
assert.ok(['before','after'].includes(arm));
fs.writeFileSync(path.join(__dirname,'notice-order-'+arm+'.json'),JSON.stringify(report,null,2)+'\n');
assert.deepEqual(observed,expected);
assert.equal(report.latest,'event-3');
assert.equal(report.cursor,3);
assert.ok(report.dismissedStaysDismissed);

const bounded = new exportsFromSource.NoticeStore();
let updates = 0;
const unsubscribe = bounded.subscribe(() => updates++);
bounded.receive({cursor:4,items:[row(4)],external:[{...row(4),external:true}]});
assert.deepEqual(new Set(bounded.snapshot().map(r => r.id)),new Set(['event-4','external-4']));
unsubscribe();
for (let n=5; n<=100; n++) bounded.receive({cursor:n,items:[row(n)],external:[]});
assert.equal(updates,1);
assert.equal(bounded.snapshot().length,64);
assert.equal(bounded.snapshot()[0].id,'event-100');
assert.equal(bounded.snapshot().at(-1).id,'event-37');
assert.equal(bounded.cursor,100);
const owner = new exportsFromSource.NoticeStore();
assert.deepEqual(owner.snapshot(),[]);
fs.writeFileSync(path.join(__dirname,'notice-behavior.json'),JSON.stringify({
  independentStreams:true, ownerStartsEmpty:true, retained:bounded.snapshot().length,
  updatesAfterUnsubscribe:updates-1, newest:100, oldestRetained:37
},null,2)+'\n');
