const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

const source = fs.readFileSync(require('node:path').join(__dirname, '..', 'api.js'), 'utf8');
function apiBase(location, configured = '') {
  const window = { location, BA_API_BASE: configured, dispatchEvent() {} };
  const context = { window, Headers, FormData, Event, fetch: async () => { throw new Error('unexpected fetch'); } };
  vm.runInNewContext(source, context);
  return vm.runInNewContext('Api.baseUrl', context);
}

test('local development uses the backend on the current loopback host', () => {
  assert.equal(apiBase({hostname: 'localhost', protocol: 'http:'}), 'http://localhost:8000/api/v1');
  assert.equal(apiBase({hostname: '127.0.0.1', protocol: 'http:'}), 'http://127.0.0.1:8000/api/v1');
});

test('deployed frontend defaults to the Render API', () => {
  assert.equal(apiBase({hostname: 'beyond-algorithm.vercel.app', protocol: 'https:'}), 'https://beyond-algorithm.onrender.com/api/v1');
});

test('explicit runtime API base is normalized', () => {
  assert.equal(apiBase({hostname: 'preview.example', protocol: 'https:'}, 'https://api.example/api/v1/'), 'https://api.example/api/v1');
});
