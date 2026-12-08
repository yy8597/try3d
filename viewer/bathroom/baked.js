import * as THREE from 'three/webgpu';
import {texture,uv,vec3,Fn,positionWorld,pmremTexture} from 'three/tsl';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {HDRLoader} from 'three/addons/loaders/HDRLoader.js';

// Owns atlas UVs, diffuse/specular separation and the local reflection probe.
// The progressive scene never receives baked materials or probe lighting.
export async function loadBakedScene(renderer,base,heightMaps,sourceScene){
 const glaze=sourceScene.height_maps;
 const settings=await(await fetch(base+'baked-lighting.json')).json();
 const [{scene:model},lightmap]=await Promise.all([
  new GLTFLoader().loadAsync(base+settings.model),new HDRLoader().loadAsync(base+settings.lightmap)
 ]);
 lightmap.flipY=false;lightmap.channel=settings.uv_channel;
 const scene=new THREE.Scene();scene.background=new THREE.Color(.2016,.2268,.28);scene.add(model);
 const materials=new Map();let triangles=0,meshes=0;
 model.traverse(ob=>{
  if(!ob.isMesh)return;meshes++;triangles+=(ob.geometry.index?.count??ob.geometry.attributes.position.count)/3;
  if(!ob.geometry.attributes.uv1)throw Error('烘焙模型缺少独立光照UV。');
  function convert(source){
   if(materials.has(source))return materials.get(source);
   const mat=new THREE.MeshPhysicalNodeMaterial();mat.name=source.name;
   for(const key of ['roughness','metalness','clearcoat','clearcoatRoughness','ior','side'])if(source[key]!==undefined)mat[key]=source[key];
   // Normalized bake already includes direct + indirect diffuse. Zero live
   // diffuse prevents unoccluded environment light from being counted twice.
   // Dielectric F0 and clearcoat stay view dependent, independent of albedo.
   mat.colorNode=vec3(0);
   const emission=source.emissive.clone().multiplyScalar(source.emissiveIntensity);
   mat.emissiveNode=texture(lightmap,uv(1)).rgb.mul(source.color).add(emission);
   const kind=source.name.startsWith('Sage glaze')?'green':source.name.startsWith('White glazed')?'white':null;
   if(kind){mat.bumpMap=heightMaps[kind==='green'?0:1];mat.bumpScale=glaze[kind].bump_scale_m;}
   materials.set(source,mat);return mat;
  }
  ob.material=Array.isArray(ob.material)?ob.material.map(convert):convert(ob.material);
 });
 // Analytical area lights are invisible to a cube capture. Represent their
 // luminous surfaces in the probe, using the same position, area and power.
 // These cards do not add diffuse light (already baked) or open the ceiling.
 for(const s of sourceScene.lights){
  const card=new THREE.Mesh(new THREE.PlaneGeometry(s.width_m,s.height_m),new THREE.MeshBasicNodeMaterial());
  const radiance=s.power_w/(Math.PI*s.width_m*s.height_m);
  card.material.colorNode=vec3(...s.color).mul(radiance);
  card.position.fromArray(s.position);card.lookAt(new THREE.Vector3().fromArray(s.target));scene.add(card);
 }
 const target=new THREE.CubeRenderTarget(settings.reflection.resolution,{type:THREE.HalfFloatType,generateMipmaps:true,minFilter:THREE.LinearMipmapLinearFilter});
 const probe=new THREE.CubeCamera(.025,30,target);probe.position.fromArray(settings.reflection.position_m);scene.add(probe);
 // Capture diffuse + lamp emission before enabling reflectivity: no recursion,
 // and no six extra room renders on each pointer move.
 await renderer.compileAsync(scene,probe.children[0]);probe.update(renderer,scene);
 // Project the reflected ray onto the room box before sampling from the probe.
 // Without this correction, a small room's window highlight lands on the wrong
 // wall because the probe and the shaded fragment have different positions.
 const projectedEnvironment=Fn((_,builder)=>{
  const direction=builder.context.getUV();
  const safe=direction.sign().mul(direction.abs().max(.00001));
  const near=vec3(0,0,-1.96).sub(positionWorld).div(safe);
  const far=vec3(1.72,2.6,0).sub(positionWorld).div(safe);
  const exit=near.max(far),distance=exit.x.min(exit.y).min(exit.z).max(0);
  const corrected=positionWorld.add(direction.mul(distance)).sub(vec3(...settings.reflection.position_m));
  return pmremTexture(target.texture,corrected,builder.context.getTextureLevel());
 })();
 for(const mat of materials.values()){mat.envMap=target.texture;mat.envNode=projectedEnvironment;mat.envMapIntensity=1;mat.needsUpdate=true;}
 return {scene,settings,triangles,meshes};
}
