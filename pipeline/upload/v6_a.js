const t = await openTab('https://studio.youtube.com/channel/UCH4v-bWBXD1ah62KByDbAvQ/videos/upload?d=ud');
await sleep(7000);
const fp = pwd + '/massage_chair_relax_v6.mp4'; for (let k=0;k<60;k++){ try { await fs.access(fp); break; } catch(e){ await sleep(1000);} } await sleep(2500); await t.locator('input[type=file]').first().setInputFiles(fp);
await t.waitForSelector('#title-textarea #textbox', {timeout: 60000});
await sleep(3000);
const title = t.locator('#title-textarea #textbox');
await title.click(); await t.keyboard.press('Meta+A'); await t.keyboard.press('Backspace');
await title.type('안마의자 4구 롤러 마사지 3D 영상 (시안 v6)');
await sleep(1000);
const link = await t.evaluate(() => [...document.querySelectorAll('a')].map(a=>a.href).find(h=>/youtu\.be\/|watch\?v=|shorts\//.test(h)) || '');
console.log('LINK', link);
for (let k=0;k<25;k++){ const s = await t.evaluate(() => (document.querySelector('.progress-label')||{}).innerText || ''); console.log('P', s); if (/완료|확인|Checks|complete/i.test(s) && !/업로드 중/.test(s)) break; await sleep(3000); }
