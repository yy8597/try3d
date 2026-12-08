import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Box3} from 'three/webgpu';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
const parse=async path=>{const b=readFileSync(new URL(path,import.meta.url));const scene=(await new GLTFLoader().parseAsync(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),'')).scene;scene.updateMatrixWorld(true);return scene;};
const [current,old]=await Promise.all([parse('../../output/v23-connected-partition/photoreal/bathroom-detail.glb'),parse('../../output/v23-connected-partition/history/before-equal-wall-panels/photoreal/bathroom-detail.glb')]);
const meshes=(scene,prefix)=>{const result=[];scene.traverse(o=>{if(o.isMesh&&o.name.startsWith(prefix))result.push(o);});return result;};
function bounds(items){const box=new Box3();for(const mesh of items)box.union(new Box3().setFromObject(mesh));return box;}
const green=meshes(current,'green_tile');assert.equal(green.length,260);
const greens=bounds(green);assert.ok(Math.abs((greens.max.z-greens.min.z)-.979)<1e-5,'green visible span is 979mm after 1mm end grout');assert.ok(Math.abs(greens.max.z+.98)<1e-5,'green must end at Y1260 in the 1960mm room');
const whiteEast=meshes(current,'white_tile').filter(o=>{const b=new Box3().setFromObject(o);return b.min.x>1.70;});
assert.equal(whiteEast.length,12);const whites=bounds(whiteEast);assert.ok(Math.abs((whites.max.z-whites.min.z)-.98)<1e-5,'white visible span is 980mm');assert.ok(Math.abs(whites.min.z+.98)<1e-5);
const before=bounds(meshes(old,'F01')),after=bounds(meshes(current,'F01'));
assert.equal(meshes(current,'F01').length,meshes(old,'F01').length);
for(const side of ['min','max'])for(const axis of ['x','y','z'])assert.ok(Math.abs(after[side][axis]-before[side][axis]-(axis==='z'?.05:0))<2e-6,'toilet rigid shift must be 50mm only');
for(const beforeMesh of meshes(old,'walls_')){
 const afterMesh=current.getObjectByName(beforeMesh.name);assert.ok(afterMesh);
 const a=new Box3().setFromObject(afterMesh),b=new Box3().setFromObject(beforeMesh);
 for(const axis of ['x','y','z'])for(const side of ['min','max'])assert.ok(Math.abs(a[side][axis]-b[side][axis])<1e-6);
}
console.log('Actual GLB: green/white split at room midpoint, 260 green pieces, toilet rigidly shifted 50mm, structural walls unchanged.');

const shower=meshes(current,'Shower_');assert.ok(shower.length>=18,'shower, curb and curtain must survive GLB export');
for(const prefix of ['Shower_water_curb','Shower_rain_head','Shower_curtain_gathered','Shower_curtain_rod'])assert.ok(meshes(current,prefix).length,prefix);
const curb=bounds(meshes(current,'Shower_water_curb'));assert.ok(Math.abs(curb.max.y-.04)<1e-5);assert.ok(Math.abs((curb.min.z+curb.max.z)/2+.98)<1e-5);
const curtain=bounds(meshes(current,'Shower_curtain_gathered'));assert.ok(curtain.min.x>1.3&&curtain.max.x<1.7,'curtain gathered at toilet wall end');assert.ok(Math.abs(curtain.min.y-.23)<.002&&Math.abs(curtain.max.y-2.33)<.002);
console.log('Shower white model, 40mm curb and gathered curtain are present in actual GLB.');

const floorTiles=meshes(current,'Limestone_floor_tile'),ceilingPanels=meshes(current,'Aluminium_ceiling_panel');
assert.equal(floorTiles.length,12);assert.equal(ceilingPanels.length,24);
const floorBounds=bounds(floorTiles),ceilingBounds=bounds(ceilingPanels);
assert.ok(Math.abs(floorBounds.max.y)<1e-6,'floor finish retains original datum');
assert.ok(Math.abs(ceilingBounds.min.y-2.59)<1e-5,'ceiling finish underside is 2590mm');
assert.ok(meshes(current,'Opaque_ceiling').length,'original light blocking roof retained');
const {applyBathroomSurfaces}=await import('./surfaces.js');
const spec=JSON.parse(readFileSync(new URL('../../references/finishes/bathroom-surfaces.json',import.meta.url)));
const wallMaterial=green[0].material,wallColour=wallMaterial.color.clone();
applyBathroomSurfaces(current,spec);
assert.ok(floorTiles[0].material.map.isDataTexture);assert.equal(floorTiles[0].material.map.image.width,256);
assert.equal(floorTiles[0].material.bumpScale,spec.floor.bump_scale_m);
assert.ok(wallMaterial.color.equals(wallColour),'floor stone must not recolour wall tiles');
assert.ok(new Set(floorTiles[0].material.map.image.data).size>20,'stone texture has tonal variation');
console.log('Ceiling 24 panels at 2590mm; floor 12 stone tiles at original datum; local texture and wall isolation passed.');
assert.equal(spec.floor.decorative_grid_mm,150,'150mm is the decorative cell, not the full slab');
assert.deepEqual(spec.floor.tile_mm,[600,600]);
const pixels=floorTiles[0].material.map.image.data,red=(x,y)=>pixels[(y*256+x)*4];
assert.ok(red(63,32)<red(32,32)-5,'150mm internal division appears inside the 600mm tile texture');
console.log('150mm decorative cells retain 600mm physical slabs with shallow internal seams.');
