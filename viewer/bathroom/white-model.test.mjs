import assert from 'node:assert/strict';
import {readFile,mkdtemp,writeFile,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {build} from 'esbuild';
import {Box3} from 'three/webgpu';

const root=fileURLToPath(new URL('../../',import.meta.url)),folder=await mkdtemp(join(tmpdir(),'try3d-white-test-'));
try{
 const source=resolve(root,'output/v23-connected-partition/photoreal');
 const config=JSON.parse(await readFile(join(source,'preview-scene.json'),'utf8'));
 globalThis.window={WHITE_BATHROOM_CONFIG:config,WHITE_BATHROOM_ASSET:'data:model/gltf-binary;base64,'+(await readFile(join(source,config.model))).toString('base64')};
 globalThis.ProgressEvent=class extends Event{constructor(type,options){super(type);Object.assign(this,options);}};
 const bundle=await build({entryPoints:[resolve(root,'viewer/bathroom-white.js')],bundle:true,format:'esm',write:false,alias:{three:resolve(root,'viewer/vendor/three.module.js')}});
 const path=join(folder,'white.mjs');await writeFile(path,bundle.outputFiles[0].text);
 const {createBathroomWhite}=await import(pathToFileURL(path));
 const result=await createBathroomWhite({});result.root.updateMatrixWorld(true);
 assert.equal(result.root.userData.meshCount,58);
 const meshes=[];result.root.traverse(o=>{if(o.isMesh)meshes.push(o);});
 assert.ok(meshes.some(o=>o.name.startsWith('Shower_curtain_gathered')));
 for(const mesh of meshes){
  assert.ok(/^(Shower_|Aluminium_ceiling|Limestone_floor)/.test(mesh.name),'only requested props, no duplicated walls/toilet');
  assert.equal(mesh.material.map,null,'white model has no finish maps');
  const b=new Box3().setFromObject(mesh);
  assert.ok(b.min.x>=-1.07&&b.max.x<=.67&&b.min.z>=-3.20&&b.max.z<=-1.21,'new props must stay inside bathroom in house frame');
 }
 const curtain=meshes.find(o=>o.name.startsWith('Shower_curtain_gathered')),b=new Box3().setFromObject(curtain);
 assert.ok(Math.abs(b.min.y-.23)<.002&&Math.abs(b.max.y-2.33)<.002,'raised curtain heights retained');
 result.setCeilingVisible(true);result.ceiling.traverse(o=>{if(o.isMesh)assert.equal(o.material.colorWrite,true);});
 result.setCeilingVisible(false);result.ceiling.traverse(o=>{if(o.isMesh){assert.equal(o.material.colorWrite,false);assert.equal(o.castShadow,true);}});
 const html=await readFile(resolve(root,'offline/index.html'),'utf8');
 assert.ok(!html.includes('type="module"'));assert.ok(html.includes('window.WHITE_BATHROOM_ASSET="data:'));
 assert.ok(html.includes('href="bathroom-offline.html"'));assert.ok(!/id="showFinishes"[^>]*checked/.test(html));
 console.log('Whole-house white model: 58 bathroom meshes, correct global bounds/heights, no duplicate walls/toilet, opaque ceiling shadows, default offline white mode passed.');
}finally{delete globalThis.window;delete globalThis.ProgressEvent;await rm(folder,{recursive:true,force:true});}
