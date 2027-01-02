import {createContext, useContext, useSyncExternalStore} from 'react';
import type {SettingsSection} from './commands';

export const messages = {
  completed:['Success','Task completed','Open the run to check its answer and supporting evidence.'],
  failed:['Error','Task failed','Inspect the recorded failure in Tasks.'],
  cancelled:['Information','Task cancelled','Review the recorded outcome.'],
  interrupted:['Warning','Execution interrupted','Inspect the last recorded step before continuing.'],
  uncertain:['Warning','Execution outcome uncertain','Inspect the task and workspace before retrying.'],
  pending:['Action required','Approval required','Review the request in Approvals.'],
  expired:['Warning','Approval expired','Open Approvals to review the recorded status.'],
  rejected:['Information','Approval rejected','Review the decision in Approvals.'],
  accepted:['Information','Approval accepted','Check the separate execution outcome.'],
  operation_completed:['Success','Approved operation completed','Review its recorded outcome.'],
  operation_failed:['Error','Approved operation failed','Inspect the task before requesting another change.'],
  operation_unconfirmed:['Warning','Operation outcome unconfirmed','Review the decision log before attempting another operation.'],
  disconnected:['Warning','Backend disconnected','Check the local server, then reconnect.'],
  reconnected:['Information','Backend reconnected','Workspace status has been refreshed.'],
  model:['Warning','Model unavailable','Check runtime and Ollama metadata in AI models.'],
  inventory_down:['Warning','Ollama unavailable','Start the local service or check it again in AI models.'],
  inventory_up:['Information','Ollama reachable','Inspect the installed models in Settings.'],
  model_ready:['Information','Model routing available','Check installed and loaded models in Settings.'],
  workspace:['Warning','Workspace unavailable','Check the workspace selected by the local server.'],
  indexed:['Success','Document indexing completed','Open the document to inspect its current version.'],
  index_failed:['Error','Document indexing unconfirmed','Check the file and its index status in Files.'],
  stale:['Warning','Source version unavailable','Inspect current workspace evidence before relying on this citation.'],
  saved:['Success','Settings saved','Review the saved selection and its runtime status.'],
  reloaded:['Success','Settings reload succeeded','Inspect the active runtime in Settings.'],
  restart:['Information','Settings restart required','Review the staged settings before restarting the backend.'],
  reload_failed:['Error','Settings reload unconfirmed','Refresh diagnostics to check the effective runtime.'],
  reload_rejected:['Error','Settings reload failed','Review the saved settings and runtime status.'],
  index_rejected:['Error','Document indexing failed','Check file eligibility and workspace availability.'],
} as const;
export type Kind = keyof typeof messages;
export type Target = {section:SettingsSection} | {path:string} | {files:true} |
  {run:string; approval:boolean; external?:boolean; conversation?:string};
export type Notice = {id:string;kind:Kind;at:number;target:Target;read:boolean};
export type FeedRow = {seq:number;kind:Kind;at:number;run:string;conversation?:string;origin?:string;external?:boolean};
export type Feed = {cursor:number;items:FeedRow[];external:FeedRow[]};
const limit=64;

export class NoticeStore {
  private rows:Notice[]=[];
  private listeners=new Set<()=>void>();
  private serial=0;
  private identities=new Set<string>();
  cursor=0;
  onTerminalObserved?: (sequence:number)=>void;
  latest:Notice|null=null;
  private externalCursor=0;
  private inventoryReachable:boolean|null=null;
  inventoryStatus(reachable:boolean){
    if(this.inventoryReachable!==reachable && (!reachable || this.inventoryReachable===false))
      this.publish(reachable?'inventory_up':'inventory_down',{section:'AI models'});
    this.inventoryReachable=reachable;
  }
  subscribe=(listen:()=>void)=>{this.listeners.add(listen);return ()=>{this.listeners.delete(listen);};};
  snapshot=()=>this.rows;
  private replace(rows:Notice[]) {
    this.rows=rows;
    for(const listener of this.listeners)listener();
  }
  publish=(kind:Kind,target:Target,identity?:string)=>{
    if(kind==='indexed' && 'path' in target)this.identities.delete('outdated:'+target.path);
    if(identity){
      if(this.identities.has(identity))return;
      this.identities.add(identity);
      if(this.identities.size>limit*2)this.identities.delete(this.identities.values().next().value!);
    }
    this.latest={id:'local-'+(++this.serial),kind,target,at:Date.now(),read:false};
    this.replace([this.latest,...this.rows].slice(0,limit));
  };
  receive(feed:Feed) {
    const validRow=(r:FeedRow)=>r && Number.isSafeInteger(r.seq) && r.seq>=0 && typeof r.run==='string' &&
      Number.isFinite(r.at) && Math.abs(r.at)<=8.64e12 && typeof r.kind==='string' &&
      (r.origin==null || typeof r.origin==='string') && (r.conversation==null || typeof r.conversation==='string');
    if (!Number.isSafeInteger(feed.cursor) || feed.cursor<0 ||
        !Array.isArray(feed.items) || !Array.isArray(feed.external) ||
        !feed.items.every(validRow) || !feed.external.every(validRow)) throw new Error('Invalid notice feed');
    // Delivery can repeat a sequence within a page or across reconnects.
    const unseen=(rows:FeedRow[],cursor:number)=>{
      const seen=new Set<number>();
      return rows.filter(row=>{
        if(row.seq<=cursor || seen.has(row.seq))return false;
        seen.add(row.seq);
        return true;
      }).sort((a,b)=>a.seq-b.seq);
    };
    const fresh=[...unseen(feed.items,this.cursor),...unseen(feed.external,this.externalCursor)];
    this.cursor=Math.max(this.cursor,feed.cursor);
    for(const r of feed.external)this.externalCursor=Math.max(this.externalCursor,r.seq);
    if(!fresh.length)return;
    const rows:Notice[]=fresh.filter(r=>Object.prototype.hasOwnProperty.call(messages,r.kind)).map(r=>({
      id:(r.external?'external-':'event-')+r.seq,kind:r.kind,at:r.at*1000,read:false,
      target:{run:r.run,approval:!!r.external||r.conversation==='@rehearsal',external:r.external,
        conversation:r.origin || (r.conversation!=='@rehearsal'?r.conversation:undefined)},
    }));
    if(rows.length){
      const additions=rows.reverse().sort((a,b)=>b.at-a.at);
      this.latest=additions[0];
      this.replace([...additions,...this.rows].sort((a,b)=>b.at-a.at).slice(0,limit));
    }
  }
  mark(id?:string,read=true){this.replace(this.rows.map(r=>!id||r.id===id?{...r,read}:r));}
  dismiss(id:string){this.replace(this.rows.filter(r=>r.id!==id));}
  clearRead(){this.replace(this.rows.filter(r=>!r.read));}
}
export const NoticeContext=createContext<NoticeStore|null>(null);
export function useNotices(){const store=useContext(NoticeContext);if(!store)throw new Error('Paired desktop required');return store;}
export function useNoticeHistory(store:NoticeStore){return useSyncExternalStore(store.subscribe,store.snapshot);}
