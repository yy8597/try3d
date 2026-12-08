import assert from 'node:assert/strict';
import {PerspectiveCamera,Vector3,MOUSE} from 'three/webgpu';
import {createNavigation} from './navigation.js';

class Surface extends EventTarget {
 style={};dataset={};textContent='';attrs={};
 setAttribute(k,v){this.attrs[k]=v;}
 focus(){} setPointerCapture(){}
}
const events=new EventTarget(),page=new EventTarget(),canvas=new Surface(),button=new Surface(),hint=new Surface();
const camera=new PerspectiveCamera();camera.position.set(0,1.5,0);
const controls={enabled:true,mouseButtons:{},target:new Vector3(0,1.5,-1),update(){camera.lookAt(this.target);camera.updateMatrixWorld();},pan(){}};
controls.update();
const nav=createNavigation(camera,controls,canvas,{button,hint,events,page});
function key(type,code,extra={}){const event=new Event(type,{cancelable:true});Object.assign(event,{code,key:code,...extra});events.dispatchEvent(event);return event;}
key('keydown','Space');assert.equal(controls.mouseButtons.LEFT,MOUSE.PAN);assert.ok(hint.textContent.includes('平移中'));
key('keyup','Space');assert.equal(controls.mouseButtons.LEFT,MOUSE.ROTATE);
button.dispatchEvent(new Event('click'));assert.equal(canvas.dataset.navigation,'walk');
key('keydown','KeyW');nav.update(0);nav.update(50);assert.ok(Math.abs(camera.position.z+.02)<1e-9,'0.4m/s frame-independent walk');
key('keyup','KeyW');const stopped=camera.position.clone();nav.update(100);assert.ok(camera.position.equals(stopped));
key('keydown','KeyD');key('keydown','ShiftLeft');nav.update(150);assert.ok(Math.abs(camera.position.x-.06)<1e-9,'Shift accelerates');
events.dispatchEvent(new Event('blur'));const blurred=camera.position.clone();nav.update(200);nav.update(250);assert.ok(camera.position.equals(blurred),'blur clears held keys');
key('keydown','Space');page.hidden=true;page.dispatchEvent(new Event('visibilitychange'));assert.equal(controls.mouseButtons.LEFT,MOUSE.ROTATE);
key('keydown','KeyQ');nav.update(300);nav.update(350);assert.ok(camera.position.y>1.5);key('keyup','KeyQ');
const beforeLook=camera.position.clone();
for(const [type,x,y] of [['pointerdown',10,10],['pointermove',50,30],['pointerup',50,30]]){
 const event=new Event(type,{cancelable:true});Object.assign(event,{pointerId:1,button:0,clientX:x,clientY:y});canvas.dispatchEvent(event);
}
assert.ok(camera.position.equals(beforeLook),'turn head without orbiting camera');assert.ok(controls.target.y<camera.position.y,'drag down looks down');
key('keydown','Escape');assert.equal(canvas.dataset.navigation,'orbit');assert.equal(controls.enableRotate,true);assert.equal(controls.enableZoom,true);
key('keydown','KeyW');nav.update(400);nav.update(450);assert.ok(camera.position.equals(beforeLook),'WASD inactive outside walk');
console.log('Navigation: Space pan/restoration, walk speed, Shift, key release, blur, visibility, look and Esc passed.');
delete controls.pan;canvas.clientHeight=600;
const panBefore=camera.position.clone(),targetBefore=controls.target.clone();
key('keydown','ArrowRight');
assert.ok(camera.position.distanceTo(panBefore)>0,'legacy full-house arrow pan moves camera');
assert.ok(camera.position.clone().sub(panBefore).distanceTo(controls.target.clone().sub(targetBefore))<1e-9,'legacy pan translates camera and target together');
console.log('Legacy OrbitControls arrow-pan compatibility passed.');
