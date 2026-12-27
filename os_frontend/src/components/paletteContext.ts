import {createContext,useContext,useLayoutEffect,useRef,type RefObject} from 'react';
import type {Command,SettingsSection} from './commands';

export const SettingsTarget=createContext<{section:SettingsSection}|null>(null);

type Source=()=>Command[];
export const CommandSources=createContext<Set<Source>|null>(null);

// Commands belong to the mounted view that owns the selection and its existing handlers.
export function useScopedCommands(host:RefObject<HTMLElement|null>, commands:Command[]){
  const sources=useContext(CommandSources);
  const current=useRef(commands);
  useLayoutEffect(()=>{current.current=commands;});
  useLayoutEffect(()=>{
    if(!sources)return;
    const get=()=>{
      const node=host.current;
      if(!node?.getClientRects().length || node.closest('.window[data-active="false"]'))return [];
      return current.current;
    };
    sources.add(get);
    return ()=>{sources.delete(get);};
  },[sources,host]);
}
