const assert = require('node:assert/strict');
const crypto = require('node:crypto');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '../../../src/familiar/desk/aws');
const personalCode = fs.readFileSync(path.join(root, 'accounts-edge.js'), 'utf8');
const sharedCode = fs.readFileSync(path.join(root, 'stack.yaml'), 'utf8')
  .split('FunctionCode: !Sub |')[1].split(/\r?\n  FeedbackRole:/)[0].replace(/^        /gm, '');
const unsupported = /\bfor\s*\(\s*(?:const|let|var)\s+\w+\s+of\b/;
assert.doesNotMatch(personalCode, unsupported, 'CloudFront Functions reject for...of');
assert.doesNotMatch(sharedCode, unsupported, 'CloudFront Functions reject for...of');

const key = 'test';
const auth = 'Basic ' + Buffer.from('test:fictional').toString('base64');
const token = Buffer.from(JSON.stringify({sub: 'reader', username: 'reader', role: 'reader', session: 'v1', exp: 9999999999})).toString('base64url');
const session = token + '.' + crypto.createHmac('sha256', key).update(token).digest('hex');
const personal = vm.createContext({crypto, Buffer, Date, cf: {kvs: () => ({
  get: async name => name === 'session-key' ? key : JSON.stringify({enabled: true, session: 'v1'}),
})}});
const shared = vm.createContext({require});
vm.runInContext(personalCode.replace(/^import .*;\r?\n/gm, ''), personal);
vm.runInContext(sharedCode.replace('${AuthHash}', crypto.createHash('sha256').update(auth).digest('hex')), shared);

async function checkPrivateRoutes(name, handler) {
  const normal = `/desk/${name}`;
  const variants = [normal, `/%64esk/${name}`, `/desk%2f${name}`, normal.toUpperCase(),
    `//desk//${name}`, `/desk/../desk/${name}`, `${normal}.`, `${normal}/`, '/desk/%zz', '/desk/%FF'];
  for (const uri of variants) {
    const response = await handler({request: {
      uri,
      headers: {host: {value: 'test.invalid'}, authorization: {value: auth}},
      cookies: {'__Host-familiar': {value: session}},
    }});
    assert.ok([400, 403].includes(response.statusCode), uri);
  }
}

async function main() {
  for (const name of ['correspondence.html', 'correspondence.js', 'correspondence.css', 'feedback.json',
    'questions.html', 'progress.html', 'access.html']) {
    await checkPrivateRoutes(name, personal.handler);
    if (name.startsWith('correspondence') || name === 'access.html') await checkPrivateRoutes(name, shared.handler);
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
