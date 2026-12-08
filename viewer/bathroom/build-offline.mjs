import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {resolve,dirname,basename} from 'node:path';
import {createHash} from 'node:crypto';
import {build} from 'esbuild';

// Run from any directory. Reject external GLB dependencies rather than silently
// shipping an HTML that only works beside the source assets.
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../..');
const source=resolve(root,'output/v23-connected-partition/photoreal');
const config=JSON.parse(await readFile(resolve(source,'preview-scene.json'),'utf8'));
const model=JSON.parse(await readFile(resolve(source,'../model.json'),'utf8'));
const glb=await readFile(resolve(source,config.model));
const gltf=JSON.parse(glb.subarray(20,20+glb.readUInt32LE(12)).toString());
for(const entry of [...(gltf.buffers||[]),...(gltf.images||[])]){
 if(entry.uri&&!entry.uri.startsWith('data:'))throw Error('GLB contains external resource: '+entry.uri);
}
const sha=createHash('sha256').update(glb).digest('hex');
if(sha!==config.asset_sha256)throw Error('GLB does not match manifest asset_sha256; re-export first.');
const dataUrl=(mime,bytes)=>`data:${mime};base64,${bytes.toString('base64')}`;
config.model=dataUrl('model/gltf-binary',glb);
const heightMaps=await Promise.all(['green','white'].map(async kind=>dataUrl('image/png',await readFile(resolve(source,config.height_maps[kind].file)))));
const bundle=await build({absWorkingDir:here,entryPoints:['offline.js'],bundle:true,format:'iife',target:'es2022',minify:true,legalComments:'inline',write:false});
// Escape HTML raw-text terminators, including arbitrary strings inside shaders.
const safe=value=>value.replace(/<\//g,'<\\/');
const builtAt=new Date().toISOString();
let html=await readFile(resolve(here,'offline-template.html'),'utf8');
for(const [marker,value] of Object.entries({
 '/*INLINE_STYLE*/':await readFile(resolve(here,'style.css'),'utf8'),
 '/*BUILD_INFO*/':`场景版本 ${sha.slice(0,12)} · 打包 ${builtAt}`,
 '/*INLINE_DATA*/':JSON.stringify({config,model,heightMaps}).replace(/</g,'\\u003c'),
 '/*INLINE_SCRIPT*/':safe(bundle.outputFiles[0].text)
}))html=html.replace(marker,()=>value);
const output=resolve(root,'offline/bathroom-offline.html');
await mkdir(dirname(output),{recursive:true});await writeFile(output,html);
await writeFile(output.replace('.html','.json'),JSON.stringify({revision:'V23-bathroom-offline-1',file:basename(output),bytes:Buffer.byteLength(html),built_at:builtAt,asset_sha256:sha,geometry_signature_sha256:config.geometry_signature_sha256,mode:'enhanced',embedded_assets:['bathroom-detail.glb','green-glaze-height.png','white-glaze-height.png','model.json','preview-scene.json','JavaScript bundle','CSS'],external_network_required:false,features:['orbit','space_drag_pan','first_person_walk','navigation_hints','arrow_pan','camera_cutaway_preserving_lighting','png_download'],progressive_included:false,baking_executed:false},null,2)+'\n');
console.log(`${output}\n${(Buffer.byteLength(html)/1024/1024).toFixed(2)} MiB · GLB ${sha.slice(0,12)}`);
