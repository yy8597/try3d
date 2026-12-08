import {createNavigation} from './navigation.js';
import * as THREE from 'three/webgpu';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {createEnhancedPreview} from './enhanced.js';
import {createCutaway} from './cutaway.js';

// The packager embeds one immutable scene snapshot; no HTTP or filesystem reads.
const $=s=>document.querySelector(s);
async function main(){
 const {config,model,heightMaps}=JSON.parse($('#offline-data').textContent);
 if(!navigator.gpu)throw Error('此浏览器未提供WebGPU。请用开启硬件加速的新版Chrome或Edge打开这个HTML文件。');
 const canvas=$('#render'),stage=$('#stage'),frame=$('#frame'),status=$('#status');
 const renderer=new THREE.WebGPURenderer({canvas,antialias:true});
 renderer.setPixelRatio(1);await renderer.init();
 if(!renderer.backend.isWebGPUBackend)throw Error('此预览需要WebGPU，请使用支持WebGPU的浏览器与硬件。');
 renderer.toneMapping=THREE.AgXToneMapping;renderer.toneMappingExposure=2**config.exposure_ev;
 const camera=new THREE.PerspectiveCamera(60,1,.025,50),cutaway=createCutaway(camera);
 const controls=new OrbitControls(camera,canvas);
 controls.enableDamping=false;controls.minDistance=.12;controls.maxDistance=6;controls.maxPolarAngle=Math.PI*.94;
 config.cameras.front={position:[.08,1.3,-.98],target:[1.711,1.3,-.98],vertical_fov_deg:82,reference_aspect:.85};
 config.cameras.outside={position:[-1.2,3.3,1],target:[.86,1.3,-.98],vertical_fov_deg:60,reference_aspect:1.1764705882352942};
 let preset='interior',dragging=false,lastChange=performance.now(),saveRequested=false;
 const navigation=createNavigation(camera,controls,canvas,{button:$('#walk'),hint:$('#navigationHint'),onEnter:()=>view('interior'),onInteract:()=>lastChange=performance.now()});
 function resize(){
  const ratio=config.cameras[preset].reference_aspect;
  const w=Math.max(1,Math.min(stage.clientWidth-24,(stage.clientHeight-40)*ratio)),h=w/ratio;
  frame.style.width=w+'px';frame.style.height=h+'px';renderer.setSize(Math.floor(w),Math.floor(h),false);
  camera.aspect=ratio;camera.updateProjectionMatrix();lastChange=performance.now();
 }
 function view(key){
  preset=key;const p=config.cameras[key];camera.fov=p.vertical_fov_deg;camera.position.fromArray(p.position);
  controls.target.fromArray(p.target);controls.update();resize();
  for(const name of Object.keys(config.cameras))$('#'+name)?.setAttribute('aria-pressed',String(name===key));
 }
 for(const key of Object.keys(config.cameras))$('#'+key).onclick=()=>view(key);
 controls.addEventListener('start',()=>dragging=true);
 controls.addEventListener('end',()=>{dragging=false;lastChange=performance.now();});
 controls.addEventListener('change',()=>lastChange=performance.now());
 canvas.tabIndex=0;

 $('#cutaway').onchange=event=>cutaway.setEnabled(event.target.checked);
 view('interior');new ResizeObserver(resize).observe(stage);
 const textures=await Promise.all(heightMaps.map(url=>new THREE.TextureLoader().loadAsync(url)));
 const enhanced=await createEnhancedPreview(renderer,camera,cutaway,'',config,model,textures);
 $('#notice').textContent='离线实时增强 · 拖动旋转，无需采样';
 $('#save').disabled=false;$('#save').onclick=()=>{saveRequested=true;$('#save').disabled=true;};
 status.dataset.mode='enhanced';
 renderer.setAnimationLoop(()=>{
  if(document.hidden)return;
  navigation.update(performance.now());controls.update();cutaway.update();
  enhanced.render(saveRequested?false:dragging||performance.now()-lastChange<180);
  status.dataset.state='realtime';status.dataset.cutawayPlanes=String(cutaway.planeCount);
  status.dataset.camera=JSON.stringify({position:camera.position.toArray(),target:controls.target.toArray()});
  status.textContent='实时增强 · 离线运行';
  if(saveRequested){
   saveRequested=false;
   // Capture immediately after rendering; WebGPU drawing buffers are transient.
   const copy=document.createElement('canvas');copy.width=canvas.width;copy.height=canvas.height;
   copy.getContext('2d').drawImage(canvas,0,0);
   copy.toBlob(blob=>{
    $('#save').disabled=false;
    if(!blob){$('#saved').textContent='图片生成失败，请重试。';return;}
    const url=URL.createObjectURL(blob),link=document.createElement('a');
    link.href=url;link.download='bathroom-enhanced.png';document.body.append(link);link.click();link.remove();
    setTimeout(()=>URL.revokeObjectURL(url),60000);
    $('#saved').textContent='已生成PNG并发起下载，请在浏览器下载列表查看。';
    $('#saved').dataset.width=String(copy.width);$('#saved').dataset.height=String(copy.height);
   },'image/png');
  }
 });
}
main().catch(error=>{
 console.error(error);document.querySelector('#notice').textContent='未能完成渲染';
 document.querySelector('#error').hidden=false;document.querySelector('#error').textContent=error.message;
 document.querySelector('#status').dataset.state='error';
});
