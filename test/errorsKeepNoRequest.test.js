import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { once } from 'node:events';
import { inspect } from 'node:util';
import axios from 'axios';
import { SourceFetchError, withoutRequest } from '../src/adapters/sourceFetchError.js';
import { fetchOpinions } from '../src/adapters/courtListenerAdapter.js';
import { fetchSocrataRows } from '../src/adapters/socrataPublicDataAdapter.js';

const KEY = 'a-key-that-must-not-show';

// Every request is refused, as a source refuses a bad or missing key.
async function refusing(run) {
  const server = createServer((req, res) => {
    res.writeHead(401, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ detail: 'Invalid token.' }));
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  try {
    return await run(`http://127.0.0.1:${server.address().port}`);
  } finally {
    server.closeAllConnections();
    server.close();
  }
}

const failure = (promise) => promise.then(() => assert.fail('expected a refusal'), (error) => error);
const printed = (error) => inspect(error, { depth: Infinity, showHidden: true });

test('a refused court request says why and never shows the key', async () => {
  await refusing(async (url) => {
    const error = await failure(fetchOpinions('us_federal', KEY, `${url}/opinions/`));
    assert.match(error.message, /status=401 detail=Invalid token\./);
    assert.equal(error.cause.status, 401);
    assert.ok(!printed(error).includes(KEY));
  });
});

test('a refused city or county data request never shows the app token', async () => {
  const before = process.env.SOCRATA_APP_TOKEN;
  process.env.SOCRATA_APP_TOKEN = KEY;
  try {
    await refusing(async (url) => {
      const error = await failure(fetchSocrataRows({ apiUrl: `${url}/resource.json` }));
      assert.match(error.message, /status=401/);
      assert.ok(!printed(error).includes(KEY));
    });
  } finally {
    if (before === undefined) delete process.env.SOCRATA_APP_TOKEN;
    else process.env.SOCRATA_APP_TOKEN = before;
  }
});

test('a key sent in the address or a header is left behind by the shared error', async () => {
  await refusing(async (url) => {
    const raw = await failure(axios.get(url, { params: { api_key: KEY }, headers: { 'X-Api-Key': KEY } }));
    assert.ok(printed(raw).includes(KEY), 'the raw error does hold the key');
    const error = new SourceFetchError('a_source', raw);
    assert.equal(error.cause.status, 401);
    assert.ok(!printed(error).includes(KEY));
  });
});

test('an ordinary error is passed on as it is', () => {
  const error = new Error('socket hang up');
  assert.equal(withoutRequest(error), error);
});
