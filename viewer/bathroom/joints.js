import {Box3,Vector3,MeshPhysicalMaterial} from 'three/webgpu';

// Raise only the existing grout backing boxes' room-facing surfaces. Original
// face extents/openings and tile bevels stay intact; source GLB is never edited.
export function fillTileJoints(model,spec){
 const finish=spec.grout_finish;if(!finish)return {count:0};
 model.updateMatrixWorld(true);
 const materials=new Map(),records=[];
 model.traverse(mesh=>{
  if(!mesh.isMesh||!/^Grout[ _]backing/.test(mesh.name)||mesh.userData.filledJoint)return;
  const before=new Box3().setFromObject(mesh),size=before.getSize(new Vector3()),center=before.getCenter(new Vector3());
  const axis=size.x<size.z?'x':'z';
  const low=axis==='x'?0:-1.96,high=axis==='x'?1.72:0;
  const positive=Math.abs(center[axis]-low)<Math.abs(center[axis]-high),sign=positive?1:-1;
  const plane=positive?low:high;
  const oldFront=positive?before.max[axis]:before.min[axis],back=positive?before.min[axis]:before.max[axis];
  const target=plane+sign*(finish.tile_face_offset_mm-finish.surface_recess_mm)/1000;
  const advance=(target-oldFront)*sign;
  if(advance<0)throw Error('填缝面已经高于目标，请检查饰面版本。');
  const inverse=mesh.matrixWorld.clone().invert(),geometry=mesh.geometry.clone(),position=geometry.attributes.position;
  for(let i=0;i<position.count;i++){
   const world=new Vector3().fromBufferAttribute(position,i).applyMatrix4(mesh.matrixWorld);
   const t=Math.max(0,Math.min(1,(world[axis]-back)/(oldFront-back)));
   world[axis]+=sign*advance*t;world.applyMatrix4(inverse);position.setXYZ(i,...world.toArray());
  }
  position.needsUpdate=true;geometry.computeBoundingBox();geometry.computeBoundingSphere();mesh.geometry=geometry;
  const original=mesh.material;
  if(!materials.has(original))materials.set(original,new MeshPhysicalMaterial({
   name:'Filled resin joint (provisional)',color:finish.colour,roughness:finish.roughness,
   metalness:0,ior:1.5,clearcoat:finish.clearcoat,clearcoatRoughness:finish.clearcoat_roughness,side:original.side
  }));
  mesh.material=materials.get(original);mesh.userData.filledJoint=true;
  records.push({name:mesh.name,axis,sign,back,oldFront,target,recessMm:finish.surface_recess_mm});
 });
 return {count:records.length,records};
}
