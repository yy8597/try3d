import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {Box3,Vector3} from 'three/webgpu';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {fillTileJoints} from './joints.js';
const spec=JSON.parse(readFileSync(new URL('../../references/finishes/bathroom-tiles.json',import.meta.url)));
const bytes=readFileSync(new URL('../../output/v23-connected-partition/photoreal/bathroom-detail.glb',import.meta.url));
const array=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength);
const digest=()=>createHash('sha256').update(new Uint8Array(array)).digest('hex'),originalDigest=digest();
const {scene}=await new GLTFLoader().parseAsync(array,'');
const unchanged=new Map(),backings=new Map();scene.updateMatrixWorld(true);
scene.traverse(o=>{if(!o.isMesh)return;if(/^Grout[ _]backing/.test(o.name))backings.set(o.name,new Box3().setFromObject(o));else unchanged.set(o,Array.from(o.geometry.attributes.position.array));});
const result=fillTileJoints(scene,spec);assert.ok(result.count>0);assert.equal(result.count,backings.size);
const faces=new Set();
for(const r of result.records){
 const mesh=scene.getObjectByName(r.name),box=new Box3().setFromObject(mesh),before=backings.get(r.name),axis=r.axis,front=r.sign>0?box.max[axis]:box.min[axis];
 faces.add(axis+':'+r.sign);
 const plane=axis==='x'?(r.sign>0?0:1.72):(r.sign>0?-1.96:0);
 // Check against the actual source tile face plane, 9mm into this room.
 const tileFront=plane+r.sign*.009;
 assert.ok(Math.abs((tileFront-front)*r.sign-.0002)<2e-7,r.name);
 assert.ok(Math.abs((r.sign>0?box.min[axis]:box.max[axis])-r.back)<2e-7);
 for(const other of ['x','y','z'].filter(a=>a!==axis)){
  assert.ok(Math.abs(box.min[other]-before.min[other])<2e-7);assert.ok(Math.abs(box.max[other]-before.max[other])<2e-7);
 }
 assert.equal(mesh.material.transparent,false);assert.equal(mesh.material.iridescence,0);assert.equal(mesh.material.roughness,.42);
 assert.ok((front-r.oldFront)*r.sign>.006,'original 7mm gap must be filled');
}
assert.equal(faces.size,4);assert.equal(fillTileJoints(scene,spec).count,0,'must be idempotent');
for(const [mesh,data] of unchanged)assert.deepEqual(Array.from(mesh.geometry.attributes.position.array),data);
assert.equal(digest(),originalDigest,'original binary asset must remain unchanged');
console.log(`Filled joints: ${result.count} actual source boxes, four wall orientations, 0.2mm recess; extents/tiles/structure/source binary unchanged.`);
