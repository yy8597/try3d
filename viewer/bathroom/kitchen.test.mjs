import assert from 'node:assert/strict';
import {captureRoomReflection} from '../kitchen/reflection.js';
import {readFile,writeFile,mkdtemp,rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {resolve,join,dirname} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {build} from 'esbuild';
const here=dirname(fileURLToPath(import.meta.url)),root=resolve(here,'../..'),temp=await mkdtemp(join(tmpdir(),'try3d-kitchen-'));
try{
 // Exercise the same capture seam used for the first view and every finish change.
 const card={visible:false},clipGroup={clippingPlanes:['camera-only']},environment={},surface={envMap:environment},materials=new Set([surface]);
 let captures=0;const probe={update(){captures++;assert.equal(card.visible,true);assert.equal(surface.envMap,null);assert.deepEqual(clipGroup.clippingPlanes,[]);}};
 for(let n=0;n<2;n++){
  captureRoomReflection({probe,renderer:{},scene:{},materials,card,clipGroup});
  assert.equal(card.visible,false);assert.equal(surface.envMap,environment);assert.deepEqual(clipGroup.clippingPlanes,['camera-only']);
 }
 assert.equal(captures,2);
 assert.throws(()=>captureRoomReflection({probe:{update(){throw Error('capture failed');}},renderer:{},scene:{},materials,card,clipGroup}));
 assert.equal(card.visible,false);assert.equal(surface.envMap,environment);assert.deepEqual(clipGroup.clippingPlanes,['camera-only']);
 const source=JSON.parse(await readFile(resolve(root,'output/v23-connected-partition/model.json'),'utf8')),original=JSON.stringify(source);
 const result=await build({stdin:{contents:"export {createKitchenScene} from './viewer/kitchen/scene.js'; export {Box3,DataTexture} from 'three/webgpu';",resolveDir:root},nodePaths:[resolve(here,'node_modules')],bundle:true,format:'esm',write:false});
 const path=join(temp,'scene.mjs');await writeFile(path,result.outputFiles[0].text);const {createKitchenScene,Box3,DataTexture}=await import(pathToFileURL(path));
 const {root:scene,size,setFixtureFinish}=createKitchenScene(source,{woodMap:new DataTexture(new Uint8Array([160,120,80,255]),1,1)});scene.updateMatrixWorld(true);
 assert.equal(JSON.stringify(source),original,'finishes do not mutate authoritative structure');
 assert.ok(Math.abs(size.split-(890+700*2/3)/1000)<1e-9);assert.equal(size.height,2.330);
 const bounds=name=>new Box3().setFromObject(scene.getObjectByName(name));
 const fixture=id=>scene.children.find(o=>o.name==='white_fixtures_provisional').children.find(o=>o.userData.fixture_id===id);
 const hoodSurface=fixture('F06').children[0],heaterSurface=fixture('F09').children[0];
 assert.equal(hoodSurface.material.metalness,1);assert.equal(heaterSurface.material.metalness,1);
 assert.equal(fixture('F08').children[0].material.metalness,0);assert.equal(fixture('F08').children[0].material.clearcoat,1);
 assert.ok(fixture('F04').children.filter(m=>m.userData.surface==='countertop').every(m=>m.material.metalness===1));
 const cabinet=fixture('F04').children[0];assert.equal(cabinet.material.metalness,0);
 const countertop=fixture('F04').children.find(m=>m.userData.surface==='countertop');
 assert.ok(countertop.material.normalMap&&countertop.material.roughnessMap,'brushing uses surface normal and roughness maps');
 assert.ok(countertop.material.anisotropy>=.5);assert.notEqual(countertop.material,hoodSurface.material,'countertop brushing is independent of appliance finishes');
 const beforeNormal=countertop.material.normalMap;

 setFixtureFinish('F06','black_glass');assert.equal(hoodSurface.material.metalness,0);assert.ok(hoodSurface.material.color.r<.02);assert.equal(heaterSurface.material.metalness,1);
 setFixtureFinish('F09','white_glass');assert.equal(heaterSurface.material.clearcoat,1);assert.ok(heaterSurface.material.color.r>.8);assert.ok(hoodSurface.material.color.r<.02);
 setFixtureFinish('F06','white_glass');setFixtureFinish('F09','black_glass');assert.ok(hoodSurface.material.color.r>.8);assert.ok(heaterSurface.material.color.r<.02);
 setFixtureFinish('F06','stainless');setFixtureFinish('F09','stainless');
 assert.equal(countertop.material.normalMap,beforeNormal,'appliance switching preserves brushed countertop');
 const supportMaterial=fixture('F08').children[1].material,steelHoodMaterial=hoodSurface.material;
 for(const key of ['stainless','black_glass','white_glass']){
  setFixtureFinish('F08',key);
  assert.equal(fixture('F08').children[0].material.metalness,key==='stainless'?1:0);
  assert.equal(fixture('F08').children[1].material,supportMaterial,'hob switching preserves burner and pan support material');
  assert.equal(hoodSurface.material,steelHoodMaterial,'hob switching does not affect hood');
 }


 const low=bounds('east_lower_tiles'),upper=bounds('east_upper_tiles');
 const panel=bounds('white_enamel_hob_backsplash');
 const hobPlateBounds=new Box3().setFromObject(fixture('F08').children[0]);
 const counterBounds=new Box3().setFromObject(countertop);
 assert.ok(Math.abs(hobPlateBounds.max.x-size.width)<1e-5&&Math.abs(counterBounds.max.x-size.width)<1e-5,'hob plate and countertop meet the east wall without a gap');
 assert.ok(Math.abs(panel.min.y-.850)<1e-5&&Math.abs(panel.max.y-size.split)<1e-5,'enamel covers countertop to tile split');
 assert.ok(Math.abs(panel.max.z-panel.min.z-size.depth*.95)<1e-5,'enamel spans 95% of east wall');
 assert.ok(Math.abs(panel.min.z-size.depth*.025)<1e-5&&Math.abs(panel.max.z-size.depth*.975)<1e-5,'enamel leaves equal margins at both wall ends');
 assert.ok(panel.max.x<low.min.x-.0005,'enamel is in front of tiles, without coplanar overlap');

 assert.ok(Math.abs(low.max.y-(size.split-.00075))<1e-5);assert.ok(Math.abs(upper.min.y-(size.split+.00075))<1e-5);
 assert.ok(Math.abs(upper.max.y-(size.height-.00075))<1e-5);
 const hood=scene.children.find(o=>o.name==='white_fixtures_provisional').children.find(o=>o.userData.fixture_id==='F06');
 const hob=scene.children.find(o=>o.name==='white_fixtures_provisional').children.find(o=>o.userData.fixture_id==='F08');
 assert.ok(Math.abs(new Box3().setFromObject(hood).min.y-new Box3().setFromObject(hob).max.y-.7)<1e-5);
 const window=source.openings.find(o=>o.id==='N03');
 for(const key of ['lower','upper']){
  const positions=scene.getObjectByName('north_'+key+'_tiles').geometry.attributes.position;
  for(let i=0;i<positions.count;i++){
   const x=positions.getX(i)*1000+size.x0,y=positions.getY(i)*1000;
   assert.ok(!(x>window.box_mm[0]+1&&x<window.box_mm[2]-1&&y>window.sill_mm+1&&y<window.head_mm-1),'tiles must not block the window');
  }
 }
 assert.ok(scene.userData.tileCounts.lower>200&&scene.userData.tileCounts.upper>10);
 assert.ok(scene.userData.tileCounts.floor>15);assert.ok(bounds('floor_grout').max.y<=1e-6);
 for(const o of scene.children.filter(o=>o.name.startsWith('wood_grain_tile_'))){const b=new Box3().setFromObject(o);assert.ok(b.min.x>=0&&b.max.x<=size.width+.001&&b.min.z>=0&&b.max.z<=size.depth+.001);assert.ok(b.max.y-bounds('floor_grout').max.y>=.00015,'wood tile surface must clear grout backing, not share its depth');}
 for(const plank of scene.children.filter(o=>o.name.startsWith('wood_grain_tile_'))){
  assert.ok(plank.material.map,'reference bitmap is applied to each plank');
  const p=plank.geometry.attributes.position,uv=plank.geometry.attributes.uv;
  for(let i=1;i<p.count;i++){
   assert.ok(Math.abs((uv.getX(i)-uv.getX(0))*plank.userData.nominal_width_m-(p.getZ(i)-p.getZ(0)))<1e-6,'grain width uses each mixed board width');
   assert.ok(Math.abs((uv.getY(i)-uv.getY(0))*plank.userData.nominal_length_m-(p.getX(i)-p.getX(0)))<1e-6,'grain follows rotated X axis, including cut tiles');
  }
 }
 const widths=new Set(scene.children.filter(o=>o.name.startsWith('wood_grain_tile_')).map(o=>o.userData.nominal_width_m));
 assert.ok(widths.size>=3,'actual floor contains multiple plank widths');
 const offline=await readFile(resolve(root,'offline/kitchen-offline.html'),'utf8');
 assert.ok(offline.includes('window.KITCHEN_MODEL='));assert.ok(offline.includes('window.KITCHEN_WOOD_TEXTURE="data:image/png;base64,'),'standalone embeds reference texture');assert.ok(!/<script[^>]+src=|<link[^>]+stylesheet/.test(offline));assert.ok(offline.includes('href="index.html"'));
 const asset=await readFile(resolve(root,source.rendering.kitchen_preview.floor.albedo));
 assert.ok(offline.includes(asset.toString('base64')),'offline texture bytes match the current reference asset');
 const embedded=offline.match(/window.KITCHEN_MODEL=(\{.*?\});window.KITCHEN_WOOD_TEXTURE=/s);assert.deepEqual(JSON.parse(embedded[1]),source);
 console.log('Kitchen: 2/3 split, tile bounds/window cuts, actual 700mm hood clearance, floor bounds, immutable source and standalone data passed.');
}finally{await rm(temp,{recursive:true,force:true});}
