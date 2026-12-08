import {MOUSE,Vector3} from 'three';

// Shared by HTTP and standalone viewers. Owns key state and first-person motion;
// OrbitControls still owns ordinary orbit/pan/zoom and camera change events.
export function createNavigation(camera,controls,canvas,{button,hint,onEnter=()=>{},onInteract=()=>{},events=window,page=document}={}){
 const keys=new Set(),forward=new Vector3(),right=new Vector3(),up=new Vector3(0,1,0);
 let walk=false,space=false,look=null,lastTime=null;
 const editable=target=>target?.closest?.('input,select,textarea,button,a,[contenteditable]:not([contenteditable="false"]),[role="textbox"],[role="slider"]');
 const orbitHint='左键拖动旋转 · 按住空格＋左键拖动平移 · 右键/方向键平移 · 滚轮缩放';
 const walkHint='室内漫游：WASD移动 · 左键拖动转头 · Q升/E降 · Shift加速 · 空格拖动平移 · Esc退出（无碰撞）';
 function refresh(){
  controls.mouseButtons.LEFT=space?MOUSE.PAN:MOUSE.ROTATE;
  controls.enableRotate=!walk;controls.enableZoom=!walk;
  canvas.style.cursor=space?'grab':walk?'crosshair':'';
  if(button){button.textContent=walk?'退出室内漫游':'进入室内漫游';button.setAttribute('aria-pressed',String(walk));}
  if(hint)hint.textContent=walk?walkHint:space?'平移中：按住空格并用左键拖动，松开空格恢复旋转':orbitHint;
  canvas.dataset.navigation=walk?'walk':'orbit';canvas.dataset.spacePan=String(space);
 }
 function pan(dx,dy){
  if(controls.pan){controls.pan(dx,dy);return;}
  // Legacy full-house OrbitControls has no public pan method.
  camera.updateMatrixWorld();
  const distance=camera.position.distanceTo(controls.target)*Math.tan(camera.fov*Math.PI/360);
  const scale=2*distance/Math.max(1,canvas.clientHeight);
  const shift=new Vector3().setFromMatrixColumn(camera.matrix,0).multiplyScalar(-dx*scale)
   .add(new Vector3().setFromMatrixColumn(camera.matrix,1).multiplyScalar(dy*scale));
  camera.position.add(shift);controls.target.add(shift);controls.update();
 }
 function clear(){keys.clear();space=false;look=null;lastTime=null;refresh();}
 function setWalk(value){
  if(!controls.enabled)return;
  clear();if(value&&!walk)onEnter();walk=value;refresh();canvas.focus();onInteract();
 }
 button?.addEventListener('click',()=>setWalk(!walk));
 events.addEventListener('keydown',event=>{
  if(event.defaultPrevented||event.altKey||event.ctrlKey||event.metaKey||!controls.enabled)return;
  if(event.code==='Escape'&&walk){event.preventDefault();setWalk(false);return;}
  if(editable(event.target))return;
  if(event.code==='Space'){event.preventDefault();space=true;refresh();return;}
  const delta={ArrowLeft:[1,0],ArrowRight:[-1,0],ArrowUp:[0,1],ArrowDown:[0,-1]}[event.key];
  if(delta){event.preventDefault();onInteract();const speed=event.shiftKey?21:7;pan(delta[0]*speed,delta[1]*speed);return;}
  if(walk&&['KeyW','KeyA','KeyS','KeyD','KeyQ','KeyE','ShiftLeft','ShiftRight'].includes(event.code)){
   event.preventDefault();keys.add(event.code);onInteract();
  }
 });
 events.addEventListener('keyup',event=>{keys.delete(event.code);if(event.code==='Space'){space=false;refresh();}});
 events.addEventListener('blur',clear);
 page.addEventListener('visibilitychange',()=>{if(page.hidden)clear();});
 canvas.addEventListener('pointerdown',event=>{
  if(!walk||space||event.button!==0||!controls.enabled)return;
  event.preventDefault();event.stopImmediatePropagation();canvas.focus();canvas.setPointerCapture(event.pointerId);
  look={id:event.pointerId,x:event.clientX,y:event.clientY};onInteract();
 },true);
 canvas.addEventListener('pointermove',event=>{
  if(!look||event.pointerId!==look.id)return;
  event.preventDefault();event.stopImmediatePropagation();
  const offset=controls.target.clone().sub(camera.position),distance=Math.max(.12,offset.length());
  const yaw=Math.atan2(offset.x,offset.z)-(event.clientX-look.x)*.004;
  const pitch=Math.max(-1.45,Math.min(1.45,Math.asin(offset.y/distance)-(event.clientY-look.y)*.004));
  controls.target.copy(camera.position).add(new Vector3(Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch)).multiplyScalar(distance));
  look.x=event.clientX;look.y=event.clientY;controls.update();onInteract();
 },true);
 const endLook=event=>{if(look&&event.pointerId===look.id){look=null;onInteract();}};
 canvas.addEventListener('pointerup',endLook,true);canvas.addEventListener('pointercancel',endLook,true);canvas.addEventListener('lostpointercapture',endLook);
 refresh();
 return {
  setWalk,
  update(now){
   const dt=lastTime===null?0:Math.min(.05,Math.max(0,(now-lastTime)/1000));lastTime=now;
   if(!controls.enabled){clear();return;}
   if(!walk||!keys.size)return;
   camera.getWorldDirection(forward);forward.y=0;if(forward.lengthSq()<1e-8)return;forward.normalize();right.crossVectors(forward,up).normalize();
   const motion=new Vector3().addScaledVector(forward,Number(keys.has('KeyW'))-Number(keys.has('KeyS')))
    .addScaledVector(right,Number(keys.has('KeyD'))-Number(keys.has('KeyA')))
    .addScaledVector(up,Number(keys.has('KeyQ'))-Number(keys.has('KeyE')));
   if(!motion.lengthSq()||!dt)return;
   const speed=keys.has('ShiftLeft')||keys.has('ShiftRight')?1.2:.4;motion.normalize().multiplyScalar(speed*dt);
   camera.position.add(motion);controls.target.add(motion);controls.update();onInteract();
  }
 };
}
