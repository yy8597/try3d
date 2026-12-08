import {ClippingGroup,Plane,Vector3,Vector4,Matrix4,WebGPUCoordinateSystem} from 'three/webgpu';
import {uniform,uniformArray} from 'three/tsl';
import {wgslTagFn,rayStruct,ndcToCameraRay} from 'three-mesh-bvh/webgpu';

// A camera-only cutaway. Geometry, material opacity and secondary/shadow rays
// stay intact; the raster clip group explicitly does not clip shadows.
export function createCutaway(camera){
 const min=new Vector3(0,0,-1.96),max=new Vector3(1.72,2.6,0),inset=.012;
 const groups=[],planes=[],world=uniform(new Matrix4()),projection=uniform(new Matrix4());
 const equations=uniformArray(Array.from({length:3},()=>new Vector4())),count=uniform(0,'int');
 let enabled=true;
 function update(){
  planes.length=0;
  if(enabled){
   for(const axis of ['x','y','z']){
    const sign=camera.position[axis]<min[axis]?1:camera.position[axis]>max[axis]?-1:0;
    if(!sign)continue;
    const normal=new Vector3();normal[axis]=sign;
    const edge=sign>0?min[axis]+inset:max[axis]-inset;
    planes.push(new Plane(normal,-sign*edge));
   }
  }
  count.value=planes.length;
  for(let i=0;i<3;i++)equations.array[i].set(...(planes[i]?[...planes[i].normal.toArray(),planes[i].constant]:[0,0,0,0]));
  for(const group of groups)group.clippingPlanes=planes;
 }
 camera.getCameraRayFn=()=>({
  fn:wgslTagFn`
   fn getCameraRay(pixel:vec2u,sample:vec2f,resolution:vec2f,ray:ptr<function,${rayStruct}>) -> bool {
    let ndc=(vec2f(pixel)+sample)/resolution*2.0-vec2f(1.0);
    *ray=${ndcToCameraRay}(ndc,${world},${projection});
    var entry=0.0;
    for(var i=0;i<${count};i++){
     let plane=${equations}[i];
     let denominator=dot(plane.xyz,ray.direction);
     if(denominator>0.000001){entry=max(entry,-(dot(plane.xyz,ray.origin)+plane.w)/denominator);}
    }
    // Only the initial camera ray is advanced. All bounced light sees the
    // original opaque room, including the wall/roof passed by the camera.
    // A context floor in front of the room entry must remain camera-visible.
    // Keep its original ray rather than jumping past the opaque floor slab.
    if(abs(ray.direction.y)>0.000001){
     let floorDistance=-ray.origin.y/ray.direction.y;
     let floorPoint=ray.origin+ray.direction*floorDistance;
     let outsideBathroom=floorPoint.x<0.0 || floorPoint.x>1.72 || floorPoint.z< -1.96 || floorPoint.z>0.0;
     if(floorDistance>0.0 && floorDistance<entry && outsideBathroom){entry=0.0;}
    }
    if(entry>0.0){ray.origin+=ray.direction*(entry+0.0001);}
    return true;
   }
  `,
  update:()=>{camera.coordinateSystem=WebGPUCoordinateSystem;camera.updateMatrixWorld();camera.updateProjectionMatrix();world.value.copy(camera.matrixWorld);projection.value.copy(camera.projectionMatrixInverse);update();return false;},
  getRayOriginBounds:(box,transform)=>{transform.identity();return box.set(min,max).expandByPoint(camera.position);}
 });
 return {
  wrap(object){const group=new ClippingGroup();group.clipShadows=false;group.add(object);groups.push(group);update();return group;},
  setEnabled(value){enabled=value;update();},update,
  get planeCount(){return planes.length;}
 };
}
