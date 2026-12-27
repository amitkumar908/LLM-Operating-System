import { apiFetch } from '../api';

const failures:Record<string,string> = {
  invalid_request:'Check the prompt and document selection.', permission_denied:'Workspace permission denied.',
  configuration:'The local model is unavailable. Check Settings.', authentication:'Model authentication failed. Check Settings.',
  unsupported:'This model cannot handle the request.', context_limit:'The context limit was reached. Shorten the prompt or start a new conversation.',
  output_limit:'The answer reached the output limit.', rate_limit:'Request limit reached. Wait before sending again.',
  quota:'Model quota exhausted.', unavailable:'Service unavailable. Check the connection and refresh status.',
  timeout:'The request timed out.', cancelled:'Execution was cancelled.', uncertain:'Outcome uncertain. Inspect the workspace before taking further action.',
  malformed_arguments:'The model supplied an invalid tool request.', empty_response:'The model returned no answer.',
  invalid_response:'The model returned an invalid answer.', refusal:'The model declined this request.',
  tool_failed:'Workspace operation failed.', archive_failed:'Memory could not be saved.', budget_exhausted:'Execution budget reached.',
  conflict:'The workspace or conversation changed. Refresh status.', interrupted:'Execution was interrupted.',
};
export const failureText=(code:string)=>failures[code] || 'Request could not be completed.';
export class AssistantError extends Error {
  constructor(public status:number, public category:string, message:string) {super(message);}
}
export async function read<T>(path:string, options?:RequestInit):Promise<T> {
  let res:Response;
  try {res=await apiFetch(path,options);}
  catch {throw new AssistantError(0,'connection','Connection interrupted. Check the backend and refresh status.');}
  if(!res.ok) {
    const code=res.headers.get('X-Agent-Error');
    const messages:Record<number,string>={401:'Pair again to reopen the workspace.',403:failures.permission_denied,
      404:'The requested resource is unavailable.',409:failures.conflict,410:'This request has expired.',
      413:failures.context_limit,415:'A UTF-8 text preview is unavailable for this file.',422:'Invalid request. Check the input and supported file limits.',429:failures.rate_limit,503:failures.unavailable,504:failures.timeout};
    throw new AssistantError(res.status,code || 'http',code ? failureText(code) : messages[res.status] || 'Request failed. Refresh status.');
  }
  try {return await res.json();}
  catch {throw new AssistantError(res.status,'invalid_response','The service returned an unreadable response. Refresh status.');}
}
export const post=(data:unknown):RequestInit=>({method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
export type Run = {conversation:string;created:number;started:number|null;finished:number|null;deadline:number|null;model:string|null;usage?:{selected_memory?:number};id:string; client:string|null; status:string; result_state:string; error:string|null; citations:string[];
  answer_status?:'supported'|'partial'|'conflicting'|'insufficient'|'ambiguous'|null};
export type Message = {id:number; run:string; role:string; content:string; tool_calls?:unknown[]};
export const isActive=(status:string)=>['queued','running','cancelling','awaiting_approval'].includes(status);
