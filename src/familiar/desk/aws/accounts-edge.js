// Personal desks only. CloudFront authenticates cache hits as well as misses.
import cf from 'cloudfront';
import crypto from 'crypto';
const store = cf.kvs();
const deskHost = '${DeskHost}';
const doors = JSON.parse('${DeskDoors}');
const redirectOldHost = '${RedirectOldHost}' === 'true';
function response(status, body, location) {
  const headers = {'cache-control': {value: 'no-store'},
    'content-type': {value: 'text/plain; charset=utf-8'}};
  if (location) headers.location = {value: location};
  return {statusCode: status, headers: headers, body: body};
}
async function handler(event) {
  const r = event.request;
  const viewerHost = r.headers.host.value.toLowerCase();
  const route = Object.prototype.hasOwnProperty.call(doors, viewerHost) && doors[viewerHost];
  if (!route && viewerHost !== deskHost) {
    if (redirectOldHost && deskHost) return deskHostRedirect(r, deskHost);
    if (!/^[a-z0-9]+\.cloudfront\.net$/.test(viewerHost)) return response(403, 'Unknown address');
  }
  const path = resourcePath(r.uri);
  if (path === null) return response(400, 'Invalid resource path');
  if (path.indexOf('/api/access/') === 0 || (path === '/api/access' && r.uri !== path)) return response(403, 'Invalid access route');
  if (!route && (r.method === 'GET' || r.method === 'HEAD') && r.uri.indexOf('/g/') === 0) {
    const target = Object.keys(doors).find(h => doors[h].guest && r.uri === '/g/' + doors[h].guest + '/');
    if (target) return response(302, 'Sign in', 'https://' + target + '/');
  }
  // Nothing supplied by the viewer may impersonate an authenticated principal.
  ['x-familiar-user', 'x-familiar-role', 'x-familiar-person', 'x-familiar-host',
   'x-familiar-edition'].forEach(k => delete r.headers[k]);
  r.headers['x-familiar-host'] = {value: viewerHost};
  delete r.headers.authorization;
  if (r.cookies && r.cookies['__Host-familiar'] && r.cookies['__Host-familiar'].multiValue) {
    delete r.cookies['__Host-familiar'];
  }
  if (['/auth/login', '/auth/start', '/auth/callback', '/auth/logout'].indexOf(r.uri) !== -1) return r;
  let user;
  try {
    const token = r.cookies['__Host-familiar'].value.split('.');
    if (token.length !== 2 || token[0].length > 3000) throw Error('cookie');
    const key = await store.get('session-key');
    const actual = crypto.createHmac('sha256', key).update(token[0]).digest('hex');
    if (actual.length !== token[1].length) throw Error('signature');
    let difference = 0;
    for (let i = 0; i < actual.length; i++) difference |= actual.charCodeAt(i) ^ token[1].charCodeAt(i);
    if (difference) throw Error('signature');
    user = JSON.parse(Buffer.from(token[0], 'base64url').toString('utf8'));
    // A session issued before this update can finish its hour on the original desk only.
    if (user.host ? user.host !== viewerHost : route) throw Error('address');
    if (!user.sub || !user.username || !user.session || user.exp <= Date.now() / 1000 ||
        ['owner', 'reader', 'guest'].indexOf(user.role) === -1) throw Error('claims');
    const record = await store.get('user:' + user.sub);
    const current = JSON.parse(record);
    if (!current.enabled || current.session !== user.session) throw Error('revoked');
  } catch (_) {
    return response(302, 'Sign in', '/auth/login');
  }
  if (route && route.guest && user.role !== 'guest') return response(403, 'Guest sign-in required');
  if (user.role === 'guest') {
    // Only canonical paths can enter a cut. Never pass a normalized alias to either origin.
    const slug = user.guest_cut;
    const prefix = '/g/' + slug + '/';
    const denied = response(403, 'Guest access unavailable');
    if (!slug || !/^[a-z0-9][a-z0-9-]{0,62}$/.test(slug) || !user.door || !user.correspondent_id) return denied;
    if (route ? route.guest !== slug : Object.keys(doors).some(h => doors[h].guest === slug)) return denied;
    const home = route && r.uri === '/' && (r.method === 'GET' || r.method === 'HEAD');
    const leaf = r.uri.slice(prefix.length);
    const page = (r.method === 'GET' || r.method === 'HEAD') && r.uri.indexOf(prefix) === 0 &&
      (!leaf || /^(?:index\.html|reader-(?:profile|manifest)\.json|graph\.json|LICENSE|THIRD_PARTY_NOTICES\.txt)$/.test(leaf) ||
       /^graph\/(?:start|tree|cards|sources|others|feed-\d+)\.json$/.test(leaf) ||
       /^assets\/[A-Za-z0-9_-]+\.(?:js|css|woff2|webp)$/.test(leaf) ||
       /^desk\/(?:desk\.(?:js|css)|tree-add\.(?:js|css)|session\.js|words\.json)$/.test(leaf) ||
       /^media\/(?:image-[a-f0-9]{24}\.(?:jpe?g|png|webp)|film-feed-[1-9]\d*\.mp4)$/.test(leaf) ||
       /^sources\/d-[1-9]\d*\.html$/.test(leaf) || /^sheet-[1-9]\d*\.(?:jpe?g|png|webp)$/.test(leaf));
    const api = r.uri === '/api/feedback' && (r.method === 'POST' || r.method === 'GET') ||
      r.uri === '/api/feedback/files' && r.method === 'POST' || r.uri === '/api/feedback/file' && r.method === 'PUT';
    if (!home && !page && !(api && r.querystring && r.querystring.guest_cut && r.querystring.guest_cut.value === slug &&
        !r.querystring.guest_cut.multiValue) && !(r.method === 'GET' && r.uri === '/auth/session')) return denied;
    try {
      // CloudFront Functions JS 2.0 rejects `await` inside function call arguments.
      const guestRecord = await store.get('guest:' + slug);
      const cut = JSON.parse(guestRecord);
      if (!cut.enabled || cut.door !== user.door || !/^[0-9a-f]{32}$/.test(cut.door) ||
          !/^[0-9a-f]{64}$/.test(cut.edition) || !/^[0-9a-f]{64}$/.test(cut.dependencies)) return denied;
      if (home) return response(302, 'Guest reading', prefix);
      if (page) r.uri = prefix + cut.door + '/' + cut.edition + '/' + (leaf || 'index.html');
      if (api) {
        const shown = r.querystring.edition;
        if (!shown || shown.multiValue || shown.value !== cut.edition) {
          const stale = response(409, '{"error":"edition_changed"}');
          stale.headers['content-type'].value = 'application/json';
          return stale;
        }
        r.headers['x-familiar-edition'] = {value: cut.edition};
      }
    } catch (_) { return denied; }
  } else if (path === '/g' || path.indexOf('/g/') === 0) {
    return response(403, 'Guest sign-in required');
  }
  // Reader resources are allow-listed. New desk service pages default to owner-only.
  if (user.role !== 'owner' && (path === '/api/access' || path === '/desk' || path.indexOf('/desk/') === 0 &&
      !/^\/desk\/(?:desk\.(?:js|css)|tree-add\.(?:js|css)|asks\.(?:html|js|css)|asks-(?:links|reminders)\.json|settings\.html|session\.js|words\.json|stories\/[a-z0-9_-]+\.html)$/.test(path))) {
    return response(403, 'This page is for the family owner. / Эта страница доступна хозяину семьи.');
  }
  r.headers['x-familiar-user'] = {value: user.sub};
  r.headers['x-familiar-role'] = {value: user.role};
  // Person IDs stay in the signed JSON, never in an HTTP header: Unicode and
  // control characters in an otherwise valid ID must not invalidate the request.
  if (r.uri === '/') r.uri = '/index.html';
  return r;
}

// Compare meaning before role checks; reject malformed and multiply encoded paths.
function resourcePath(uri) {
  try {
    if (typeof uri !== 'string' || uri[0] !== '/') return null;
    const decoded = decodeURIComponent(uri).toLowerCase();
    if (decoded[0] !== '/' || /[%\\?#\s\x00-\x1f\x7f]/.test(decoded)) return null;
    const segments = decoded.split('/');
    const parts = [];
    // CloudFront Functions reject `for...of`; keep plain indexed loops here.
    for (let i = 0; i < segments.length; i++) {
      const part = segments[i];
      if (!part || part === '.') continue;
      if (part === '..') { if (!parts.length) return null; parts.pop(); }
      else { const clean = part.replace(/\.+$/, ''); if (!clean) return null; parts.push(clean); }
    }
    return '/' + parts.join('/');
  } catch (_) { return null; }
}
