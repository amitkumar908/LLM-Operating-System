import {AssistantError,post,read} from './assistantApi';
import type {NoticeStore} from './notices';

export async function indexDocument(path:string,notices:NoticeStore){
  try {
    const result=await read<{indexed_paths:string[];changed:number;documents:number}>('/library/documents/index',post({paths:[path]}));
    if(!result.indexed_paths.length)throw new AssistantError(422,'ineligible','The selected file is unavailable or ineligible.');
    if(result.changed)notices.publish('indexed',{path:result.indexed_paths[0]});
    return result;
  }catch(error){
    const rejected=error instanceof AssistantError && error.status>=400 && error.status<500;
    notices.publish(rejected?'index_rejected':'index_failed',{files:true});
    throw error;
  }
}
