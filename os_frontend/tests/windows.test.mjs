import assert from 'node:assert/strict';
import {beforeEach, test} from 'node:test';
import {useWindowStore as store, activeWindow, boundsFor} from '../src/stores/windowStore.ts';

const state=store.getState;
const file=id=>state().open(id,{title:id,component:'FileViewer'});
const rect=id=>boundsFor(state().windows[id],state().host);
const saved=new Map();
Object.defineProperty(globalThis,'localStorage',{configurable:true,value:{
  getItem:key=>saved.get(key) ?? null, setItem:(key,value)=>saved.set(key,value)
}});
beforeEach(()=>{saved.clear();store.setState(store.getInitialState());});

test('one identity survives minimize, repeated opens and close',()=>{
  file('a'); file('b');
  state().minimize('b');
  assert.equal(activeWindow(state()),'a');
  file('b'); file('b');
  assert.deepEqual(state().stack,['a','b']);
  assert.equal(state().windows.b.minimized,false);
  state().close('b');state().close('b');state().activate('b');
  assert.equal(activeWindow(state()),'a');
  state().minimize('a');
  assert.equal(activeWindow(state()),undefined);
});
test('floating bounds survive snap, maximize, minimize and restore',()=>{
  file('a');state().move('a',100,55);state().resize('a',420,260);
  const original=rect('a');
  state().arrange('a','left');
  const snapped=rect('a');
  state().arrange('a','maximized');state().minimize('a');state().activate('a');
  assert.equal(rect('a').width,state().host.width);
  state().arrange('a',state().windows.a.beforeMaximize);
  assert.deepEqual(rect('a'),snapped);
  state().arrange('a','floating');
  assert.deepEqual(rect('a'),original);
});
test('host and validated floating bounds recover after zoom or shrink',()=>{
  file('a');state().move('a',99999,99999);
  assert.equal(rect('a').x+rect('a').width,960);
  state().resize('a',1,1);assert.equal(rect('a').width,320);
  state().resize('a',9000,9000);assert.equal(rect('a').y+rect('a').height,640);
  const before=rect('a');
  state().setHost(318,145);
  assert.deepEqual(rect('a'),{x:0,y:0,width:318,height:145});
  state().setHost(0,0);state().setHost(NaN,Infinity);
  assert.equal(state().host.width,318);
  state().setHost(960,640);assert.deepEqual(rect('a'),before);
  state().move('a',Infinity,NaN);state().resize('a',NaN,-50);
  assert.deepEqual(rect('a'),{x:0,y:0,width:320,height:200});
});
test('both halves cover an odd host and snapped windows reject manual movement',()=>{
  state().setHost(935,531); file('left');file('right');
  state().arrange('left','left');state().arrange('right','right');
  const prior=state();
  state().move('right',50,50);state().resize('right',400,300);
  assert.equal(state(),prior);
  assert.equal(rect('left').width,rect('right').x);
  assert.equal(rect('right').x+rect('right').width,935);
});
test('moving one of ten windows retains unrelated records and stacking order',()=>{
  for(let i=0;i<10;i++) file('file-'+i);
  const prior=state();
  for(let x=0;x<100;x++) state().move('file-9',x,40);
  assert.equal(state().stack,prior.stack);
  for(let i=0;i<9;i++) assert.equal(state().windows['file-'+i],prior.windows['file-'+i]);
  const end=state();
  state().activate('file-9');state().move('file-9',99,40);
  assert.equal(state(),end);
});

test('only an explicitly resized utility saves dimensions, scoped by app type',()=>{
  file('private title');state().resize('private title',450,310);
  assert.equal(saved.size,0);
  state().rememberSize('private title');
  assert.deepEqual([...saved],[['llmos.utility-size.FileViewer','[450,310]']]);
  store.setState(store.getInitialState());
  file('different file');assert.equal(rect('different file').width,450);
  state().open('settings',{component:'Settings',title:'Settings'});
  assert.equal(rect('settings').width,640);
});
test('invalid, legacy and oversized preferences cannot put a control outside its host',()=>{
  for(const value of ['not JSON','{"width":999}', '[-2,50]','[null,280]','[1,2,3]','[999999,999999]']){
    saved.set('llmos.utility-size.FileViewer',value);file('a');
    const r=rect('a');
    assert.ok(r.width>=320 && r.height>=200 && r.x+r.width<=960 && r.y+r.height<=640);
    state().close('a');
  }
});
