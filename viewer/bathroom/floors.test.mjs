import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {Scene} from 'three/webgpu';
import {addContextFloors} from './floors.js';
const model=JSON.parse(readFileSync(new URL('../../output/v23-connected-partition/model.json',import.meta.url)));
const original=JSON.stringify(model),scene=new Scene(),group=addContextFloors(scene,model);
assert.equal(group.parent,scene);assert.equal(group.isClippingGroup,undefined);
assert.equal(group.children.length,5);
for(const floor of group.children){
 assert.notEqual(floor.userData.roomId,'ROOM-02');
 assert.equal(floor.material.transparent,false);assert.equal(floor.material.opacity,1);
 floor.geometry.computeBoundingBox();
 assert(Math.abs(floor.geometry.boundingBox.min.y+.09)<1e-6);
 assert(Math.abs(floor.geometry.boundingBox.max.y)<1e-6);
 // Check the real triangulated slab volume, including concave room contours.
 const g=floor.geometry,p=g.attributes.position,index=g.index;let volume=0;
 const n=index?index.count:p.count;
 for(let i=0;i<n;i+=3){
  const a=index?index.getX(i):i,b=index?index.getX(i+1):i+1,c=index?index.getX(i+2):i+2;
  volume+=(p.getX(a)*(p.getY(b)*p.getZ(c)-p.getZ(b)*p.getY(c))+p.getY(a)*(p.getZ(b)*p.getX(c)-p.getX(b)*p.getZ(c))+p.getZ(a)*(p.getX(b)*p.getY(c)-p.getY(b)*p.getX(c)))/6;
 }
 assert(Math.abs(Math.abs(volume)/.09-floor.userData.sourceAreaM2)<.0001,floor.name);
}
assert.equal(JSON.stringify(model),original);
console.log('Opaque floors: five rooms, concave contours, slab height/area and source data preserved');
