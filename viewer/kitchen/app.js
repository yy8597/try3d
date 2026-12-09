import * as THREE from 'three/webgpu';
import {pass,mrt,output,normalView,roughness,vec4,mix,float} from 'three/tsl';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {ao} from 'three/addons/tsl/display/GTAONode.js';
import {ssr} from 'three/addons/tsl/display/SSRNode.js';
import {boxBlur} from 'three/addons/tsl/display/boxBlur.js';
import {createNavigation} from '../bathroom/navigation.js';
import {createKitchenScene} from './scene.js';
import {RectAreaLightTexturesLib} from 'three/addons/lights/RectAreaLightTexturesLib.js';
import {captureRoomReflection} from './reflection.js';
const $=s=>document.querySelector(s);
async function main(){
 const model=window.KITCHEN_MODEL||await(await fetch('../../output/v23-connected-partition/model.json',{cache:'no-store'})).json();
 const canvas=$('#render'),renderer=new THREE.WebGPURenderer({canvas,antialias:true});await renderer.init();renderer.setPixelRatio(1);renderer.toneMapping=THREE.AgXToneMapping;renderer.toneMappingExposure=1.25;
 $('#backend').textContent=renderer.backend.isWebGPUBackend?'WebGPU':'WebGL兼容';
 const woodMap=await new THREE.TextureLoader().loadAsync(window.KITCHEN_WOOD_TEXTURE||'../../'+model.rendering.kitchen_preview.floor.albedo);
 woodMap.colorSpace=THREE.SRGBColorSpace;
 const {root,materials,size,setFixtureFinish,window:win}=createKitchenScene(model,{woodMap}),{width:W,depth:D,height:H}=size;
 const scene=new THREE.Scene();scene.background=new THREE.Color(0xbfc9c9);scene.add(root);
 const camera=new THREE.PerspectiveCamera(65,1,.015,30),controls=new OrbitControls(camera,canvas);controls.enableDamping=false;controls.minDistance=.08;controls.maxDistance=8;canvas.tabIndex=0;
 renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFShadowMap;
 const lights=[],lighting=model.rendering.kitchen_preview.rendering;
 function spot(position,target,power,angle=Math.PI*.4,shadowSize=1024){const light=new THREE.SpotLight(0xfff7e8,power,8,angle,.95,2);light.position.fromArray(position);light.target.position.fromArray(target);light.castShadow=true;light.shadow.mapSize.set(shadowSize,shadowSize);light.shadow.bias=-.0001;light.shadow.normalBias=.003;light.shadow.camera.near=.03;light.shadow.autoUpdate=false;light.shadow.needsUpdate=true;scene.add(light,light.target);lights.push(light);}
 // Stratified aperture samples approximate a broad diffuse sky instead of
 // four concentrated sources. Place them inside the opening to avoid the
 // frame turning each point sample into a magnified hard stripe.
 const daylight=lighting.window_light,[nx,ny]=daylight.samples;
 for(let ix=0;ix<nx;ix++)for(let iy=0;iy<ny;iy++){
  const dx=((ix+.5)/nx-.5)*win.width*daylight.aperture_fraction[0],dy=((iy+.5)/ny-.5)*win.height*daylight.aperture_fraction[1];
  spot([win.x+dx,win.y+dy,.035],[W*.7,.7,D*.65],daylight.total_power/(nx*ny),Math.PI*.4,daylight.shadow_map_size);
 }
 const area=lighting.area_lights;
 THREE.RectAreaLightNode.setLTC(RectAreaLightTexturesLib.init());
 function panelLight(position,target,width,height,intensity){const light=new THREE.RectAreaLight(0xfff7e8,intensity,width,height);light.position.fromArray(position);light.lookAt(...target);scene.add(light);}
 panelLight([win.x,win.y,.035],[win.x,win.y,D],win.width*area.window_size_fraction[0],win.height*area.window_size_fraction[1],area.window_intensity);
 panelLight([W*.5,H-.045,D*.52],[W*.5,0,D*.52],area.ceiling_size_mm[0]/1000,area.ceiling_size_mm[1]/1000,area.ceiling_intensity);
 for(const dx of [-.3,.3])spot([W*.5+dx,H-.045,D*.52],[W*.55,.4,D*.5],area.ceiling_shadow_sample_total/2);
 scene.add(new THREE.HemisphereLight(0xebf2ff,0xb4a18a,lighting.hemisphere_intensity));
 const lampMat=new THREE.MeshBasicMaterial({color:new THREE.Color(...area.ceiling_emitter_rgb),toneMapped:false});
 const lamp=new THREE.Mesh(new THREE.BoxGeometry(area.ceiling_size_mm[0]/1000,.012,area.ceiling_size_mm[1]/1000),lampMat);lamp.position.set(W*.5,H-.025,D*.52);scene.add(lamp);
 // Capture the full envelope before camera clipping. This runtime probe is not a bake.
 const card=new THREE.Mesh(new THREE.PlaneGeometry(win.width,win.height),new THREE.MeshBasicMaterial({color:new THREE.Color(...area.reflection_card_rgb),side:THREE.DoubleSide,toneMapped:false}));card.position.set(win.x,win.y,-.08);scene.add(card);
 const target=new THREE.CubeRenderTarget(256,{type:THREE.HalfFloatType,generateMipmaps:true,minFilter:THREE.LinearMipmapLinearFilter});
 const probe=new THREE.CubeCamera(.025,15,target);probe.position.set(W*.5,1.35,D*.5);await renderer.compileAsync(scene,probe.children[0]);card.visible=false;
 captureRoomReflection({probe,renderer,scene,materials,card});
 for(const material of materials){material.envMap=target.texture;material.envMapIntensity=material.userData.environmentIntensity??.65;material.needsUpdate=true;}
 // Complete walls stay opaque to light; clipping applies only to the main view.
 scene.remove(root);scene.remove(lamp);root.add(lamp);const clipGroup=new THREE.ClippingGroup();clipGroup.clipShadows=false;clipGroup.add(root);scene.add(clipGroup);
 function clip(){const planes=[];if($('#cutaway').checked){for(const [axis,min,max] of [['x',0,W],['y',0,H],['z',0,D]]){
  const sign=camera.position[axis]<min?1:camera.position[axis]>max?-1:0;if(!sign)continue;const n=new THREE.Vector3();n[axis]=sign;const edge=sign>0?min+.012:max-.012;planes.push(new THREE.Plane(n,-sign*edge));
 }}clipGroup.clippingPlanes=planes;$('#status').dataset.cutawayPlanes=String(planes.length);}
 const beauty=pass(scene,camera);beauty.setMRT(mrt({output,normal:normalView,roughness}));
 const color=beauty.getTextureNode('output'),depth=beauty.getTextureNode('depth'),normals=beauty.getTextureNode('normal');
 const occlusion=ao(depth,normals,camera);occlusion.resolutionScale=.5;occlusion.radius.value=.12;occlusion.thickness.value=.025;occlusion.samples.value=8;
 const softened=boxBlur(occlusion.getTextureNode(),{size:1}).r;
 const reflection=ssr(color,depth,normals,{camera,metalnessNode:float(0),roughnessNode:beauty.getTextureNode('roughness').r,reflectNonMetals:true});reflection.resolutionScale=.5;reflection.quality.value=.12;reflection.maxDistance.value=3;reflection.thickness.value=.025;reflection.intensity.value=lighting.ssr_intensity;reflection.blurQuality=1;
 const pipeline=new THREE.RenderPipeline(renderer);pipeline.outputNode=vec4(color.rgb.mul(mix(1,softened,.5)).add(reflection.rgb),color.a);
 const movingScale=model.rendering.kitchen_preview.rendering.moving_scale;
 let refreshReflection=false;
 for(const [selector,id] of [['#hoodFinish','F06'],['#heaterFinish','F09'],['#hobFinish','F08']]){
  $(selector).value=model.rendering.kitchen_preview.fixture_finishes.defaults[id];
  $(selector).onchange=e=>{setFixtureFinish(id,e.target.value);refreshReflection=true;};
 }
 let mode='enhanced',changed=performance.now(),dragging=false,moving=false,save=false,last=performance.now(),times=[];
 const presets={floor:{p:[.65,1.4,D-.15],t:[.7,0,D*.56],fov:58},interior:{p:[.18,1.65,D-.2],t:[W*.7,1.05,.45],fov:72},front:{p:[.17,1.38,D*.55],t:[W,1.38,D*.55],fov:72},window:{p:[W*.42,1.55,D-.16],t:[W*.4,1.2,0],fov:72},outside:{p:[-2,3.7,D+2],t:[W*.5,.9,D*.5],fov:58}};
 function view(key){const v=presets[key];camera.position.fromArray(v.p);controls.target.fromArray(v.t);camera.fov=v.fov;camera.updateProjectionMatrix();controls.update();for(const name of Object.keys(presets))$('#'+name).setAttribute('aria-pressed',String(key===name));changed=performance.now();clip();}
 const navigation=createNavigation(camera,controls,canvas,{button:$('#walk'),hint:$('#navigationHint'),onEnter:()=>view('interior'),onInteract:()=>changed=performance.now()});
 for(const key of Object.keys(presets))$('#'+key).onclick=()=>{navigation.setWalk(false);view(key);};
 controls.addEventListener('change',()=>{changed=performance.now();clip();});controls.addEventListener('start',()=>dragging=true);controls.addEventListener('end',()=>{dragging=false;changed=performance.now();});
 for(const key of ['enhanced','quick'])$('#'+key).onclick=()=>{mode=key;for(const n of ['enhanced','quick'])$('#'+n).setAttribute('aria-pressed',String(n===key));};
 $('#cutaway').onchange=clip;
 // Exposure adjusts the display consistently without invalidating captured room lighting.
 $('#brightness').oninput=e=>renderer.toneMappingExposure=1.25*Number(e.target.value)/100;
 $('#dimensions').textContent=`分界标高约 ${Math.round(size.split*1000)}mm；锅架 ${size.hobTop} → 烟机 ${size.hoodBottom}mm，净距 ${size.hoodBottom-size.hobTop}mm。吊顶 ${Math.round(H*1000)}mm。`;
 function resize(){const stage=$('#stage'),w=Math.max(1,stage.clientWidth),h=Math.max(1,stage.clientHeight);$('#frame').style.width=w+'px';$('#frame').style.height=h+'px';renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix();}
 new ResizeObserver(resize).observe($('#stage'));resize();view('interior');
 $('#save').onclick=()=>save=true;
 $('#status').dataset.geometry=JSON.stringify(root.userData);$('#status').dataset.backend=renderer.backend.isWebGPUBackend?'webgpu':'webgl';
 renderer.setAnimationLoop(()=>{if(document.hidden)return;const now=performance.now();navigation.update(now);controls.update();
  if(refreshReflection){
   captureRoomReflection({probe,renderer,scene,materials,card,clipGroup});
   refreshReflection=false;
  }
  clip();const next=dragging||now-changed<180;if(next!==moving){moving=next;beauty.setResolutionScale(moving?movingScale:1);}if(mode==='enhanced')pipeline.render();else renderer.render(scene,camera);
  times.push(now-last);last=now;if(times.length>90)times.shift();$('#status').dataset.frameMs=(times.reduce((a,b)=>a+b,0)/times.length).toFixed(1);$('#status').dataset.renderScale=String(moving?movingScale:1);$('#status').dataset.mode=mode;$('#status').dataset.camera=JSON.stringify({p:camera.position.toArray(),t:controls.target.toArray()});$('#status').dataset.state='ready';$('#status').textContent=mode==='enhanced'?'实时增强 · '+(moving?'流畅观察':'材质已就绪'):'基础预览';$('#notice').textContent=$('#status').textContent;
  if(save){save=false;canvas.toBlob(blob=>{if(!blob)return;const a=document.createElement('a'),url=URL.createObjectURL(blob);a.href=url;a.download='kitchen-detail.png';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);$('#saved').textContent='已下载当前厨房效果。';},'image/png');}
 });
}
main().catch(error=>{console.error(error);$('#error').hidden=false;$('#error').textContent=error.message;$('#status').textContent='预览未能加载';$('#status').dataset.state='error';});
