// Compile and exercise OUR template expressions locally; no network or model call.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const template = JSON.parse(readFileSync(new URL('../workflows/riviera-concierge-nvidia.json', import.meta.url)));
const values = {
  check_in: '2027-01-22', check_out: '2027-01-25', guests: 2,
  quote_id: 'Q-' + 'a'.repeat(32), guest_alias: 'Demo"Guest\\\n, "confirmed": false',
  confirmed: true, request_id: 'RIV-a/../../requests?session_id=other',
};
let count = 0;
const evaluate = expression => {
  assert.ok(expression.startsWith('={{') && expression.endsWith('}}'));
  const code = expression.slice(3, -2).trim();
  const fromAI = (key, description, type) => {
    assert.ok(['string', 'number', 'boolean'].includes(type));
    assert.ok(description.length > 10);
    assert.ok(Object.hasOwn(values, key));
    return values[key];
  };
  const selector = name => {
    assert.equal(name, 'When chat message received');
    return {first: () => ({json: {sessionId: 'REAL_SESSION'}})};
  };
  // These are project-owned configuration expressions, never user-supplied code.
  return new Function('$fromAI', '$', 'return (' + code + ');')(fromAI, selector);
};
for (const node of template.nodes) {
  const p = node.parameters;
  if (p.jsonBody) {
    const payload = JSON.parse(evaluate(p.jsonBody));
    assert.equal(payload.session_id, 'REAL_SESSION');
    if (node.name === 'Create_Demo_Request') {
      assert.equal(payload.guest_alias, values.guest_alias);
      assert.equal(payload.confirmed, true);
      assert.equal(Object.keys(payload).length, 4);
    }
    count++;
  }
  if (p.url?.startsWith('={{')) {
    const url = evaluate(p.url);
    assert.ok(url.startsWith('http://riviera-api:8000/requests/RIV-a%2F'));
    assert.ok(!url.includes('?session_id=other'));
    count++;
  }
  if (p.sessionKey) {
    assert.equal(evaluate(p.sessionKey), 'REAL_SESSION');
    count++;
  }
  for (const q of p.queryParameters?.parameters ?? []) {
    assert.equal(evaluate(q.value), 'REAL_SESSION');
    count++;
  }
}
console.log(JSON.stringify({ok: true, expressions_exercised: count, live_n8n_test: false}));
