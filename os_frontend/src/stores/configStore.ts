import {create} from 'zustand';
import {apiFetch} from '../api';

export type Defaults={model:string;provider:string;temperature:number;maxTokens:number;maxToolIterations:number;memoryWindow:number;reasoningEffort:string|null;execution:Record<string,number>};
type PublicConfig={migrationRequired:boolean;agents:{defaults:Defaults};providers:Record<string,{configured:boolean}>};
type State={
  base:PublicConfig|null; edits:Record<string,string|number>; revision:string; busy:boolean; error:string;
  pendingRead:AbortController|null;
  fetch:()=>Promise<void>; edit:(key:string,value:string|number)=>void; discard:()=>void;
  save:(credential?:string)=>Promise<string>; reload:()=>Promise<string[]>;
};
export function original(defaults:Defaults,key:string){
  if(key.startsWith('execution.'))return defaults.execution[key.slice(10)];
  if(key==='workspace')return '';
  return defaults[key as keyof Defaults];
}
export class SettingsResponseError extends Error {}
async function checked(path:string,options?:RequestInit){
  let res:Response;
  try{res=await apiFetch(path,options);}catch{throw new Error('Backend disconnected. Reconnect and refresh settings.');}
  if(!res.ok){
    const data=await res.json().catch(()=>({}));
    throw new SettingsResponseError(res.status===401?'Pair again to open settings.':typeof data.detail==='string'?data.detail:'Settings request failed.');
  }
  return res;
}
export const useConfigStore=create<State>((set,get)=>({
  base:null,edits:{},revision:'',busy:false,error:'',pendingRead:null,
  fetch:async()=>{
    if(get().pendingRead || get().busy)return;
    const c=new AbortController();set({pendingRead:c,error:''});
    try{
      const res=await checked('/config',{signal:c.signal});
      const base:PublicConfig=await res.json();
      if(get().pendingRead===c)set({base,revision:res.headers.get('etag')||'',edits:{},pendingRead:null});
    }catch(e){if(get().pendingRead===c)set({pendingRead:null,error:(e as Error).message});}
  },
  edit:(key,value)=>{
    const {base,edits,busy,pendingRead}=get();if(!base || busy || pendingRead)return;
    const next={...edits,[key]:value};
    if(original(base.agents.defaults,key)===value)delete next[key];
    set({edits:next,error:''});
  },
  discard:()=>{if(!get().busy)set({edits:{},error:''});},
  save:async(credential)=>{
    const {base,edits,revision,busy,pendingRead}=get();
    if(!base || !revision || busy || pendingRead)throw new Error('Refresh settings and try again.');
    if(credential!==undefined && Object.keys(edits).length)throw new Error('Save or discard other edits first.');
    const defaults:Record<string,unknown>={},execution:Record<string,number>={};
    for(const [key,val] of Object.entries(edits)){
      if(key.startsWith('execution.'))execution[key.slice(10)]=Number(val);else defaults[key]=val;
    }
    if(Object.keys(execution).length)defaults.execution=execution;
    const patch=credential!==undefined?{providers:{openai:{apiKey:credential}}}:Object.keys(defaults).length?{agents:{defaults}}:{};
    set({busy:true,error:''});
    try{
      const res=await checked('/config',{method:'PUT',headers:{'Content-Type':'application/json','If-Match':revision},body:JSON.stringify({patch})});
      if(get().base!==base)return '';
      const next=structuredClone(base);
      for(const [key,value] of Object.entries(edits)){
        if(key.startsWith('execution.'))next.agents.defaults.execution[key.slice(10)]=Number(value);
        else if(key!=='workspace')Object.assign(next.agents.defaults,{[key]:value});
      }
      if(credential!==undefined)next.providers.openai={configured:!!credential};
      next.migrationRequired=false;
      set({base:next,revision:res.headers.get('etag')||'',edits:{},busy:false});
      return credential!==undefined?'Credential status updated.':'Configuration saved.';
    }finally{if(get().base===base)set({busy:false});}
  },
  reload:async()=>{
    const {base,revision,busy,pendingRead}=get();
    if(!base || !revision || busy || pendingRead || Object.keys(get().edits).length)throw new Error('Finish current edits before applying saved settings.');
    set({busy:true});
    try{
      const res=await checked('/config/reload',{method:'POST',headers:{'If-Match':revision}});
      const data=await res.json();
      return [data.status==='reloaded'?'Saved settings applied.':'Restart required.',...data.changes];
    }finally{if(get().base===base)set({busy:false});}
  }
}));
