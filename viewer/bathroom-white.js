import * as THREE from 'three';
import {GLTFLoader} from './vendor/GLTFLoader.js';

// Reuse the current detail asset's requested props, not its walls or tile finish.
// Both frames use X/right, Y/up, Z/plan-Y. Only the plan origin differs.
export async function createBathroomWhite(data){
 const source='../output/v23-connected-partition/photoreal/';
 const config=window.WHITE_BATHROOM_CONFIG||await(await fetch(source+'preview-scene.json',{cache:'no-store'})).json();
 const asset=window.WHITE_BATHROOM_ASSET||source+config.model+'?asset='+config.asset_sha256;
 const {scene}=await new GLTFLoader().loadAsync(asset);
 const root=new THREE.Group();root.name='bathroom_added_white_models';
 root.position.set(-1.06,0,-1.225);
 const white=new THREE.MeshStandardMaterial({color:0xf7f7f5,roughness:.8,side:THREE.DoubleSide});
 const floor=white.clone();floor.polygonOffset=true;floor.polygonOffsetFactor=-1;floor.polygonOffsetUnits=-1;
 const ceiling=new THREE.Group();ceiling.name='bathroom_white_suspended_ceiling';root.add(ceiling);
 scene.updateMatrixWorld(true);
 const wanted=[];scene.traverse(ob=>{
  if(ob.isMesh&&/^(Shower_|Aluminium_ceiling|Limestone_floor)/.test(ob.name))wanted.push(ob);
 });
 for(const ob of wanted){
  const mesh=new THREE.Mesh(ob.geometry,/^Limestone_floor/.test(ob.name)?floor:white);mesh.name=ob.name;
  mesh.matrix.copy(ob.matrixWorld);
  if(/^Shower_curtain/.test(ob.name))mesh.matrix.elements[13]+=(data.rendering?.white_model_ceiling?.curtain_adjustment_mm||0)/1000;
  mesh.matrixAutoUpdate=false;
  mesh.castShadow=true;mesh.receiveShadow=true;
  (/^Aluminium_ceiling/.test(ob.name)?ceiling:root).add(mesh);
 }
 // Hide only the ceiling's camera surface; retain its shadow geometry.
 const ceilingMaterial=white.clone();ceilingMaterial.colorWrite=false;ceilingMaterial.depthWrite=false;
 ceiling.traverse(ob=>{if(ob.isMesh)ob.material=ceilingMaterial;});
 root.userData.assetSha256=config.asset_sha256;
 root.userData.showerPreview=config.shower_preview;root.userData.surfacePreview=config.surface_preview;
 root.userData.meshCount=wanted.length;
 return {root,ceiling,setCeilingVisible(value){ceilingMaterial.colorWrite=value;ceilingMaterial.depthWrite=value;}};
}
