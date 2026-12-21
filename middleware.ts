/**
 * Password gate for the Flip Agent dashboard and API (Vercel Routing Middleware).
 *
 * The API spends your eBay and AliExpress API quota, so nothing is served
 * without the password. The right password sets an HttpOnly cookie for 30 days.
 *
 * Setup: in Vercel, Project → Settings → Environment Variables, add
 * FLIP_PASSWORD (Production), then redeploy. Changing it signs everyone out.
 * Visit /__logout to sign out.
 */
import { next } from '@vercel/functions';

const COOKIE = 'flip_agent_auth';
const MAX_AGE = 60 * 60 * 24 * 30; // 30 days

async function tokenFor(password: string): Promise<string> {
  const bytes = new TextEncoder().encode('flip-agent-gate:v1:' + password);
  const digest = await crypto.subtle.digest('SHA-256', bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('');
}

function sameString(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

function readCookie(request: Request, name: string): string | null {
  const header = request.headers.get('cookie') || '';
  for (const part of header.split(';')) {
    const [key, ...rest] = part.trim().split('=');
    if (key === name) return decodeURIComponent(rest.join('='));
  }
  return null;
}

/** Only allow redirects back into this site. */
function safeNext(value: unknown): string {
  const s = typeof value === 'string' ? value : '/';
  return s.startsWith('/') && !s.startsWith('//') && !s.startsWith('/__') ? s : '/';
}

function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c] as string));
}

function gatePage(status: number, nextPath: string, message = ''): Response {
  const html = `<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><meta name="theme-color" content="#12102A">
<title>Flip Agent · Sign in</title>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
  :root { color-scheme: dark; --bg:#12102A; --card:#1C1938; --border:#3A3660; --purple:#8B7EC8; --purpleLight:#A99FD8; --text:#F0EEFF; --muted:#7A75A0; --bad:#E87055; }
  * { box-sizing: border-box; }
  html, body { margin: 0; min-height: 100%; background: var(--bg); color: var(--text); font: 16px/1.55 "DM Sans", system-ui, sans-serif; }
  main { min-height: 100vh; display: grid; place-items: center; padding: 16px; }
  .card { width: min(380px, 100%); background: var(--card); border: 1px solid var(--border); border-radius: 16px; padding: 28px 24px; }
  .logo { width: 40px; height: 40px; border-radius: 12px; display: grid; place-items: center; font-weight: 700; font-size: 20px; color: var(--bg); background: linear-gradient(135deg, #8B7EC8, #E0607A); margin-bottom: 14px; }
  h1 { font-size: 1.3rem; margin: 0 0 .3rem; }
  p { color: var(--muted); margin: 0 0 1.2rem; font-size: .9rem; }
  label { display: block; font-size: .75rem; letter-spacing: .05em; text-transform: uppercase; color: var(--muted); margin-bottom: .35rem; }
  input { width: 100%; font: 500 1rem "DM Sans", system-ui, sans-serif; color: var(--text); background: var(--bg); border: 1px solid var(--border); border-radius: 12px; padding: .65rem .8rem; outline: none; }
  input:focus { border-color: var(--purple); }
  button { width: 100%; margin-top: .9rem; border: 0; border-radius: 12px; padding: .7rem 1rem; font: 600 1rem "DM Sans", system-ui, sans-serif; background: var(--purple); color: var(--bg); cursor: pointer; }
  button:hover { background: var(--purpleLight); }
  .err { color: var(--bad); font-size: .88rem; margin: .7rem 0 0; }
</style></head>
<body><main><form class="card" method="post" action="/__unlock">
  <div class="logo">⇄</div>
  <h1>Flip Agent</h1>
  <p>Enter the password to search listings and plan buys.</p>
  <label for="pw">Password</label>
  <input id="pw" name="password" type="password" autocomplete="current-password" required autofocus>
  <input type="hidden" name="next" value="${escapeHtml(nextPath)}">
  <button type="submit">Sign in</button>
  ${message ? `<p class="err" role="alert">${escapeHtml(message)}</p>` : ''}
</form></main></body></html>`;
  return new Response(html, {
    status,
    headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex, nofollow' },
  });
}

export default async function middleware(request: Request): Promise<Response> {
  const url = new URL(request.url);
  const password = process.env.FLIP_PASSWORD;
  if (!password) {
    // Fail closed: never serve the API unprotected because the variable is missing.
    return new Response('Flip Agent is locked: FLIP_PASSWORD is not set in Vercel.', { status: 503, headers: { 'cache-control': 'no-store' } });
  }
  const expected = await tokenFor(password);

  if (url.pathname === '/__logout') {
    return new Response(null, { status: 303, headers: { location: '/', 'set-cookie': `${COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax` } });
  }

  if (url.pathname === '/__unlock' && request.method === 'POST') {
    const form = await request.formData();
    const target = safeNext(form.get('next'));
    const attempt = String(form.get('password') || '');
    if (sameString(await tokenFor(attempt), expected)) {
      return new Response(null, {
        status: 303,
        headers: { location: target, 'set-cookie': `${COOKIE}=${expected}; Path=/; Max-Age=${MAX_AGE}; HttpOnly; Secure; SameSite=Lax`, 'cache-control': 'no-store' },
      });
    }
    await new Promise((r) => setTimeout(r, 700)); // slow down guessing
    return gatePage(401, target, 'That password did not work. Try again.');
  }

  const cookie = readCookie(request, COOKIE);
  if (cookie && sameString(cookie, expected)) return next();

  // Page loads get the sign-in form; scripts and API calls just get a 401.
  const wantsPage = request.method === 'GET' && (request.headers.get('accept') || '').includes('text/html');
  if (wantsPage) return gatePage(401, url.pathname + url.search);
  return new Response('Password required', { status: 401, headers: { 'cache-control': 'no-store' } });
}
