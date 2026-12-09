import * as THREE from 'three';
import {OrbitControls} from './vendor/OrbitControls.js';
import {OBJExporter} from './vendor/OBJExporter.js';
import {createSuspendedCeilings} from './ceilings.js';
import {createFixtures} from './fixtures.js?v=kitchen-flush-wall-1';
import {createBathroomFinishes} from './finishes.js';
import {createBathroomWhite} from './bathroom-white.js?v=kitchen-ceiling-1';
import {createNavigation} from './bathroom/navigation.js';

const data=window.WHITE_MODEL,host=document.querySelector('#canvas');
if(window.WHITE_ASSETS){THREE.DefaultLoadingManager.setURLModifier(url=>window.WHITE_ASSETS[url]||url);document.querySelector('#modelDownload').href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));}
document.querySelector('.count').textContent=data.issues.length+' 项';
for(const w of data.openings.filter(o=>o.kind==='window')){const name=document.createElement('dt'),value=document.createElement('dd');name.textContent=w.region_name+' '+w.id;value.textContent=w.height_mm+' mm';document.querySelector('#windowHeights').append(name,value);}
async function archive(name,body){if(window.WHITE_ASSETS||!['127.0.0.1','localhost'].includes(location.hostname)||location.protocol==='file:')return;const response=await fetch(`/__archive/v${data.version}/${name}`,{method:'POST',headers:{'X-White-Model-Archive':'local-viewer'},body});if(!response.ok)throw Error('本地归档失败，请重启查看器服务');}
async function main(){
try {
 const renderer=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});
 renderer.setPixelRatio(Math.min(devicePixelRatio,2));renderer.setClearColor(0xe9eff3);
 renderer.localClippingEnabled=true;renderer.shadowMap.enabled=true;renderer.shadowMap.type=THREE.PCFSoftShadowMap;
 renderer.toneMapping=THREE.ACESFilmicToneMapping;renderer.toneMappingExposure=1;
 host.append(renderer.domElement);renderer.domElement.setAttribute('aria-label','户型三维白模，拖动可旋转');
 const scene=new THREE.Scene(),camera=new THREE.PerspectiveCamera(38,1,.01,100);
 const controls=new OrbitControls(camera,renderer.domElement);controls.enableDamping=false;controls.maxPolarAngle=Math.PI*.94;controls.minDistance=.12;controls.maxDistance=36;
 controls.target.set(0,.45,0);renderer.domElement.tabIndex=0;
 const clip=new THREE.Plane(new THREE.Vector3(0,-1,0),2.601);
 const wallMaterial=new THREE.MeshStandardMaterial({color:0xffffff,roughness:.95,clippingPlanes:[clip],side:THREE.DoubleSide});
 const floorMaterial=new THREE.MeshStandardMaterial({color:0xf8fafb,roughness:1,side:THREE.DoubleSide});
 const model=new THREE.Group();model.name=`V${data.version}_mm_model_in_metres`;scene.add(model);
 const position=(p,height)=>new THREE.Vector3(p[0]/1000-6.4,height,p[1]/1000-3.465);
 function shapes(rings){
  const ex=rings.filter(r=>r.role==='exterior').map(r=>({ring:r,shape:new THREE.Shape(r.points_mm.slice(0,-1).map(([x,y])=>new THREE.Vector2(x/1000,-y/1000)))}));
  for(const h of rings.filter(r=>r.role==='hole')){
   const point=new THREE.Vector2(h.points_mm[0][0]/1000,-h.points_mm[0][1]/1000);
   const parent=ex.find(e=>contains(e.shape.getPoints(),point));
   if(!parent)throw Error('模型孔洞未找到外轮廓');
   parent.shape.holes.push(new THREE.Path(h.points_mm.slice(0,-1).map(([x,y])=>new THREE.Vector2(x/1000,-y/1000))));
  }
  return ex.map(e=>e.shape);
 }
 function contains(poly,p){let inside=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const a=poly[i],b=poly[j];if((a.y>p.y)!=(b.y>p.y)&&p.x<(b.x-a.x)*(p.y-a.y)/(b.y-a.y)+a.x)inside=!inside;}return inside;}
 function mesh(rings,bottom,height,material,name){
  const geometry=new THREE.ExtrudeGeometry(shapes(rings),{depth:height,bevelEnabled:false,steps:1});
  geometry.rotateX(-Math.PI/2);geometry.translate(-6.4,bottom,-3.465);
  const m=new THREE.Mesh(geometry,material);m.name=name;m.castShadow=true;m.receiveShadow=material!==wallMaterial;model.add(m);return m;
 }
 for(const band of data.solids)mesh(band.rings,band.bottom_mm/1000,(band.top_mm-band.bottom_mm)/1000,wallMaterial,`walls_${band.bottom_mm}_${band.top_mm}`);
 for(const room of data.rooms)mesh(room.rings,-.09,.09,floorMaterial,room.id+'_'+room.name);
 const fixtures=createFixtures(data.fixture_layout);scene.add(fixtures);
 const bathroomWhite=await createBathroomWhite(data);fixtures.add(bathroomWhite.root);
 renderer.domElement.dataset.bathroomProps=String(bathroomWhite.root.userData.meshCount);
 renderer.domElement.dataset.bathroomAsset=bathroomWhite.root.userData.assetSha256;
 const finishes=await createBathroomFinishes(data,clip);scene.add(finishes);finishes.visible=false;
 document.querySelector('#showFinishes').onchange=e=>finishes.visible=e.target.checked;
 document.querySelector('#showFixtures').onchange=e=>{fixtures.visible=e.target.checked;renderer.shadowMap.needsUpdate=true;};
 // Ceiling stays in shadow rendering even when its display surface is hidden.
 // It is a zero-thickness lighting boundary, separate from surveyed geometry/OBJ.
 const navigation=createNavigation(camera,controls,renderer.domElement,{button:document.querySelector('#walk'),hint:document.querySelector('#navigationHint'),onEnter:()=>{
  controls.autoRotate=false;document.querySelector('#rotate').setAttribute('aria-pressed','false');
  controls.target.copy(position([7020,1120],1.36));camera.position.copy(position([5500,2110],1.55));controls.update();
  document.querySelector('#cut').value='2600';clip.constant=2.601;document.querySelector('#cutValue').textContent='2600 mm · 完整';
  overlay.hidden=true;document.querySelector('#showLabels').checked=false;
 },onInteract:()=>{controls.autoRotate=false;document.querySelector('#rotate').setAttribute('aria-pressed','false');}});
 const lighting=data.rendering;
 const suspended=createSuspendedCeilings(data);scene.add(suspended.root);
 renderer.domElement.dataset.ceilingHeights=JSON.stringify(lighting.white_model_ceiling.rooms);
 const setCeilingVisible=value=>{ceilingMaterial.colorWrite=value;ceilingMaterial.depthWrite=value;suspended.setVisible(value);};
 renderer.toneMappingExposure=lighting.exposure;
 const ceilingRing={role:'exterior',points_mm:lighting.ceiling.polygon_mm};
 const ceilingGeometry=new THREE.ShapeGeometry(shapes([ceilingRing]));
 ceilingGeometry.rotateX(-Math.PI/2);ceilingGeometry.translate(-6.4,lighting.ceiling.elevation_mm/1000,-3.465);
 const ceilingMaterial=new THREE.MeshStandardMaterial({color:0xf3f5f6,roughness:1,side:THREE.DoubleSide,colorWrite:false,depthWrite:false});
 const ceiling=new THREE.Mesh(ceilingGeometry,ceilingMaterial);ceiling.name='opaque_ceiling_lighting_boundary';ceiling.castShadow=true;
 ceiling.customDepthMaterial=new THREE.MeshDepthMaterial({side:THREE.DoubleSide,depthPacking:THREE.RGBADepthPacking});scene.add(ceiling);
 const ambient=new THREE.HemisphereLight(0xffffff,0xb0bfca,lighting.hemisphere_intensity);scene.add(ambient);
 const bounceFill=new THREE.AmbientLight(0xfff8f0,lighting.bounce_fill_intensity);scene.add(bounceFill);
 document.querySelector('#softFill').oninput=e=>{bounceFill.intensity=Number(e.target.value)/100;document.querySelector('#softFillValue').textContent=e.target.value+'%';};
 const light=new THREE.DirectionalLight(0xfff8ee,lighting.directional_intensity);light.position.set(-4,12,8);light.castShadow=true;light.shadow.mapSize.set(4096,4096);Object.assign(light.shadow.camera,{left:-10,right:10,top:9,bottom:-9,near:1,far:30});scene.add(light);
 light.shadow.normalBias=.015;light.shadow.bias=-.0003;
 model.traverse(q=>{if(q.isMesh)q.receiveShadow=true;});
 const indoorLights=[],lampMarkers=new THREE.Group();scene.add(lampMarkers);
 for(const spec of lighting.indoor_lighting.lights){
  const directIntensity=spec.intensity_candidate*lighting.indoor_direct_scale;
  const source=new THREE.SpotLight(spec.color,directIntensity,12,THREE.MathUtils.degToRad(lighting.indoor_beam_angle_deg/2),lighting.indoor_penumbra,2);
  source.name=spec.id;source.position.copy(position(spec.position_mm,suspended.lightHeight(spec.room_id)));
  source.target.position.copy(position(spec.position_mm,0));source.castShadow=spec.cast_shadow!==false;
  source.shadow.mapSize.set(1024,1024);source.shadow.camera.near=.05;source.shadow.camera.far=12;
  source.shadow.bias=-.0005;source.shadow.normalBias=.015;
  scene.add(source,source.target);indoorLights.push({light:source,baseIntensity:directIntensity});
  const geometry=spec.mark_shape==='rectangle'?new THREE.BoxGeometry(.45,.012,.24):new THREE.CylinderGeometry(.07,.07,.012,24);
  const marker=new THREE.Mesh(geometry,new THREE.MeshBasicMaterial({color:new THREE.Color(spec.color).multiplyScalar(4),toneMapped:false}));
  marker.name=spec.id+'_position_marker';marker.position.copy(source.position).add(new THREE.Vector3(0,.025,0));lampMarkers.add(marker);
 }
 // Lights and structure are static; orbiting the camera does not require 13 shadow passes per frame.
 renderer.shadowMap.autoUpdate=false;renderer.shadowMap.needsUpdate=true;
 function updateIndoor(){const on=document.querySelector('#indoorOn').checked;const scale=Number(document.querySelector('#brightness').value)/100;for(const q of indoorLights)q.light.intensity=on?q.baseIntensity*scale:0;document.querySelector('#brightnessValue').textContent=Math.round(scale*100)+'%';}
 document.querySelector('#indoorOn').onchange=updateIndoor;
 document.querySelector('#brightness').oninput=updateIndoor;
 document.querySelector('#showLights').onchange=e=>lampMarkers.visible=e.target.checked;
 const ground=new THREE.Mesh(new THREE.PlaneGeometry(200,200),new THREE.ShadowMaterial({opacity:.12}));ground.rotation.x=-Math.PI/2;ground.position.y=-.105;ground.receiveShadow=true;scene.add(ground);
 const grid=new THREE.GridHelper(20,20,0xcbd7df,0xdbe3e9);grid.position.y=-.11;scene.add(grid);
 const labels=[];const overlay=document.querySelector('#labels');
 function label(text,p,h,cls,issue){const el=document.createElement(issue?'button':'div');el.textContent=text;el.className='label '+cls;overlay.append(el);labels.push({el,point:position(p,h)});if(issue)el.onclick=()=>select(issue);return el;}
 data.rooms.forEach(r=>label(r.name,r.label_mm,.15,'room'));
 data.issues.forEach(q=>{q.el=label(q.id,q.position_mm,2.75,'issue',q);const b=document.createElement('button');b.innerHTML=`<b>${q.id}</b><span>${q.title}</span>`;b.onclick=()=>select(q);q.button=b;document.querySelector('#issues').append(b);});
 function select(q){data.issues.forEach(i=>{i.button.classList.toggle('active',i===q);i.el.classList.toggle('active',i===q);});document.querySelector('#detail').textContent=q.detail;const offset=camera.position.clone().sub(controls.target);controls.target.copy(position(q.position_mm,.6));camera.position.copy(controls.target).add(offset);controls.update();}
 data.rooms.forEach(r=>{const div=document.createElement('div');div.innerHTML=`<span>${r.name}</span><span>≈ ${r.area_m2.toFixed(3)} m²</span>`;document.querySelector('#rooms').append(div);});
 function reset(){camera.fov=38;navigation.setWalk(false);const rect=host.getBoundingClientRect();camera.aspect=rect.width/rect.height;camera.updateProjectionMatrix();controls.target.set(0,.4,0);camera.position.copy(new THREE.Vector3(11,15,17).normalize().multiplyScalar(28*Math.max(1,1/camera.aspect)));controls.update();}
 document.querySelector('#bathroom').onclick=()=>{
  navigation.setWalk(false);
  controls.minDistance=1.5;controls.target.copy(position([6200,1260],.85));
  camera.position.copy(controls.target).add(new THREE.Vector3(-2.8,2.5,3.4));
  const cut=document.querySelector('#cut');cut.value='1600';cut.dispatchEvent(new Event('input'));
  document.querySelector('#showLabels').checked=false;overlay.hidden=true;
  document.querySelector('#showLights').checked=false;lampMarkers.visible=false;controls.update();
 };
 document.querySelector('#kitchen').onclick=()=>{
  navigation.setWalk(false);controls.minDistance=.12;camera.fov=60;camera.updateProjectionMatrix();camera.position.copy(position([10630,4870],1.55));controls.target.copy(position([12500,4870],1.55));
  document.querySelector('#cut').value='2600';clip.constant=2.601;document.querySelector('#cutValue').textContent='2600 mm · 完整';
  document.querySelector('#showLabels').checked=false;overlay.hidden=true;controls.update();
 };
 document.querySelector('#reset').onclick=reset;
 document.querySelector('#top').onclick=()=>{navigation.setWalk(false);controls.target.set(0,0,0);camera.position.set(0,28*Math.max(1,1/camera.aspect),.001);controls.update();};
 document.querySelector('#rotate').onclick=e=>{controls.autoRotate=!controls.autoRotate;e.currentTarget.setAttribute('aria-pressed',String(controls.autoRotate));};
 document.querySelector('#cut').oninput=e=>{clip.constant=Number(e.target.value)/1000+(e.target.value==='2600'?.001:0);renderer.shadowMap.needsUpdate=true;document.querySelector('#cutValue').textContent=e.target.value+' mm'+(e.target.value==='2600'?' · 完整':' · 剖切');};
 document.querySelector('#showLabels').onchange=e=>overlay.hidden=!e.target.checked;
 document.querySelector('#showCeiling').onchange=e=>{setCeilingVisible(e.target.checked);};
 document.querySelector('#export').onclick=async()=>{model.updateMatrixWorld(true);const text=`# V${data.version} provisional white model; OBJ units: metres; up: Y\n`+new OBJExporter().parse(model);await archive('white-model-metres.obj',text);const url=URL.createObjectURL(new Blob([text],{type:'text/plain'}));const a=document.createElement('a');a.href=url;a.download=`v${data.version}-white-model-metres.obj`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 document.querySelector('#exportFurnished').onclick=async()=>{const complete=new THREE.Group();complete.add(model.clone(),fixtures.clone(),suspended.root.clone());const oldPanels=complete.getObjectByName('bathroom_white_suspended_ceiling');if(oldPanels)oldPanels.removeFromParent();complete.children.forEach(q=>q.visible=true);complete.updateMatrixWorld(true);const text='# Provisional complete white model, fixtures included; units metres; Y up\n'+new OBJExporter().parse(complete);await archive('white-model-furnished-metres.obj',text);const url=URL.createObjectURL(new Blob([text],{type:'text/plain'}));const a=document.createElement('a');a.href=url;a.download=`v${data.version}-white-model-furnished-metres.obj`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 document.querySelector('#snapshot').onclick=async()=>{renderer.render(scene,camera);const blob=await new Promise(resolve=>renderer.domElement.toBlob(resolve,'image/png'));await archive('white-model.png',blob);const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=`v${data.version}-white-model.png`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 new ResizeObserver(()=>{const {width,height}=host.getBoundingClientRect();renderer.setSize(width,height);camera.aspect=width/height;camera.updateProjectionMatrix();}).observe(host);
 // Capture this room's actual surroundings once at full wall height for glaze reflections.
 // Only finish materials use the reflection probe; it does not add global ambient light.
 const reflectionTarget=new THREE.WebGLCubeRenderTarget(256,{type:THREE.HalfFloatType});
 const probe=new THREE.CubeCamera(.05,30,reflectionTarget);probe.position.copy(position([6200,1260],1.4));
 const oldClip=clip.constant;clip.constant=2.601;setCeilingVisible(true);
 // Match a bright daylight aperture to N01 for the reflection probe only.
 const windowSpec=data.openings.find(q=>q.id==='N01');
 const aperture=new THREE.Mesh(new THREE.PlaneGeometry(windowSpec.width_mm/1000,windowSpec.height_mm/1000),new THREE.MeshBasicMaterial({color:new THREE.Color(4,4,4),side:THREE.DoubleSide,toneMapped:false}));
 aperture.position.copy(position([(windowSpec.box_mm[0]+windowSpec.box_mm[2])/2,-5],(windowSpec.sill_mm+windowSpec.head_mm)/2000));scene.add(aperture);
 probe.update(renderer,scene);scene.remove(aperture);aperture.geometry.dispose();aperture.material.dispose();
 const pmrem=new THREE.PMREMGenerator(renderer),reflection=pmrem.fromCubemap(reflectionTarget.texture);
 const finishMaterials=new Set();finishes.traverse(q=>{if(q.isMesh)finishMaterials.add(q.material);});
 for(const material of finishMaterials){material.envMap=reflection.texture;material.needsUpdate=true;}
 clip.constant=oldClip;setCeilingVisible(false);
 reflectionTarget.dispose();pmrem.dispose();renderer.shadowMap.needsUpdate=true;
 reset();
 function animate(){requestAnimationFrame(animate);navigation.update(performance.now());controls.update();renderer.domElement.dataset.camera=JSON.stringify({position:camera.position.toArray(),target:controls.target.toArray()});for(const l of labels){const p=l.point.clone().project(camera);l.el.style.left=(p.x*.5+.5)*host.clientWidth+'px';l.el.style.top=(-p.y*.5+.5)*host.clientHeight+'px';l.el.style.display=p.z>1||p.z< -1?'none':'';}renderer.render(scene,camera);}animate();
 window.whiteModelDebug={scene,camera,controls,model,fixtures,renderer,data,clip,ceiling,indoorLights,lampMarkers,ready:true};
} catch(e){const box=document.querySelector('#error');box.hidden=false;box.textContent='模型未能载入：'+e.message+'。请用本地服务打开，确认浏览器支持WebGL。';console.error(e);}

}
main();
