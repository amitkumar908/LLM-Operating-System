import {useEffect,useRef,useState} from 'react';
import {apiFetch} from '../api';
import {useNotices} from './notices';

type Model={name:string;size:number|null;quantization:string|null;parameters:string|null;loaded:boolean|null};
type Inventory={models:Model[];inspected:string|null;declares_tools:boolean|null;available_ram:number|null};

export function useModelInventory(){
  const notices=useNotices(),request=useRef<AbortController|null>(null);
  const [inventory,setInventory]=useState<Inventory|null>(null),[checking,setChecking]=useState(false),[failure,setFailure]=useState('');
  useEffect(()=>()=>request.current?.abort(),[]);
  async function discover(name=''){
    request.current?.abort();
    const controller=new AbortController();request.current=controller;
    setChecking(true);setInventory(null);setFailure('');
    try{
      const res=await apiFetch('/settings/models'+(name?'?model='+encodeURIComponent(name):''),{signal:controller.signal});
      if(!res.ok){
        if(!controller.signal.aborted && [503,504].includes(res.status))notices.inventoryStatus(false);
        throw new Error([503,504].includes(res.status)?'Ollama inventory unavailable. Check that Ollama is running locally, then refresh.':'Model inventory could not be checked.');
      }
      const data:Inventory=await res.json();
      if(!controller.signal.aborted){setInventory(data);notices.inventoryStatus(true);}
    }catch(error){if(!controller.signal.aborted)setFailure(error instanceof TypeError?'Backend disconnected. Reconnect to check model inventory.':(error as Error).message);}
    finally{if(!controller.signal.aborted)setChecking(false);}
  }
  return {inventory,checking,failure,discover};
}
