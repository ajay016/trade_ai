let csrf = '';
export async function api<T>(path:string, body?:unknown):Promise<T> {
  const response = await fetch('/api/v1/' + path, {credentials:'same-origin', cache:'no-store',
    method: body === undefined ? 'GET':'POST',
    headers: body === undefined ? {} : {'Content-Type':'application/json','X-CSRFToken':csrf},
    body: body === undefined ? undefined : JSON.stringify(body)});
  if(!response.ok) {
    if(response.status === 429){const problem=await response.json();throw Error(problem.detail || 'Too many requests. Try again in 15 minutes.');}
    if(response.status === 401) throw Error('Sign-in failed or your session expired. Please sign in again.');
    if(response.status === 400 || response.status === 409 || response.status === 503){const problem=await response.json();throw Error(problem.detail || 'The request cannot be applied. Refresh to check the current record.');}
    throw Error(`Request failed (${response.status}). Refresh and try again.`);
  }
  const data = await response.json();
  if(data.csrf_token) csrf = data.csrf_token;
  return data;
}
