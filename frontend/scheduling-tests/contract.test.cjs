const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(__dirname + '/../src/app/content-engine/page.tsx', 'utf8');
// Execute the actual dialog submission branch with HTTP/notifications replaced.
const branch = source.slice(source.indexOf('     // Explicit Vietnam offset'), source.indexOf('     // Save featured image'))
  .replace('const { toast } = await import("sonner");', 'const toast = notifications;');
const AsyncFunction = Object.getPrototypeOf(async function() {}).constructor;
const execute = new AsyncFunction('activePlatform', 'newsScheduleMode', 'scheduleReady', 'newsScheduledAt',
  'scheduleUnknown', 'setScheduleUnknown', 'fetch', 'notifications', 'API', 'currentId', branch);
const receipt = {article_id: 'a', status: 'scheduled', dispatch_status: 'queued',
  celery_task_id: 'task-1', scheduled_at: '2099-01-01T03:00:00+00:00'};
async function submit(responses, ready = true) {
  const calls = [], success = [], errors = [], locks = [];
  await execute('matbao_news', 'schedule', ready, '2099-01-01T10:00', false,
    value => locks.push(value), async (url, options) => {
      calls.push({url, options});
      const next = responses.shift();
      if (next instanceof Error) throw next;
      return {ok: next.status === 200, status: next.status, json: async () => next.body};
    }, {success: x => success.push(x), error: x => errors.push(x)}, '', 'a').catch(e => errors.push(e.message));
  return {calls, success, errors, locks};
}
test('success requires exact GET receipt and sends Vietnam offset', async () => {
  const result = await submit([{status: 200, body: receipt}, {status: 200, body: {article: receipt}}]);
  assert.equal(result.success.length, 1);
  assert.equal(result.calls.length, 2);
  assert.equal(JSON.parse(result.calls[0].options.body).scheduled_at, '2099-01-01T10:00:00+07:00');
  assert.equal(result.calls[1].options.cache, 'no-store');
});
for (const change of [{status: 'draft'}, {celery_task_id: 'other'}, {scheduled_at: '2099-01-01T10:00:00Z'}]) {
  test('mismatched GET never claims success: ' + JSON.stringify(change), async () => {
    const result = await submit([{status: 200, body: receipt}, {status: 200, body: {article: {...receipt, ...change}}}]);
    assert.equal(result.success.length, 0);
    assert.deepEqual(result.locks, [true]);
  });
}
test('unavailable worker blocks submit', async () => {
  const result = await submit([], false);
  assert.equal(result.calls.length, 0);
  assert.equal(result.success.length, 0);
});
test('unknown server/network outcome keeps duplicate submission locked', async () => {
  for (const response of [{status: 503, body: {}}, new Error('network lost')]) {
    const result = await submit([response]);
    assert.equal(result.success.length, 0);
    assert.deepEqual(result.locks, [true]);
  }
});
test('Vietnam minimum ignores browser timezone around UTC midnight', () => {
  const expression = source.slice(source.indexOf(' const vietnamMin = ') + ' const vietnamMin = '.length,
    source.indexOf(' const [newsScheduleMode')).trim().replace(/;$/, '');
  class FixedDate extends Date { static now() { return Date.parse('2026-12-10T23:58:00Z'); } }
  const format = vm.runInNewContext(expression, {Intl, Date: FixedDate});
  assert.equal(format(), '2026-12-11T07:03');
});
