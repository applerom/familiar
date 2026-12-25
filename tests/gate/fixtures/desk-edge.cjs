const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../../../src/familiar/desk/aws');
const host = 'house.example.org';
const redirectCode = fs.readFileSync(path.join(root, 'domain-edge.js'), 'utf8');
const personalCode = fs.readFileSync(path.join(root, 'accounts-edge.js'), 'utf8');
const sharedCode = fs.readFileSync(path.join(root, 'stack.yaml'), 'utf8')
  .split('FunctionCode: !Sub |')[1].split(/\r?\n  FeedbackRole:/)[0].replace(/^        /gm, '');
const unsupported = /\bfor\s*\(\s*(?:const|let|var)\s+\w+\s+of\b|\(\s*await\b/;
assert.doesNotMatch(personalCode, unsupported, 'CloudFront Functions reject for...of and await in arguments');
assert.doesNotMatch(sharedCode, unsupported, 'CloudFront Functions reject for...of and await in arguments');
assert.doesNotMatch(redirectCode, unsupported, 'CloudFront Functions reject for...of and await in arguments');

const key = 'test';
const auth = 'Basic ' + Buffer.from('test:fictional').toString('base64');
const token = Buffer.from(JSON.stringify({sub: 'reader', username: 'reader', role: 'reader', session: 'v1', exp: 9999999999})).toString('base64url');
const session = token + '.' + crypto.createHmac('sha256', key).update(token).digest('hex');
const door = {enabled: true, door: 'a'.repeat(32), edition: 'b'.repeat(64), dependencies: 'e'.repeat(64)};
const personal = vm.createContext({crypto, Buffer, Date, cf: {kvs: () => ({
  get: async name => name === 'session-key' ? key : JSON.stringify(name === 'guest:bay' ? door : {enabled: true, session: 'v1'}),
})}});
const shared = vm.createContext({require});
const sharedLogin = sharedCode.replace('${AuthHash}', crypto.createHash('sha256').update(auth).digest('hex'));
function render(code, redirect, doors = {}) {
  return code.replace(/^import .*;\r?\n/gm, '').replace('${DeskHost}', host)
    .replace('${DeskDoors}', JSON.stringify(doors))
    .replace('${RedirectOldHost}', String(redirect)) + '\n' + redirectCode;
}
vm.runInContext(render(personalCode, true), personal);
vm.runInContext(render(sharedLogin, false), shared);
const sharedDomain = vm.createContext({require});
vm.runInContext(render(sharedLogin, true), sharedDomain);
const personalStaged = vm.createContext({cf: personal.cf, crypto, Buffer, Date});
vm.runInContext(render(personalCode, false), personalStaged);

async function checkPrivateRoutes(name, handler) {
  const normal = `/desk/${name}`;
  const variants = [normal, `/%64esk/${name}`, `/desk%2f${name}`, normal.toUpperCase(),
    `//desk//${name}`, `/desk/../desk/${name}`, `${normal}.`, `${normal}/`, '/desk/%zz', '/desk/%FF'];
  for (const uri of variants) {
    const response = await handler({request: {
      uri,
      headers: {host: {value: host}, authorization: {value: auth}},
      cookies: {'__Host-familiar': {value: session}},
    }});
    assert.ok([400, 403].includes(response.statusCode), uri);
  }
}

async function main() {
  const legacy = {uri: '/g/bay/', method: 'GET', headers: {host: {value: 'fictional.cloudfront.net'}},
    querystring: {q: {value: 'a%26b', multiValue: [{value: 'a%26b'}, {value: 'c+d'}]}}};
  for (const handler of [personal.handler, sharedDomain.handler]) {
    const moved = await handler({request: legacy});
    assert.equal(moved.statusCode, 302);
    assert.equal(moved.headers.location.value, 'https://' + host + '/g/bay/?q=a%26b&q=c+d');
    assert.equal(moved.headers['cache-control'].value, 'no-store');
    const flow = await handler({request: {...legacy, uri: '/auth/callback'}});
    assert.equal(flow.headers.location.value, 'https://' + host + '/auth/login');
    assert.equal((await handler({request: {...legacy, method: 'POST'}})).statusCode, 403);
    assert.equal((await handler({request: {...legacy, headers: {host: {value: 'sibling.example.org'}}}})).statusCode, 403);
  }
  assert.equal((await shared.handler({request: legacy})).statusCode, 401);
  for (const address of [legacy.headers.host.value, host]) {
    const request = {uri: '/auth/start', method: 'GET', headers: {host: {value: address},
      'x-familiar-host': {value: 'sibling.example.org'}}};
    assert.equal((await personalStaged.handler({request})).headers['x-familiar-host'].value, address);
  }
  assert.equal((await sharedDomain.handler({request: {...legacy, headers: {host: {value: host}}}})).statusCode, 401);
  const claims = {...JSON.parse(Buffer.from(token, 'base64url')), role:'guest', guest_cut:'bay',
    correspondent_id:'archivist', door:door.door};
  const encoded = Buffer.from(JSON.stringify(claims)).toString('base64url');
  const cookie = encoded + '.' + crypto.createHmac('sha256', key).update(encoded).digest('hex');
  const guest = (uri, method='GET', slug='bay', edition=door.edition) => personal.handler({request:{uri, method,
    querystring:{guest_cut:{value:slug}, edition:{value:edition}}, cookies:{'__Host-familiar':{value:cookie}},
    headers:{host:{value:host},'x-familiar-host':{value:'sibling.example.org'},'x-familiar-edition':{value:'forged'}}}});
  for (const uri of ['/', '/graph/tree.json', '/desk/desk.js', '/api/access', '/g/bay2/', '/g/bay/../bay/',
    '/g/bay/%2e%2e/graph.json', '/g/bay//index.html', '/g/bay/desk/settings.html', '/g/bay/desk/feedback.json',
    '/g/bay/assets/../desk/words.json', '/g/bay/graph/other.json', '/g/bay/assets/%2e%2e', '/g/bay/dependencies-'+door.dependencies+'.json', '/g/bay/%252f', '/api/feedback/receipt', '/desk/settings.html',
    '/g/bay/'+door.door+'/'+door.edition+'/dependencies-'+door.dependencies+'.json', '/g/bay/proposal-anchors.json',
    '/g/bay/'+door.door+'/'+door.edition+'/proposal-anchors.json', '/g/bay/desk/show.json', '/desk/tree-add.js'])
    assert.ok([403,400].includes((await guest(uri)).statusCode), uri);
  for (const leaf of ['graph.json','graph/start.json','graph/feed-0.json','assets/index-a_B.js','desk/words.json',
    'desk/tree-add.js','desk/tree-add.css','sources/d-1.html','sheet-1.png']) {
    assert.equal((await guest('/g/bay/'+leaf,'HEAD')).uri, '/g/bay/'+door.door+'/'+door.edition+'/'+leaf);
    assert.equal((await guest('/g/bay/'+leaf,'POST')).statusCode,403);
  }
  assert.equal((await guest('/g/bay/')).uri, '/g/bay/'+door.door+'/'+door.edition+'/index.html');
  assert.equal((await guest('/auth/session')).headers['x-familiar-host'].value, host);
  assert.equal((await guest('/api/feedback/files','POST')).headers['x-familiar-edition'].value, door.edition);
  const clan = 'clan.example.org', branch = 'branch.example.org';
  const named = vm.createContext({cf: personal.cf, crypto, Buffer, Date});
  vm.runInContext(render(personalCode, true, {[clan]:{feed:'lake'}, [branch]:{guest:'bay'}}), named);
  const enter = (address, uri, role, bound = address) => {
    const raw = Buffer.from(JSON.stringify({...claims, role, host:bound})).toString('base64url');
    const value = raw + '.' + crypto.createHmac('sha256', key).update(raw).digest('hex');
    return named.handler({request:{uri, method:'GET', headers:{host:{value:address}}, cookies:{'__Host-familiar':{value}}}});
  };
  assert.equal((await enter(clan, '/', 'reader')).uri, '/index.html');
  assert.equal((await enter(clan, '/api/access', 'owner')).uri, '/api/access');
  assert.equal((await enter(clan, '/api/access/unknown', 'reader')).statusCode, 403);
  assert.equal((await enter(clan, '/api/access/unknown', 'owner')).statusCode, 403);
  const duplicate = {value: session, multiValue: [{value: session}, {value: session}]};
  const ambiguous = uri => personal.handler({request:{uri, method:'GET', headers:{host:{value:host}},
    cookies:{'__Host-familiar':duplicate}}});
  assert.equal((await ambiguous('/')).headers.location.value, '/auth/login');
  assert.equal((await ambiguous('/auth/logout')).cookies['__Host-familiar'], undefined);
  assert.equal((await enter(host, '/g/bay/', 'reader')).headers.location.value, 'https://' + branch + '/');
  const picture = 'media/image-' + 'a'.repeat(24) + '.jpg';
  for (const leaf of ['', 'graph/feed-0.json', 'sources/d-1.html', picture, 'media/film-feed-1.mp4']) {
    const result = await enter(branch, '/g/bay/' + leaf, 'guest');
    assert.equal(result.uri, '/g/bay/'+door.door+'/'+door.edition+'/'+(leaf || 'index.html'));
  }
  assert.equal((await enter(branch, '/g/bay/media/private.jpg', 'guest')).statusCode, 403);
  assert.equal((await enter(clan, '/g/bay/' + picture, 'reader')).statusCode, 403);
  assert.equal((await enter(branch, '/g/bay/desk/tree-add.js', 'guest')).uri, '/g/bay/'+door.door+'/'+door.edition+'/desk/tree-add.js');
  assert.equal((await enter(clan, '/desk/show.json', 'reader')).statusCode, 403);
  assert.equal((await enter(branch, '/', 'owner')).statusCode, 403);
  assert.equal((await enter(branch, '/graph.json', 'guest')).statusCode, 403);
  assert.equal((await enter(host, '/auth/session', 'guest')).statusCode, 403);
  assert.equal((await enter(clan, '/g/bay/', 'guest')).statusCode, 403);
  assert.equal((await enter(clan, '/', 'owner', host)).headers.location.value, '/auth/login');
  const earlier = door.edition;
  door.edition = 'd'.repeat(64);
  for (const [uri, method] of [['/api/feedback','GET'], ['/api/feedback','POST'],
    ['/api/feedback/files','POST'], ['/api/feedback/file','PUT']]) {
    const stale = await guest(uri,method,'bay',earlier);
    assert.equal(stale.statusCode,409);
    assert.equal(JSON.parse(stale.body).error,'edition_changed');
  }
  assert.equal((await guest('/api/feedback','POST','hill')).statusCode,403);
  door.enabled = false;
  assert.equal((await enter(branch, '/g/bay/' + picture, 'guest')).statusCode, 403);
  assert.equal((await guest('/g/bay/')).statusCode,403);
  door.enabled = true; door.door = 'c'.repeat(32);
  assert.equal((await guest('/api/feedback')).statusCode,403);
  for (const name of ['correspondence.html', 'correspondence.js', 'correspondence.css', 'feedback.json',
    'questions.html', 'progress.html', 'access.html', 'card-notes.json']) {
    await checkPrivateRoutes(name, personal.handler);
    if (name.startsWith('correspondence') || name === 'access.html') await checkPrivateRoutes(name, shared.handler);
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
