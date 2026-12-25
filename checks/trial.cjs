// Run from the repository root with Node 22, Python 3 and playwright-core.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {execFileSync} = require('node:child_process');
const {createHash} = require('node:crypto');
const {chromium} = require('playwright-core');

async function hash(file) {
  const h = createHash('sha256');
  for await (const bytes of fs.createReadStream(file)) h.update(bytes);
  return h.digest('hex');
}

async function check() {
  const browser = await chromium.launch({headless:true, channel:process.env.BROWSER_CHANNEL || undefined});
  const root = fs.mkdtempSync(path.resolve('tmp-trial-'));
  const sample = path.join(root,'browser.bin');
  const reference = path.join(root,'sample-256MiB.bin');
  try {
    const guide = await browser.newPage({viewport:{width:320,height:720}});
    const writes = [];
    const base = 'https://zaki-zzz.github.io/LanMend/trial/?';
    const guideRequests = [];
    guide.on('request', r=>guideRequests.push(r.url()));
    await guide.exposeFunction('recordWrite',url=>writes.push(url));
    await guide.addInitScript(()=>{
      Object.defineProperty(navigator,'clipboard',{value:{writeText:window.recordWrite}});
    });
    const local = pathToFileURL(path.resolve('trial/index.html')).href;
    await guide.goto(local+'?zh&invite=do-not-export#receiver');
    const initial = guideRequests.length;
    const copy = guide.locator('#copy-guide'), message = guide.locator('#guide-status');
    const manual = guide.locator('#guide-url');
    assert(await guide.locator('#receiver-steps').isVisible());
    assert.match(await copy.innerText(),/发送端/);
    await copy.click();
    await guide.getByText('已复制公开指南链接。').waitFor();
    assert.deepEqual(writes,[base+'zh#sender']);
    await guide.locator('#language').click();
    assert.equal(await message.innerText(),'');
    await guide.locator('#sender').click();
    await guide.getByRole('button',{name:'Copy receiver guide link'}).click();
    await guide.getByText('Public guide link copied.').waitFor();
    assert.deepEqual(writes,[base+'zh#sender',base+'en#receiver']);
    await guide.evaluate(()=>{navigator.clipboard.writeText=()=>Promise.reject(new Error('denied'));});
    await copy.click();
    assert.match(await message.innerText(),/manually/);
    assert(await manual.evaluate(el=>el.readOnly && el===document.activeElement &&
      el.selectionStart===0 && el.selectionEnd===el.value.length));
    assert.equal(await manual.inputValue(),base+'en#receiver');
    assert(await guide.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await guide.locator('#language').click();
    assert(await manual.isHidden());
    await guide.evaluate(()=>{navigator.clipboard.writeText=()=>new Promise(r=>{window.finishCopy=r;});});
    await copy.click();
    await guide.locator('#receiver').click();
    await guide.getByRole('button',{name:'复制发送端指南链接'}).waitFor();
    await guide.evaluate(()=>window.finishCopy());
    assert.equal(await message.innerText(),'');
    assert.equal(guideRequests.length,initial);
    await guide.close();

    const page = await browser.newPage({acceptDownloads:true,locale:'en-US'});
    const errors = [], requests = [];
    page.on('pageerror', e=>errors.push(e.message));
    page.on('request', r=>requests.push(r.url()));
    await page.goto(pathToFileURL(path.resolve('trial/index.html')).href);
    assert(requests.every(s=>s.startsWith('file:')));
    const before = requests.length;
    for (const form of ['local5','launch5','trial5','edit5']) {
      assert.equal(await page.locator('a[href*="template='+form+'.yml"]').count(),1);
    }
    for (const id of ['local','lan','send','receive','resume','updated']) {
      assert.equal(await page.locator('#'+id).count(),1);
    }
    assert.equal(await page.locator('html').getAttribute('lang'),'en');
    assert.equal(await page.locator('[data-file]').count(),5);
    assert.equal(await page.locator('#previous-mac').getAttribute('href'),'https://github.com/zaki-zzz/LanMend/releases/tag/v0.1.0-beta.4');
    const linux = 'LanMend-linux-amd64.tar.gz';
    for (const file of [linux, 'SHA256SUMS.txt','LanMend-windows-amd64.zip']) {
      const url = await page.locator('[data-file="' + file + '"]').getAttribute('href');
      assert.equal(url, 'https://github.com/zaki-zzz/LanMend/releases/download/v0.1.0-beta.5/' + file);
    }
    for (const width of [1080,375]) {
      await page.setViewportSize({width,height:810});
      for (const lang of ['zh-CN','en']) {
        await page.locator('#language').click();
        assert.equal(await page.locator('html').getAttribute('lang'),lang);
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        assert.match(await page.locator('#local').innerText(),lang==='en'?/Run local test/:/开始单机试跑/);
      }
    }

    for (const role of ['receiver','sender']) {
      await page.locator('#'+role).click();
      const panel = page.locator('#'+role+'-steps');
      await panel.waitFor({state:'visible'});
      assert.equal(await page.locator('.roles [aria-current]').getAttribute('id'),role);
      assert.equal(await panel.locator('details').count(),3);
      await panel.locator('summary').nth(1).click();
      await panel.locator('summary').nth(2).click();
      assert.match(await panel.innerText(),/128 MiB/);
      if (role==='receiver') assert.match(await panel.innerText(),/Refresh → B → Resume/);
      await page.locator('#language').click();
      assert.match(await panel.innerText(),role==='receiver'?/刷新 → B → 继续/:/私发新邀请/);
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.locator('#language').click();
    }
    const ratio = page.locator('#ratio');
    for (const [a,b,re] of [['0','268435456',/zero reuse/],['1','268435455',/>99.99%/],['268435456','0',/All bytes reused/],['0','-1',/whole bytes/],['1e2','268435356',/whole bytes/],['1','2',/whole bytes/],['134217728','134217728',/^50%/]]) {
      await page.locator('#saved-count').fill(a);
      await page.locator('#new-count').fill(b);
      assert.match(await ratio.innerText(),re);
    }
    await page.locator('#language').click();
    assert.match(await ratio.innerText(),/新收 50%/);
    await page.locator('#language').click();
    await page.locator('#new-count').fill('');
    assert.equal(await ratio.textContent(),'');
    const action = page.locator('#first button').first();
    await action.click();
    await action.click();
    assert.match(await page.locator('#first small').innerText(),/Under 30 s/);
    assert.equal(await page.locator('#second small').innerText(),'');
    await page.locator('#first .reset').click();
    assert.equal(await page.locator('#first small').innerText(),'');
    const download = page.waitForEvent('download');
    await page.locator('#make').click();
    await (await download).saveAs(sample);
    execFileSync('python',[path.resolve('make_sample.py')],{cwd:root});
    assert.equal(fs.statSync(sample).size,256*1024*1024);
    assert.equal(await hash(sample),await hash(reference));
    async function verify(id,f,ok) {
      await page.locator('#'+id).setInputFiles(f);
      await page.waitForFunction(id=>!document.getElementById(id).disabled,id);
      const result = page.locator('#'+id+'-status');
      assert((await result.textContent()).length>0);
      assert.equal((await result.getAttribute('data-error'))===null,ok);
    }
    await verify('sample',sample,true);
    await verify('changed',sample,false);
    const edited = page.waitForEvent('download');
    await page.locator('#edit').click();
    await (await edited).saveAs(reference);
    const receipts = JSON.parse(fs.readFileSync('checks/versions-win.json'));
    assert.equal(await hash(reference),receipts[2].rows[1].sha256);
    await verify('changed',reference,true);
    await verify('sample',reference,false);
    if (process.env.ARCHIVE_DIR) {
      for (const file of [linux,'LanMend-windows-amd64.zip']) {
        await verify('archive',path.resolve(process.env.ARCHIVE_DIR,file),true);
      }
    }
    await verify('sample',path.resolve('README.md'),false);
    const fd = fs.openSync(sample,'r+');
    try { fs.writeSync(fd,Buffer.from([0]),0,1,fs.statSync(sample).size-1); }
    finally { fs.closeSync(fd); }
    await verify('sample',sample,false);
    assert.match(await page.locator('#sample-status').textContent(),/256/);
    await verify('archive',path.resolve('README.md'),false);
    assert.equal(requests.length,before);
    assert.deepEqual(errors,[]);
    console.log('Trial guide passed: two languages, two viewports, clocks, byte comparison and no uploads.');
  } finally {
    await browser.close();
    for (const file of [sample,reference]) if (fs.existsSync(file)) fs.unlinkSync(file);
    fs.rmdirSync(root);
  }
}
check().catch(e=>{console.error(e);process.exitCode=1;});
