let session = '';

export async function pair(code: string) {
  const response = await fetch('/session', {
    method: 'POST', redirect: 'error', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code }),
  });
  if (!response.ok) throw new Error('Pairing failed. Check the code in the server terminal.');
  session = (await response.json()).token;
}

export async function apiFetch(path: string, options: RequestInit = {}) {
  const url = new URL(path, window.location.origin);
  if (url.origin !== window.location.origin) throw new Error('Local API required');
  const headers = new Headers(options.headers);
  const submittedSession = session;
  headers.set('Authorization', 'Bearer ' + submittedSession);
  const response = await fetch(url, { ...options, headers, redirect: 'error', cache: 'no-store' });
  if (response.status === 401 && session && submittedSession === session) {
    session = '';
    window.dispatchEvent(new Event('local-session-expired'));
  }
  return response;
}

export async function downloadFile(path: string) {
  const res = await apiFetch('/workspace/files/read?download=true&path=' + encodeURIComponent(path));
  if (!res.ok) throw new Error('Download unavailable');
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await res.blob());
  link.download = path.split('/').pop() || 'download';
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

export async function executePrompt(prompt: string, userId: string, clientId=crypto.randomUUID()): Promise<string> {
  let response: Response;
  try {
    response = await apiFetch('/execute', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ prompt, user_id: userId, client_id: clientId }), signal: AbortSignal.timeout(900_000),
    });
  } catch {
    throw new Error('The response was interrupted. The turn may still be running.');
  }
  const data = await response.json().catch(()=>({}));
  if (!response.ok) {
    const code = response.headers.get('X-Agent-Error');
    const {failureText}=await import('./components/assistantApi');
    const detail = data.detail === 'No model configured for this profile' ? data.detail :
      code ? failureText(code) : 'The request could not be completed. Check the connection.';
    throw new Error(code && /^[a-z_]{1,32}$/.test(code) ? `${detail} (${code})` : detail);
  }
  if(typeof data.response !== 'string') throw new Error('The response was unavailable.');
  return data.response;
}
