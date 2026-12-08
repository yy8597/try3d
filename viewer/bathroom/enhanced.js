import {fillTileJoints} from './joints.js';
import * as THREE from 'three/webgpu';
import {pass,mrt,output,normalView,roughness,vec3,vec4,mix,Fn,positionWorld,pmremTexture,float} from 'three/tsl';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {ao} from 'three/addons/tsl/display/GTAONode.js';
import {ssr} from 'three/addons/tsl/display/SSRNode.js';
import {boxBlur} from 'three/addons/tsl/display/boxBlur.js';
import {addContextFloors} from './floors.js';
import {applyTileGlaze} from './glaze.js';
import {applyBathroomSurfaces} from './surfaces.js';

// Owns an independent raster scene and its postprocessing. No material, light or
// environment is shared with the path tracer. Reflection capture precedes camera
// clipping so the opaque room remains visible to both shadows and reflections.
export async function createEnhancedPreview(renderer,camera,cutaway,base,source,metricModel,heightMaps){
 const settings=metricModel.rendering.bathroom_realtime_preview;
 const {scene:model}=await new GLTFLoader().loadAsync(base+source.model);
 const scene=new THREE.Scene();scene.add(model);addContextFloors(scene,metricModel);
 scene.background=new THREE.Color(.2016,.2268,.28);
 fillTileJoints(model,metricModel.wall_finishes);
 applyBathroomSurfaces(model,source.surface_preview);
 const materials=new Set();
 model.traverse(ob=>{
  if(!ob.isMesh)return;ob.castShadow=true;ob.receiveShadow=true;
  for(const mat of Array.isArray(ob.material)?ob.material:[ob.material]){
   materials.add(mat);
   applyTileGlaze(mat,metricModel.wall_finishes,heightMaps,source);
  }
 });
 // Sample the finite window emitter instead of casting one hard point shadow.
 // Shadow maps are captured once for the static room and reused while orbiting.
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFShadowMap;
 for(const s of source.lights){
  const daylight=s.name==='Daylight through N01';
  const count=daylight?settings.daylight_samples:1;
  const direction=new THREE.Vector3().fromArray(s.target).sub(new THREE.Vector3().fromArray(s.position)).normalize();
  const right=new THREE.Vector3().crossVectors(direction,new THREE.Vector3(0,1,0)).normalize();
  const up=new THREE.Vector3().crossVectors(right,direction).normalize();
  for(let i=0;i<count;i++){
   const light=new THREE.SpotLight(new THREE.Color(...s.color),1,12,Math.PI*.43,.85,2);
   light.power=s.power_w*settings.direct_power_scale*(daylight?settings.daylight_power_scale:1)/count;
   light.position.fromArray(s.position);
   if(daylight){
    // 2 x 2 cell centres span the original area, with no source outside it.
    light.position.addScaledVector(right,((i%2+.5)/2-.5)*s.width_m);
    light.position.addScaledVector(up,((Math.floor(i/2)+.5)/2-.5)*s.height_m);
   }
   light.target.position.fromArray(s.target);light.castShadow=true;
   light.shadow.mapSize.setScalar(daylight?settings.daylight_shadow_map_size:settings.shadow_map_size);
   light.shadow.radius=daylight?settings.daylight_shadow_radius:1;
   light.shadow.camera.near=.04;light.shadow.camera.far=12;
   light.shadow.bias=-.00015;light.shadow.normalBias=.006;
   light.shadow.autoUpdate=false;light.shadow.needsUpdate=true;
   scene.add(light,light.target);
  }
 }
 const fill=new THREE.HemisphereLight(0xe5efff,0xc8c1ad,settings.ambient_fill);scene.add(fill);
 // Runtime cube capture is six raster views, not a lightmap/UV bake. No saved
 // lighting asset is read. Luminous cards supply area-emitter shapes to reflections.
 const cards=[];
 for(const s of source.lights){
  const mat=new THREE.MeshBasicNodeMaterial();mat.colorNode=vec3(...s.color).mul(s.power_w/(Math.PI*s.width_m*s.height_m));
  const card=new THREE.Mesh(new THREE.PlaneGeometry(s.width_m,s.height_m),mat);
  card.position.fromArray(s.position);card.lookAt(new THREE.Vector3().fromArray(s.target));scene.add(card);cards.push(card);
 }
 const cube=new THREE.CubeRenderTarget(settings.probe_resolution,{type:THREE.HalfFloatType,generateMipmaps:true,minFilter:THREE.LinearMipmapLinearFilter});
 const probe=new THREE.CubeCamera(.025,30,cube);probe.position.set(.86,1.4,-.98);scene.add(probe);
 await renderer.compileAsync(scene,probe.children[0]);probe.update(renderer,scene);
 for(const card of cards){scene.remove(card);card.geometry.dispose();card.material.dispose();}
 const projected=Fn((_,builder)=>{
  const level=builder.context.getTextureLevel();
  if(level.isConstNode&&level.value===1)return vec3(0); // Probe supplies specular only; diffuse uses explicit fill.
  const direction=builder.context.getUV(),safe=direction.sign().mul(direction.abs().max(.00001));
  const a=vec3(0,0,-1.96).sub(positionWorld).div(safe),b=vec3(1.72,2.6,0).sub(positionWorld).div(safe);
  const exit=a.max(b),distance=exit.x.min(exit.y).min(exit.z).max(0);
  return pmremTexture(cube.texture,positionWorld.add(direction.mul(distance)).sub(vec3(.86,1.4,-.98)),builder.context.getTextureLevel());
 })();
 for(const mat of materials){
  mat.envMap=cube.texture;mat.envNode=projected;mat.envMapIntensity=settings.probe_intensity;
  mat.needsUpdate=true;
 }
 // Replace the now-complete model with a camera-only clipping group. Context
 // floors remain outside the group; their opacity and silhouette are preserved.
 scene.remove(model);scene.add(cutaway.wrap(model));
 const beauty=pass(scene,camera);
 beauty.setMRT(mrt({output,normal:normalView,roughness}));
 const color=beauty.getTextureNode('output'),depth=beauty.getTextureNode('depth');
 const normals=beauty.getTextureNode('normal'),surfaceRoughness=beauty.getTextureNode('roughness').r;
 const occlusion=ao(depth,normals,camera);occlusion.resolutionScale=.5;occlusion.radius.value=.16;occlusion.thickness.value=.04;occlusion.samples.value=8;
 const softenedAO=boxBlur(occlusion.getTextureNode(),{size:1}).r;
 const reflection=ssr(color,depth,normals,{camera,metalnessNode:float(0),roughnessNode:surfaceRoughness,reflectNonMetals:true});
 reflection.resolutionScale=.5;reflection.quality.value=.12;reflection.maxDistance.value=3;reflection.thickness.value=.035;
 reflection.intensity.value=settings.ssr_intensity;reflection.blurQuality=1;
 const pipeline=new THREE.RenderPipeline(renderer);
 pipeline.outputNode=vec4(color.rgb.mul(mix(1,softenedAO,settings.ao_strength)).add(reflection.rgb),color.a);
 let moving=false;
 return {scene,settings,
  render(isMoving){if(moving!==isMoving){moving=isMoving;beauty.setResolutionScale(moving?settings.moving_scale:1);}pipeline.render();},
  get renderScale(){return moving?settings.moving_scale:1;}
 };
}
