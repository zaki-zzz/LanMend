// Compare navigation in a single tab against the 36 archived page measurements.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { createServer } = require('node:http');
const { once } = require('node:events');
const { chromium, firefox, webkit } = require('playwright-core');

async function replay(browser, url) {
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  await page.goto(url + '#en/beyond/6/ba');
  const rows = JSON.parse(await page.locator('#measurements').textContent());
  assert.equal(Object.keys(rows).length, 36);
  const initial = await page.evaluateHandle(() => document);
  async function check(hash) {
    const [lang, mode, sample, order] = hash.split('/');
    const row = rows[[sample, mode, order].join('-')];
    const expected = {
      hash: '#' + hash, lang: lang === 'zh' ? 'zh-CN' : 'en', mode, sample, order,
      bytes: row[3].toLocaleString('en-US')
    };
    const observe = () => page.evaluate(() => ({
      hash: location.hash, lang: document.documentElement.lang,
      mode: document.querySelector('#cases [aria-pressed=true]').id,
      sample: document.querySelector('#sample').value,
      order: document.querySelector('#order').value,
      bytes: document.querySelector('#bytes').textContent
    }));
    const deadline = Date.now() + 2500;
    let state;
    do {
      state = await observe();
      if (JSON.stringify(state) === JSON.stringify(expected)) break;
      await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => resolve())));
    } while (Date.now() < deadline);
    assert.deepEqual(state, expected);
    assert.ok(await page.evaluate(original => document === original, initial));
  }
  const go = async hash => {
    await page.evaluate(value => { location.hash = value; }, hash);
    await check(hash);
  };
  await check('en/beyond/6/ba');
  await go('zh/single/1/ab');
  await page.goBack();
  await check('en/beyond/6/ba');
  await page.goForward();
  await check('zh/single/1/ab');
  await go('zh/shared/5/ba');
  await page.evaluate(() => { location.hash='en/unknown/7/other'; });
  await check('en/single/1/ab');
  await go('en/edge/6/ba');
  await page.evaluate(() => { location.hash='zh/pairs'; });
  await check('zh/pairs/1/ab');
  for (const key of Object.keys(rows)) {
    const [sample, mode, order] = key.split('-');
    for (const lang of ['en','zh']) await go([lang, mode, sample, order].join('/'));
  }
  await page.locator('#lang').click();
  assert.equal(await page.locator('html').getAttribute('lang'), 'en');
  assert.deepEqual(errors, []);
}

async function main() {
  const bytes = readFileSync('page-gap.html');
  const server = createServer((req, res) => {
    if (req.url !== '/page-gap.html') return res.writeHead(404).end();
    res.writeHead(200, {'Content-Type':'text/html; charset=utf-8'}).end(bytes);
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  try {
    for (const name of process.argv.length > 2 ? process.argv.slice(2) : ['chromium']) {
      const browser = await ({chromium,firefox,webkit}[name]).launch();
      try {
        await replay(browser, 'http://127.0.0.1:' + server.address().port + '/page-gap.html');
        console.log(name + ': 72 links, history, missing and invalid fields passed');
      } finally {
        await browser.close();
      }
    }
  } finally {
    server.close();
  }
}

main().catch(error => {console.error(error); process.exitCode = 1;});
