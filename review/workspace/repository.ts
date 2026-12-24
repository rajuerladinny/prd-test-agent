/** owner/name from a GitHub link or owner/name. Mirrors backend/orchestration/github_app.parse_repository. */
export function parseRepository(value: string): string {
  const text = value.trim();
  const fail = (message: string) => { throw Error(message); };
  if (!text || text.length > 300 || /\s/.test(text)) fail('Enter a GitHub repository link, for example https://github.com/owner/repo');
  let path = text;
  if (text.startsWith('git@github.com:')) path = text.slice('git@github.com:'.length);
  else if (text.includes('://')) {
    let url: URL;
    try { url = new URL(text); } catch { return fail('That does not look like a GitHub repository link'); }
    if (!['https:', 'http:'].includes(url.protocol) || !['github.com', 'www.github.com'].includes(url.hostname)
      || url.username || url.password || (url.port && url.port !== '443')) fail('Only github.com repository links are supported');
    path = url.pathname;
  } else if (/^(www\.)?github\.com\//i.test(text)) path = text.split('/').slice(1).join('/');
  const [owner, rawName] = path.split('/').filter(Boolean);
  if (!owner || !rawName) fail('The link needs both the owner and the repository name');
  const name = rawName.endsWith('.git') ? rawName.slice(0, -4) : rawName;
  const repository = owner + '/' + name;
  if (!/^[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}\/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}$/.test(repository)) fail('That does not look like a GitHub repository');
  return repository;
}
