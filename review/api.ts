export async function request(url: string, init?: RequestInit) {
  const response = await fetch(url, init);
  if (response.ok) return response;
  if (response.headers.get('content-type')?.includes('application/json')) {
    const body = await response.json();
    throw Error(typeof body.detail === 'string' ? body.detail : 'Check the requirements and feature context.');
  }
  throw Error(await response.text() || response.statusText);
}
