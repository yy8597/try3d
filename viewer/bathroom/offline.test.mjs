import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import vm from 'node:vm';

const folder=new URL('../../output/v23-connected-partition/',import.meta.url);
const html=await readFile(new URL('../../offline/bathroom-offline.html',import.meta.url),'utf8');
assert(!/<(?:script|link|img)\b[^>]*(?:src|href)=/i.test(html),'HTML must not reference external assets');
assert(html.includes("connect-src data: blob:"),'network access must be blocked by CSP');
assert(!html.includes('/*INLINE_'),'all template markers replaced');
const scripts=[...html.matchAll(/<script\b([^>]*)>([\s\S]*?)<\/script>/gi)];
assert.equal(scripts.length,2);
const embedded=JSON.parse(scripts[0][2]);
const binary=Buffer.from(embedded.config.model.split(',')[1],'base64');
assert.deepEqual(binary,await readFile(new URL('photoreal/bathroom-detail.glb',folder)));
assert.equal(createHash('sha256').update(binary).digest('hex'),embedded.config.asset_sha256);
assert.deepEqual(embedded.model,JSON.parse(await readFile(new URL('model.json',folder),'utf8')));
for(const [i,kind] of ['green','white'].entries()){
 assert.deepEqual(Buffer.from(embedded.heightMaps[i].split(',')[1],'base64'),await readFile(new URL('photoreal/'+embedded.config.height_maps[kind].file,folder)));
}
new vm.Script(scripts[1][2]); // Classic script syntax: no module imports/top-level await.
assert(!/import\s*\(/.test(scripts[1][2]),'no lazy module fetches');
assert.equal(embedded.config.shower_preview.curtain_rod_height_m,2.38);
console.log('Offline HTML: embedded scene/texture bytes and model match sources; classic bundle parses; network blocked.');
