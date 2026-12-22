const t = await openTab('https://studio.youtube.com/video/uslvuy8XWVY/edit');
await sleep(8000);
console.log(t.url());
const s = await snapshot(t, {interactive:true});
console.log(s.tree);
