import * as THREE from 'three';

// Camera display and physical shadowing are independent; heights are plan data.
export function createSuspendedCeilings(data){
 const spec=data.rendering.white_model_ceiling,root=new THREE.Group();root.name='white_suspended_ceilings';
 const material=new THREE.MeshStandardMaterial({color:0xf7f7f5,roughness:.85,side:THREE.DoubleSide,colorWrite:false,depthWrite:false});
 const heights=new Map(spec.rooms.map(r=>[r.room_id,r.underside_mm]));
 for(const room of data.rooms){
  const rings=room.rings,shapes=rings.filter(r=>r.role==='exterior').map(r=>new THREE.Shape(r.points_mm.slice(0,-1).map(([x,y])=>new THREE.Vector2(x/1000,-y/1000))));
  // Current room rings have one exterior; retain any interior cut-outs.
  for(const hole of rings.filter(r=>r.role==='hole'))shapes[0].holes.push(new THREE.Path(hole.points_mm.slice(0,-1).map(([x,y])=>new THREE.Vector2(x/1000,-y/1000))));
  const geometry=new THREE.ExtrudeGeometry(shapes,{depth:spec.thickness_mm/1000,bevelEnabled:false});
  geometry.rotateX(-Math.PI/2);geometry.translate(-6.4,heights.get(room.id)/1000,-3.465);
  const mesh=new THREE.Mesh(geometry,material);mesh.name=room.id+'_suspended_ceiling';mesh.castShadow=true;mesh.receiveShadow=true;
  mesh.customDepthMaterial=new THREE.MeshDepthMaterial({side:THREE.DoubleSide,depthPacking:THREE.RGBADepthPacking});root.add(mesh);
 }
 return {root,lightHeight(roomId){return (heights.get(roomId)-spec.light_offset_below_mm)/1000;},setVisible(value){material.colorWrite=value;material.depthWrite=value;}};
}
