const t = await openTab('https://studio.youtube.com/video/uslvuy8XWVY/edit');
await sleep(8000);
await t.getByRole('button', {name: '동영상 공개 상태 수정'}).click();
await sleep(3000);
await t.locator('tp-yt-paper-radio-button[name=PUBLIC]').click();
await sleep(1500);
console.log((await snapshot(t, {interactive:true})).tree);
