import {readFile,writeFile} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {resolve,dirname} from 'node:path';
import {build} from 'esbuild';

const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../..');
const data=JSON.parse(await readFile(resolve(root,'output/v23-connected-partition/model.json'),'utf8'));
const config=JSON.parse(await readFile(resolve(root,'output/v23-connected-partition/photoreal/preview-scene.json'),'utf8'));
const uri=async(path,mime)=>`data:${mime};base64,${(await readFile(resolve(root,path))).toString('base64')}`;
const model=await uri('output/v23-connected-partition/photoreal/'+config.model,'model/gltf-binary');
const assets={};
for(const name of ['diffuse.jpg','normal.jpg','roughness.jpg'])assets['../assets/materials/interior-tiles/'+name]=await uri('assets/materials/interior-tiles/'+name,'image/jpeg');
const bundle=await build({absWorkingDir:here,entryPoints:[resolve(root,'viewer/viewer.js')],bundle:true,format:'iife',target:'es2022',minify:true,legalComments:'inline',write:false,alias:{three:resolve(root,'viewer/vendor/three.module.js')}});
const json=value=>JSON.stringify(value).replace(/</g,'\\u003c');
const readStyle=await readFile(resolve(root,'viewer/style.css'),'utf8');
let html=await readFile(resolve(root,'viewer/index.html'),'utf8');
html=html.replace(/<script type="importmap">[\s\S]*?<\/script>/,'')
 .replace('<link rel="stylesheet" href="style.css">',()=>'<style>'+readStyle+'</style>');
// Inline the same viewer and data; the advanced preview remains a sibling file.
html=html.replace(/<script src="[^\"]*model-data.js(?:\?[^"]*)?"><\/script>/,()=>`<script>window.WHITE_MODEL=${json(data)};window.WHITE_BATHROOM_CONFIG=${json(config)};window.WHITE_BATHROOM_ASSET=${json(model)};window.WHITE_ASSETS=${json(assets)};</script>`)
 .replace(/<script type="module" src="viewer.js[^"]*"><\/script>/,()=>'<script>'+bundle.outputFiles[0].text.replace(/<\//g,'<\\/')+'</script>')
 .replace('href="bathroom/"','href="bathroom-offline.html"')
 .replace('href="kitchen/"','href="kitchen-offline.html"')
 .replace('默认实时增强；渐进32采样手动切换、手动开始。旧烘焙试验保留，布局未更新。','进阶离线版提供实时增强材质预览；渐进与旧烘焙入口保留在原网页。');
await writeFile(resolve(root,'offline/index.html'),html);
console.log('offline/index.html: default whole-house white model, advanced bathroom is a sibling link.');
