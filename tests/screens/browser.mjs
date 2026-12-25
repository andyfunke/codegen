// The two screens in a real browser. usage: browser.mjs FOLDER, which holds borrow/ and board/ as JavaScript. Prints one line for each check.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';

const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT);
const home = path.resolve(process.argv[2]);
const browser = await chromium.launch({ args: ['--no-sandbox', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows'] });
const context = await browser.newContext();
context.setDefaultTimeout(4000);
await context.route('**/*', (route) => {
  const file = path.join(home, new URL(route.request().url()).pathname);
  return file.endsWith('.js') ? route.fulfill({ contentType: 'text/javascript', body: fs.readFileSync(file) })
    : route.fulfill({ contentType: 'text/html', body: '<!doctype html><html lang="en"><title>t</title><body><div id="host"></div></body></html>' });
});
const q = (id) => `[data-testid=${id}]`;

async function open(start, given) {
  const page = await context.newPage(), errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('http://app.test/');
  await page.evaluate(start, given);
  return { page, errors, has: (id) => page.locator(q(id)).count(), text: (id) => page.locator(q(id)).textContent() };
}

const TOOLS = [['drill', 'Drill', 4, 20, true, false], ['saw', 'Chainsaw', 12, 80, true, true], ['jack', 'Car jack', 3, 10, false, false]]
  .map(([id, name, dayPrice, deposit, free, needsCourse]) => ({ id, name, dayPrice, deposit, free, needsCourse }));
async function form(answer = { number: 'L-7', total: 32 }, tools = TOOLS) {
  const t = await open(async ({ answer, tools }) => {
    const { create } = await import('/borrow/index.js');
    window.sent = [];
    window.pane = create({ today: () => '2026-12-25', tools: async () => tools, borrow: async (loan) => {
      window.sent.push(loan);
      await new Promise((done) => setTimeout(done, 60));
      return answer;
    } }).mountForm(document.getElementById('host'));
  }, { answer, tools });
  const put = (id, v) => typeof v === 'boolean' ? t.page.setChecked(q(id), v) : id === 'tool' ? t.page.selectOption(q(id), v) : t.page.fill(q(id), v);
  const fill = async (more = {}) => {
    for (const [id, v] of Object.entries({ tool: 'drill', from: '2026-12-28', days: '3', member: '123456', agree: true, ...more })) await put(id, v);
  };
  return { ...t, put, fill, send: () => t.page.click(q('send')), sent: () => t.page.evaluate(() => window.sent) };
}

async function board() {
  return open(async () => {
    const { create } = await import('/board/index.js');
    const notes = ['a', 'b', 'c', 'd'].map((id, i) => ({ id, text: id.toUpperCase(), mine: i % 2 === 0 }));
    let tell = () => {};
    window.log = [];
    window.waits = {};
    window.port = create({
      list: async (filter) => {
        window.log.push('list ' + filter);
        if (window.waits[filter]) await new Promise((done) => setTimeout(done, window.waits[filter]));
        window.log.push('given ' + filter);
        return notes.filter((x) => x.id.includes(filter)).map((x) => ({ ...x }));
      },
      detail: async (id) => (window.log.push('detail ' + id), 'about ' + id),
      move: async (id, by) => {
        window.log.push(`move ${id} ${by}`);
        await new Promise((done) => setTimeout(done, 40));
        const at = notes.findIndex((x) => x.id === id);
        notes[at].text += '!';
        notes.splice(at + by, 0, notes.splice(at, 1)[0]);
        window.log.push('moved ' + id);
        tell();
      },
      watch: (listener) => { tell = listener; return () => { window.log.push('unwatched'); tell = () => {}; }; },
    });
    window.pane = window.port.show(document.getElementById('host'), 'My notes');
  });
}
const order = (t) => t.page.$$eval(q('item'), (all) => all.map((e) => e.dataset.id).join(''));
const log = (t) => t.page.evaluate(() => window.log);
const said = (t, line) => t.page.waitForFunction((line) => window.log.includes(line), line);
const settled = (t) => t.page.waitForTimeout(100);

const checks = {
  'the total follows every change and uses the row of the feature': async () => {
    const t = await form();
    await t.fill();
    assert.match(await t.text('total'), /€32\.00/);
    await t.put('days', '5');
    assert.match(await t.text('total'), /€40\.00/);
    await t.put('days', '15');
    assert.doesNotMatch(await t.text('total'), /€/);
    return t;
  },
  'a tool that is out can not be chosen': async () => {
    const t = await form();
    assert.deepEqual(await t.page.$$eval('option', (all) => all.map((o) => [o.value, o.disabled])), [['', false], ['drill', false], ['saw', false], ['jack', true]]);
    return t;
  },
  'each wrong field says so, nothing is sent and the first one is in focus': async () => {
    const t = await form();
    assert.equal(await t.has('tool-problem'), 0);
    await t.send();
    for (const f of ['tool', 'from', 'days', 'member', 'agree']) {
      assert.ok((await t.text(f + '-problem')).length > 3, f);
      assert.equal(await t.page.getAttribute(q(f), 'aria-invalid'), 'true');
    }
    assert.equal(await t.page.evaluate(() => document.activeElement.dataset.testid), 'tool');
    assert.deepEqual(await t.sent(), []);
    return t;
  },
  'the edges of each rule': async () => {
    const t = await form();
    await t.fill();
    await t.put('member', '1');
    await t.send();
    await t.put('member', '123456');
    for (const [f, bad, good] of [['from', '2026-12-24', '2026-12-25'], ['days', '0', '1'], ['days', '15', '14'], ['days', '1.5', '2'], ['member', '12345', '012345'],
      ['member', '1234567', '123456'], ['note', 'x'.repeat(201), 'x'.repeat(200)]]) {
      await t.put(f, bad);
      assert.equal(await t.has(f + '-problem'), 1, `${f} ${bad}`);
      await t.put(f, good);
      assert.equal(await t.has(f + '-problem'), 0, `${f} ${good}`);
    }
    return t;
  },
  'a field is there only when the tool needs it': async () => {
    const t = await form();
    await t.fill();
    assert.equal(await t.has('course'), 0);
    await t.put('tool', 'saw');
    await t.send();
    assert.equal(await t.has('course-problem'), 1);
    await t.put('course', 'C-9');
    await t.send();
    assert.deepEqual(await t.sent(), [{ tool: 'saw', from: '2026-12-28', days: 3, member: '123456', course: 'C-9', note: '' }]);
    return t;
  },
  'a double click sends once, and the receipt leads back to an empty form': async () => {
    const t = await form();
    await t.fill();
    await t.page.$eval(q('send'), (e) => { e.click(); e.form.requestSubmit(); });
    assert.equal(await t.page.isDisabled(q('send')), true);
    assert.match(await t.text('done'), /L-7.*€32\.00/);
    assert.equal((await t.sent()).length, 1);
    assert.equal(await t.has('send'), 0);
    await t.page.click(q('again'));
    for (const f of ['tool', 'from', 'days', 'member', 'note']) assert.equal(await t.page.inputValue(q(f)), '', f);
    assert.equal(await t.page.isChecked(q('agree')), false);
    return t;
  },
  'a refusal shows where it belongs and the entries stay': async () => {
    for (const [code, here, not] of [['taken', 'tool-problem', 'refusal'], ['blocked', 'refusal', 'tool-problem']]) {
      const t = await form({ code, detail: 'why: ' + code });
      await t.fill({ note: 'mine' });
      await t.send();
      assert.match(await t.text(here), new RegExp('why: ' + code));
      assert.equal(await t.has(not), 0);
      assert.equal(await t.page.inputValue(q('note')), 'mine');
      await t.page.close();
    }
  },
  'taking it down leaves nothing behind': async () => {
    const t = await form(undefined, { code: 'offline', detail: 'no answer' });
    assert.match(await t.text('refusal'), /no answer/);
    await t.page.evaluate(() => { window.pane.dispose(); window.pane.dispose(); });
    assert.deepEqual(await t.page.evaluate(() => [document.getElementById('host').childNodes.length, document.querySelectorAll('style').length]), [0, 0]);
    return t;
  },
  'a list keeps its elements when their order changes': async () => {
    const t = await board();
    await t.page.waitForSelector(q('item'));
    assert.equal(await order(t), 'abcd');
    await t.page.$eval('[data-id=c]', (e) => { e.mark = 'same'; });
    await t.page.press('[data-id=c]', 'ArrowUp');
    await said(t, 'moved c');
    await settled(t);
    assert.equal(await order(t), 'acbd');
    assert.deepEqual(await t.page.$eval('[data-id=c]', (e) => [e.mark, e.firstChild.data, e === document.activeElement]), ['same', 'C!', true]);
    assert.equal(await t.page.getAttribute('section', 'aria-label'), 'My notes');
    return t;
  },
  'a place of its own remembers and asks for itself': async () => {
    const t = await board();
    await t.page.waitForSelector('[title="about c"]');
    assert.deepEqual((await log(t)).filter((x) => x.startsWith('detail')), ['detail a', 'detail c']);
    assert.deepEqual(await t.page.$$eval(q('item'), (all) => all.map((e) => e.textContent)), ['A — <b>about a', 'B', 'C — <b>about c', 'D']);
    return t;
  },
  'a late answer never replaces a newer one': async () => {
    const t = await board();
    await t.page.waitForSelector(q('item'));
    await t.page.evaluate(() => { window.waits = { a: 80 }; });
    await t.page.fill(q('find'), 'a');
    await t.page.fill(q('find'), 'd');
    await said(t, 'given a');
    await said(t, 'given d');
    await settled(t);
    assert.equal(await order(t), 'd');
    return t;
  },
  'once is once, and only the wanted keys count': async () => {
    const t = await board();
    await t.page.waitForSelector(q('item'));
    await t.page.$eval('[data-id=a]', (e) => { e.click(); e.click(); });
    await said(t, 'moved a');
    await settled(t);
    assert.equal((await log(t)).filter((x) => x === 'move a 1').length, 1);
    await t.page.keyboard.press('x');
    await t.page.keyboard.press('Escape');
    await t.page.keyboard.press('y');
    assert.equal(await t.text('badge'), 'xy');
    assert.equal((await log(t)).at(-1), 'detail key y');
    assert.equal(await t.page.isVisible(q('badge')), true);
    return t;
  },
  'closing ends what it holds and what it hears': async () => {
    const t = await board();
    await t.page.waitForSelector(q('item'));
    const left = await t.page.evaluate(() => { const { close, count } = window.pane; close(); return [count, document.getElementById('host').childNodes.length]; });
    assert.deepEqual(left, [1, 0]);
    await t.page.keyboard.press('y');
    await settled(t);
    assert.equal((await log(t)).at(-1), 'unwatched');
    assert.equal(await t.page.evaluate(() => window.port.show(document.getElementById('host'), 'again').count), 2);
    return t;
  },
  'styles reach their elements and nothing else': async () => {
    const t = await board();
    await t.page.waitForSelector(q('item'));
    assert.deepEqual(await t.page.$eval(q('item'), (e) => { const s = getComputedStyle(e); return [s.color, s.padding, getComputedStyle(e, '::after').content]; }), ['rgb(1, 2, 3)', '7px', '"“`${1}"']);
    await t.page.evaluate(() => window.port.flash(document.getElementById('host')));
    assert.equal(await t.page.$eval(q('spark'), (e) => e.innerHTML), '<hr>none');
    return t;
  },
};

const started = Object.entries(checks).map(async ([name, check]) => {
  try {
    const t = await check();
    if (t) assert.deepEqual(t.errors, []);
    return `ok ${name}`;
  } catch (e) {
    return `FAILED ${name}: ${e.message.slice(0, 700)}`;
  }
});
for (const line of started) console.log(await line);
await browser.close();
