import type {IconName} from '../ui/controls';

export const applications = {
  Assistant:'assistant', Files:'folder', Memory:'source', Tasks:'tasks',
  Approvals:'lock', Settings:'settings', Desktop:'desktop',
} as const;
export type Destination = keyof typeof applications;
export const settingsSections = ['AI models','Execution','Credentials','Workspace','Memory and privacy','Integrations','Appearance','Diagnostics'] as const;
export type SettingsSection = typeof settingsSections[number];
export type SearchScope = 'All'|'Files'|'Documents'|'Conversations'|'Memory'|'Tasks'|'Approvals';
export type Command = {
  id:string; title:string; category:string; icon:IconName; keywords?:string[];
  description?:string; status?:string; recent?:boolean; activate:()=>void;
};

export function normalize(value:string) {
  return value.normalize('NFKC').trim().toLowerCase().replace(/\s+/g,' ');
}
export function score(title:string, words:string[], query:string) {
  const q=normalize(query);
  if(!q)return 0;
  let best=Infinity;
  for(const [index,value] of [title,...words].entries()){
    const s=normalize(value), alias=index>0?1:0;
    const rank=s===q?0:s.startsWith(q)?2:s.split(/[^\p{L}\p{M}\p{N}]+/u).some(w=>w.startsWith(q))?4:s.includes(q)?6:Infinity;
    best=Math.min(best,rank+alias);
  }
  return best;
}
export function ranked(commands:Command[], query:string){
  return commands.map(command=>({command,rank:score(command.title,command.keywords||[],query)}))
    .filter(item=>Number.isFinite(item.rank)).sort((a,b)=>a.rank-b.rank)
    .map(item=>item.command);
}
export const paletteShortcut = {key:'k', label: /Mac|iPhone|iPad/i.test(globalThis.navigator?.platform||'')?'⌘ K':'Ctrl + K'};
export const shortcuts = [
  ['General navigation',paletteShortcut.label,'Open commands outside text editors'],
  ['General navigation','L','Open launcher from the desktop'],
  ['Assistant','Enter / Shift + Enter','Send / insert a new line in the message editor'],
  ['Files','↑ / ↓','Select the previous or next file row'],
  ['Files','Shift + F10','Review actions on the focused row'],
  ['Task management','Tab, Enter','Focus and inspect a task'],
  ['Window management','Arrows / Shift + arrows','Move / resize from a floating title bar'],
  ['Command palette','↑ / ↓, Enter','Focus a result and activate it'],
  ['Command palette','Escape','Close and restore focus'],
] as const;
function shortcutAvailable(e:KeyboardEvent){
  return !e.defaultPrevented && !e.repeat && !e.isComposing && e.keyCode!==229 && !e.altKey && !e.shiftKey &&
    !(e.target instanceof Element && e.target.closest('input,textarea,select,[contenteditable]:not([contenteditable=false])')) &&
    !document.querySelector('dialog[open]');
}
export function globalPaletteKey(e:KeyboardEvent){
  return e.key.toLowerCase()===paletteShortcut.key && e.ctrlKey!==e.metaKey && shortcutAvailable(e);
}
export function desktopPaletteKey(e:KeyboardEvent){
  return e.key.toLowerCase()==='l' && !e.ctrlKey && !e.metaKey && shortcutAvailable(e);
}
type Actions={
  app:(name:Destination)=>void; settings:(section:SettingsSection)=>void; search:(scope:SearchScope)=>void;
  newChat:()=>void; canCreate:boolean; history:(status:string)=>void; pending:()=>void; help:()=>void;
  status:(name:Destination)=>string|undefined;
};
const aliases:Record<Destination,string[]>={
  Assistant:['open assistant'], Files:['open documents','open file explorer'], Memory:['open memory manager'],
  Tasks:['open task manager'], Approvals:['view approvals','open approval center'], Settings:['open settings'],Desktop:['open desktop'],
};
export function registry(actions:Actions):Command[]{
  const commands:Command[]=(Object.keys(applications) as Destination[]).map(name=>({
    id:'app.'+name,title:name,category:'Applications',icon:applications[name],keywords:aliases[name],
    status:actions.status(name),activate:()=>actions.app(name),recent:true,
  }));
  function add(id:string,title:string,category:string,icon:IconName,keywords:string[],activate:()=>void){
    commands.push({id,title,category,icon,keywords,activate,recent:true});
  }
  if(actions.canCreate)add('chat.new','New conversation','Assistant','plus',['new chat','start conversation'],actions.newChat);
  add('search.conversations','Search conversations','Search','assistant',['find chats'],()=>actions.search('Conversations'));
  add('search.files','Search filenames','Search','folder',['find files'],()=>actions.search('Files'));
  add('search.documents','Search documents','Search','file',['indexed content'],()=>actions.search('Documents'));
  add('tasks.running','Show active tasks','Tasks','tasks',['check running tasks','running jobs'],()=>actions.history('active'));
  add('tasks.completed','Show completed tasks','Tasks','tasks',['finished runs'],()=>actions.history('completed'));
  add('approvals.pending','Show pending approvals','Approvals','lock',['awaiting approval'],actions.pending);
  for(const section of settingsSections){
    const extra=section==='AI models'?['model configuration','AI model settings']:section==='Appearance'?['change theme']:section==='Memory and privacy'?['privacy settings']:[];
    add('settings.'+section,section+' settings','Settings','settings',[section,...extra],()=>actions.settings(section));
  }
  add('help.keys','Keyboard shortcuts','Help','menu',['shortcut reference','help'],actions.help);
  return commands;
}
