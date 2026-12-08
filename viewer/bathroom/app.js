import {createNavigation} from './navigation.js';
import {fillTileJoints} from './joints.js';
import * as THREE from 'three/webgpu';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {RectAreaLightTexturesLib} from 'three/addons/lights/RectAreaLightTexturesLib.js';
import {initUNetFromURL} from 'oidn-webgpu';
import {WebGPUPathTracer,OIDNDenoiser} from 'three-gpu-pathtracer/webgpu';
import {loadBakedScene} from './baked.js';
import {createCutaway} from './cutaway.js';
import {addContextFloors} from './floors.js';
import {createEnhancedPreview} from './enhanced.js';
import {applyTileGlaze} from './glaze.js';
import {applyBathroomSurfaces} from './surfaces.js';

const $=s=>document.querySelector(s),base='../../output/v23-connected-partition/photoreal/';
const status=$('#status'),notice=$('#notice'),canvas=$('#render'),frame=$('#frame'),stage=$('#stage');
function state(name,text){status.dataset.state=name;status.textContent=text;notice.textContent=text;}
function fail(error){console.error(error);state('error','未能完成渲染');$('#error').hidden=false;$('#error').textContent=error.message;}
async function main(){
 if(!navigator.gpu)throw Error('当前浏览器没有提供WebGPU，请使用支持WebGPU和硬件加速的浏览器。');
 const renderer=new THREE.WebGPURenderer({canvas,antialias:true,trackTimestamp:true});
 renderer.setPixelRatio(1);await renderer.init();
 if(!renderer.backend.isWebGPUBackend)throw Error('本预览需要WebGPU，当前仅启动了兼容后端。');
 renderer.toneMapping=THREE.AgXToneMapping;
 const camera=new THREE.PerspectiveCamera(60,1,.025,50);
 const config=await(await fetch(base+'preview-scene.json',{cache:'no-store'})).json();
 config.model+='?geometry='+(config.asset_sha256||config.geometry_signature_sha256);
 const metricModel=await(await fetch(base+'../model.json',{cache:'no-store'})).json();
 config.cameras.front={position:[.08,1.3,-.98],target:[1.711,1.3,-.98],vertical_fov_deg:82,reference_aspect:.85};
 config.cameras.outside={position:[-1.2,3.3,1],target:[.86,1.3,-.98],vertical_fov_deg:60,reference_aspect:1.1764705882352942};
 const cutaway=createCutaway(camera);
 renderer.toneMappingExposure=2**config.exposure_ev;
 state('loading','正在加载精细砖片与材质…');
 const textures=await Promise.all(['green','white'].map(kind=>new THREE.TextureLoader().loadAsync(base+config.height_maps[kind].file)));
 let enhanced=null,enhancedPromise=null,baked=null,bakedPromise=null,progressiveReady=false,rasterReady=false,rasterPromise=null,samplingRequested=false;
 async function prepareBaked(){
  if(!bakedPromise)bakedPromise=loadBakedScene(renderer,base,textures,config).then(result=>{baked=result;const objects=[...baked.scene.children];const group=new THREE.Group();for(const object of objects)group.add(object);baked.scene.add(cutaway.wrap(group));addContextFloors(baked.scene,metricModel);return result;}).catch(error=>{bakedPromise=null;throw error;});
  return bakedPromise;
 }
 const controls=new OrbitControls(camera,canvas);controls.enableDamping=false;controls.minDistance=.12;controls.maxDistance=6;controls.maxPolarAngle=Math.PI*.94;
 canvas.tabIndex=0;

 let preset='interior',mode='enhanced',dragging=false,lastChange=0,tracer=null,progressiveScene=null,denoiser=null,preparing=null,resets=0,lastRead=0,reading=false,completeSince=null;
 let compareJob=null,benchmark=null,lastFrame=performance.now(),recent=[];
 const navigation=createNavigation(camera,controls,canvas,{button:$('#walk'),hint:$('#navigationHint'),onEnter:()=>view('interior'),onInteract:()=>{cancelCompare();resetSamples();}});
 function resize(){const ratio=config.cameras[preset].reference_aspect,w=Math.max(1,Math.min(stage.clientWidth-24,(stage.clientHeight-40)*ratio)),h=w/ratio;frame.style.width=w+'px';frame.style.height=h+'px';renderer.setSize(Math.floor(w),Math.floor(h),false);camera.aspect=ratio;camera.updateProjectionMatrix();resetSamples();}
 function resetSamples(){cutaway.update();samplingRequested=false;lastChange=performance.now();completeSince=null;delete status.dataset.convergenceMs;if(tracer&&progressiveReady){tracer.updateCamera();resets++;status.dataset.resets=String(resets);}status.dataset.samples='0';$('#progress').value=0;$('#samples').textContent=`0 / ${$('#quality').value} 采样 · 待手动开始`;}
 function view(key){preset=key;const p=config.cameras[key];camera.fov=p.vertical_fov_deg;camera.position.fromArray(p.position);controls.target.fromArray(p.target);controls.update();resize();$('#interior').setAttribute('aria-pressed',String(key==='interior'));$('#closeup').setAttribute('aria-pressed',String(key==='closeup'));$('#outside').setAttribute('aria-pressed',String(key==='outside'));$('#front').setAttribute('aria-pressed',String(key==='front'));}
 function choose(value){
  if(mode!==value)samplingRequested=false;mode=value;status.dataset.mode=mode;
  for(const key of ['enhanced','baked','progressive'])$('#'+key).setAttribute('aria-pressed',String(mode===key));
  $('#qualitySection').hidden=mode!=='progressive';
  if(mode==='enhanced')prepareEnhanced().catch(fail);
  else if(mode==='progressive')prepareRasterScene().catch(fail);
  else prepareBaked().catch(fail);
 }
 async function prepareEnhanced(){
  if(!enhancedPromise)enhancedPromise=createEnhancedPreview(renderer,camera,cutaway,base,config,metricModel,textures).then(result=>enhanced=result);
  return enhancedPromise;
 }
 async function prepareRasterScene(){
  if(rasterPromise)return rasterPromise;
  rasterPromise=(async()=>{
   const {scene:model}=await new GLTFLoader().loadAsync(base+config.model),scene=new THREE.Scene();scene.add(cutaway.wrap(model));addContextFloors(scene,metricModel);
   fillTileJoints(model,metricModel.wall_finishes);
   applyBathroomSurfaces(model,config.surface_preview);
   model.traverse(ob=>{if(!ob.isMesh)return;for(const mat of Array.isArray(ob.material)?ob.material:[ob.material])applyTileGlaze(mat,metricModel.wall_finishes,textures,config);});
   const values=new Float32Array([...config.environment.linear_color,1,...config.environment.linear_color,1]);
   const env=new THREE.DataTexture(values,2,1,THREE.RGBAFormat,THREE.FloatType);env.mapping=THREE.EquirectangularReflectionMapping;env.needsUpdate=true;
   scene.environment=env;scene.background=env;scene.environmentIntensity=config.environment.intensity;scene.backgroundIntensity=config.environment.intensity;
   RectAreaLightTexturesLib.init();THREE.RectAreaLightNode.setLTC(RectAreaLightTexturesLib);
   for(const s of config.lights){const light=new THREE.RectAreaLight(new THREE.Color(...s.color),1,s.width_m,s.height_m);light.power=s.power_w;light.position.fromArray(s.position);light.lookAt(new THREE.Vector3().fromArray(s.target));scene.add(light);}
   progressiveScene=scene;await renderer.compileAsync(scene,camera);rasterReady=true;
  })();return rasterPromise;
 }
 async function prepareProgressive(){
  if(preparing)return preparing;
  preparing=(async()=>{
   await prepareRasterScene();const scene=progressiveScene;
   tracer=new WebGPUPathTracer(renderer);tracer.maxBounces=10;tracer.maxSamples=Number($('#quality').value);tracer.frameBudget=90000;tracer.targetFrameTime=18;tracer.asyncCompile=true;tracer.dynamicLowRes=true;tracer.lowResScale=.3;tracer.renderScale=1;tracer.renderDelay=250;tracer.fadeDuration=200;
   denoiser=new OIDNDenoiser({initUNetFromURL,auxWeightsUrl:'weights/rt_hdr_alb_nrm_small.tza',maxTileSize:256,dynamicTile:false});tracer.setDenoiser(denoiser);
   denoiser.addEventListener('error',e=>fail(e.error));
   await tracer.setScene(scene,camera);progressiveReady=true;tracer.updateCamera();lastChange=performance.now();
  })();return preparing;
 }
 function cancelCompare(){if(compareJob){compareJob=null;$('#saved').textContent='视角或画质已改变，本次对比已取消，请在同一视角重新保存。';$('#saveCompare').disabled=false;}}
 controls.addEventListener('start',()=>{dragging=true;cancelCompare();});
 controls.addEventListener('end',()=>{dragging=false;lastChange=performance.now();});
 controls.addEventListener('change',()=>{resetSamples();});
 $('#interior').onclick=()=>{cancelCompare();view('interior');};$('#closeup').onclick=()=>{cancelCompare();view('closeup');};
 $('#enhanced').onclick=()=>{cancelCompare();choose('enhanced');};
 $('#baked').onclick=()=>{cancelCompare();choose('baked');};$('#progressive').onclick=()=>{cancelCompare();choose('progressive');};
 $('#front').onclick=()=>{cancelCompare();view('front');};
 $('#outside').onclick=()=>{cancelCompare();view('outside');};
 $('#cutaway').onchange=e=>{cutaway.setEnabled(e.target.checked);cancelCompare();resetSamples();};
 $('#quality').onchange=e=>{cancelCompare();if(tracer)tracer.maxSamples=Number(e.target.value);$('#progress').max=Number(e.target.value);resetSamples();};
 $('#restart').onclick=()=>{cancelCompare();resetSamples();};
 $('#startSampling').onclick=()=>{cancelCompare();samplingRequested=!samplingRequested;if(samplingRequested)prepareProgressive().catch(error=>{samplingRequested=false;fail(error);});};
 async function archive(name,image){const blob=await new Promise(resolve=>image.toBlob(resolve,'image/png'));if(!blob)throw Error('无法保存当前画面');const response=await fetch('/__archive/v23/'+name,{method:'POST',headers:{'X-White-Model-Archive':'local-viewer'},body:blob});if(!response.ok)throw Error('归档失败，请重启本地服务。');}
 function snapshot(){const out=document.createElement('canvas');out.width=canvas.width;out.height=canvas.height;out.getContext('2d').drawImage(canvas,0,0);return out;}
 // Read submitted frames inside the animation callback, never a discarded GPU buffer.
 let saveRequested=false;
 $('#save').onclick=()=>{saveRequested=true;};
 $('#saveCompare').onclick=async()=>{
  $('#saveCompare').disabled=true;$('#saved').textContent='正在计算同视角渐进画面，期间仍可拖动取消。';
  compareJob={returnMode:mode};choose('progressive');samplingRequested=true;
  try{await Promise.all([prepareProgressive(),prepareEnhanced()]);}catch(e){cancelCompare();fail(e);}
 };
 $('#benchmark').onclick=async()=>{
  if(benchmark)return;
  $('#benchmark').disabled=true;$('#performance').textContent='准备两种模式的相同旋转路径…';
  try{await Promise.all([prepareRasterScene(),prepareEnhanced()]);benchmark={returnMode:mode,position:camera.position.clone(),target:controls.target.clone(),phase:'warmup',start:performance.now(),last:0,times:[],results:{},offset:camera.position.clone().sub(controls.target)};choose('enhanced');controls.enabled=false;}
  catch(e){$('#benchmark').disabled=false;fail(e);}
 };
 function benchmarkStep(now){
  if(!benchmark)return;const b=benchmark,elapsed=now-b.start;
  camera.position.copy(b.target).add(b.offset.clone().applyAxisAngle(new THREE.Vector3(0,1,0),Math.sin(elapsed/1300)*.12));camera.lookAt(b.target);dragging=true;
  if(elapsed>700&&b.last)b.times.push(now-b.last);b.last=now;
  if(elapsed<4700)return;
  const sorted=b.times.slice().sort((a,b)=>a-b),mean=b.times.reduce((a,b)=>a+b,0)/b.times.length;
  if(b.phase==='warmup'){b.phase='enhanced';b.start=now;b.last=0;b.times=[];return;}
  b.results[b.phase]={frames:b.times.length,mean_frame_ms:+mean.toFixed(2),p95_frame_ms:+sorted[Math.floor(sorted.length*.95)].toFixed(2),fps:+(1000/mean).toFixed(1)};
  if(b.phase==='enhanced'){b.phase='progressive';b.start=now;b.last=0;b.times=[];choose('progressive');return;}
  camera.position.copy(b.position);controls.target.copy(b.target);controls.update();controls.enabled=true;dragging=false;resetSamples();choose(b.returnMode);
  const r=b.results;const report={resolution:[canvas.width,canvas.height],enhanced_render_scale:1,normal_dragging_scale:metricModel.rendering.bathroom_realtime_preview.moving_scale,method:'foreground RAF intervals along same small orbit; progressive means raster dragging preview, not path tracing; first 700ms excluded per phase',...r};status.dataset.benchmark=JSON.stringify(report);fetch('/__archive/v23/bathroom-realtime-benchmark.json',{method:'POST',headers:{'X-White-Model-Archive':'local-viewer'},body:JSON.stringify(report,null,2)}).catch(fail);
  $('#performance').textContent=`同路径：实时增强 ${r.enhanced.fps} fps（P95 ${r.enhanced.p95_frame_ms}ms）；原快速预览 ${r.progressive.fps} fps（P95 ${r.progressive.p95_frame_ms}ms）。测试均为100%内部尺寸，正常拖动增强为70%；快速预览不是路径追踪帧率。`;
  benchmark=null;$('#benchmark').disabled=false;
 }
 view('interior');choose('enhanced');$('#backend').textContent='WebGPU';status.dataset.backend='webgpu';
 $('#diagnostics').textContent='默认实时增强 · GTAO/SSR/完整房间局部反射 · 阴影为面光源的聚光近似 · 间接光为补光近似 · 不烘焙 · 渐进手动开始';
 renderer.setAnimationLoop(()=>{
  if(document.hidden){if(benchmark){camera.position.copy(benchmark.position);controls.target.copy(benchmark.target);controls.enabled=true;dragging=false;choose(benchmark.returnMode);benchmark=null;$('#benchmark').disabled=false;$('#performance').textContent='页面切到后台，测试已取消，请保持页面可见后重测。';resetSamples();}return;}
  const now=performance.now(),dt=now-lastFrame;lastFrame=now;navigation.update(now);controls.update();benchmarkStep(now);cutaway.update();status.dataset.cutawayPlanes=String(cutaway.planeCount);recent.push(dt);if(recent.length>60)recent.shift();
  status.dataset.camera=JSON.stringify({position:camera.position.toArray(),target:controls.target.toArray(),fov:camera.fov,aspect:camera.aspect});
  status.dataset.frameMs=(recent.reduce((a,b)=>a+b,0)/recent.length).toFixed(1);
  if(mode==='enhanced'&&enhanced){
   const moving=dragging||now-lastChange<180;enhanced.render(benchmark?false:moving);status.dataset.renderScale=String(enhanced.renderScale);state('realtime',moving?'实时增强 · 流畅旋转':'实时增强 · 无需等待采样');
  }else if(mode==='enhanced'){renderer.clear();state('building','准备实时阴影、反射与遮蔽…');
  }else if(mode==='baked'&&baked){
   renderer.render(baked.scene,camera);state('realtime',dragging?'旧烘焙布局 · 实时旋转':'旧烘焙布局 · 位置未更新，仅供回看');$('#samples').textContent='固定光照已就绪 · 高光随视角变化';
  }else if(mode==='baked'||!rasterReady){
   if(progressiveScene)renderer.render(progressiveScene,camera);else renderer.clear();
   state('building',mode==='baked'?'加载已有试验光照 · 不执行烘焙':'准备渐进场景 · 稍后可旋转');
  }
  else if(!samplingRequested||dragging){renderer.render(progressiveScene,camera);state(dragging?'moving':'paused',dragging?'快速旋转预览 · 采样已暂停':'快速预览 · 点击开始采样');}
  else if(!progressiveReady||now-lastChange<250){renderer.render(progressiveScene,camera);state('building','准备手动采样…');}
  else{
   tracer.renderSample();if(tracer.compiling){renderer.render(progressiveScene,camera);state('compiling','首次准备光线追踪…');}
   else{state(tracer.complete?'complete':denoiser.running?'denoising':'rendering',tracer.complete?'渐进已清晰 · 可切换实时增强比较':denoiser.running?'渐进降噪中…':'渐进计算 · 逐步清晰');if(tracer.complete&&completeSince===null){completeSince=now;status.dataset.convergenceMs=(now-lastChange).toFixed(0);}}
   if(now-lastRead>700&&!reading){reading=true;lastRead=now;tracer.getSampleCountsAsync().then(s=>{if(mode!=='progressive'||!samplingRequested)return;status.dataset.samples=(s.avg||0).toFixed(2);$('#samples').textContent=`${(s.avg||0).toFixed(1)} / ${tracer.maxSamples} 采样`;$('#progress').value=s.avg||0;}).catch(fail).finally(()=>reading=false);}
  }
  status.dataset.samplingRequested=String(samplingRequested);
  status.dataset.tracerReady=String(progressiveReady);
  $('#startSampling').disabled=!rasterReady;$('#startSampling').textContent=samplingRequested?'暂停采样':'开始采样';
  if(compareJob&&enhanced&&progressiveReady&&tracer.complete&&mode==='progressive'){
   const job=compareJob;compareJob=null;const progressive=snapshot();enhanced.render(false);const quick=snapshot();
   const output=document.createElement('canvas');output.width=canvas.width*2;output.height=canvas.height+40;const ctx=output.getContext('2d');ctx.fillStyle='#f6f8f4';ctx.fillRect(0,0,output.width,output.height);ctx.drawImage(quick,0,40);ctx.drawImage(progressive,canvas.width,40);ctx.fillStyle='#283b3a';ctx.font='16px sans-serif';ctx.fillText('实时增强 · 阴影 / AO / 反射',16,26);ctx.fillText(`渐进渲染 · ${tracer.maxSamples} 采样 + 降噪`,canvas.width+16,26);
   Promise.all([archive('bathroom-enhanced.png',quick),archive('bathroom-progressive.png',progressive),archive('bathroom-realtime-comparison.png',output)]).then(()=>{$('#saved').textContent='已保存同一视角两种实际渲染和并排对比图。';}).catch(fail).finally(()=>$('#saveCompare').disabled=false);choose(job.returnMode);
  }
  if(saveRequested&&((mode==='enhanced'&&enhanced)||(mode==='baked'&&baked)||(mode==='progressive'&&rasterReady))){saveRequested=false;const name=mode==='enhanced'?'bathroom-enhanced.png':mode==='baked'?'bathroom-baked.png':cutaway.planeCount?'bathroom-cutaway.png':'bathroom-progressive.png';archive(name,snapshot()).then(()=>$('#saved').textContent='已保存当前实际渲染画面。').catch(fail);}
 });
 new ResizeObserver(()=>{cancelCompare();resize();}).observe(stage);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden)lastChange=performance.now();});
}
main().catch(fail);
