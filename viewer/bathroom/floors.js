import {Group,Shape,Path,ExtrudeGeometry,Mesh,MeshStandardMaterial,DoubleSide} from 'three/webgpu';

// Bathroom floor is already in the detail GLB. Add the other room slabs from
// authoritative millimetre contours, outside the camera-only wall clip group.
export function addContextFloors(scene,model){
 const group=new Group();group.name='Opaque room floor context';
 const material=new MeshStandardMaterial({color:0xe6e6df,roughness:.8,side:DoubleSide,transparent:false,opacity:1});
 for(const room of model.rooms){
  if(room.id==='ROOM-02')continue;
  const outlines=room.rings.filter(r=>r.role==='exterior');
  for(const ring of outlines){
   const shape=path(new Shape(),ring.points_mm);
   for(const hole of room.rings.filter(r=>r.role!=='exterior'))shape.holes.push(path(new Path(),hole.points_mm));
   const geometry=new ExtrudeGeometry(shape,{depth:.09,bevelEnabled:false,steps:1});
   geometry.rotateX(-Math.PI/2);geometry.translate(0,-.09,0);
   const floor=new Mesh(geometry,material);floor.name=room.id+' opaque floor';floor.castShadow=true;floor.receiveShadow=true;
   floor.userData.roomId=room.id;floor.userData.sourceAreaM2=room.area_m2;group.add(floor);
  }
 }
 scene.add(group);return group;
}
function path(target,points){
 points.forEach(([x,y],i)=>{const px=(x-5340)/1000,py=(2240-y)/1000;if(i===0)target.moveTo(px,py);else target.lineTo(px,py);});target.closePath();return target;
}
