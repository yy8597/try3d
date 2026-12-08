import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {MeshPhysicalMaterial,DataTexture} from 'three/webgpu';
import {applyTileGlaze} from './glaze.js';
const spec=JSON.parse(readFileSync(new URL('../../references/finishes/bathroom-tiles.json',import.meta.url)));
const source={height_maps:{green:{bump_scale_m:.000099},white:{bump_scale_m:.0000077}}};
const maps=[new DataTexture(new Uint8Array(16).fill(128),2,2),new DataTexture(new Uint8Array(16).fill(128),2,2)];
for(const [kind,name] of [['green','Sage glaze tone 3'],['white','White glazed ceramic 400x800']]){
 const realtime=new MeshPhysicalMaterial({color:'#81af98'}),progressive=realtime.clone();
 realtime.name=progressive.name=name;const color=realtime.color.clone();
 assert.ok(applyTileGlaze(realtime,spec,maps,source));assert.ok(applyTileGlaze(progressive,spec,maps,source));
 for(const key of ['roughness','clearcoat','clearcoatRoughness','ior','metalness','iridescence','iridescenceIOR','iridescenceThicknessMaximum','bumpScale'])assert.equal(realtime[key],progressive[key]);
 assert.ok(realtime.color.equals(color));assert.equal(realtime.metalness,0);
 assert.ok(realtime.iridescence>0&&realtime.iridescence<.1);assert.ok(realtime.bumpScale>source.height_maps[kind].bump_scale_m);
 assert.ok(realtime.clearcoatNormalMap?.isTexture);assert.equal(realtime.clearcoatNormalMap,progressive.clearcoatNormalMap);
 assert.equal(realtime.bumpMap,maps[kind==='green'?0:1]);
}
const grout=new MeshPhysicalMaterial({roughness:.8});grout.name='Recessed warm grout';
assert.equal(applyTileGlaze(grout,spec,maps,source),false);assert.equal(grout.roughness,.8);assert.equal(grout.iridescence,0);
console.log('Pearl glaze: independent modes agree, colours preserved, subtle dielectric finish; grout excluded.');

const {heightNormalData}=await import('./glaze-normal.js');
const flat=heightNormalData(new Uint8Array(4*4*4).fill(128),4,4,1,1);
assert.deepEqual([...flat.slice(0,4)],[.5,.5,1,1]);
const ramp=new Uint8Array(4*4*4);for(let y=0;y<4;y++)for(let x=0;x<4;x++){const i=(y*4+x)*4;ramp[i]=x*60;ramp[i+3]=255;}
const wave=heightNormalData(ramp,4,4,.3,.3);assert.ok(wave[(1*4+1)*4]<.5);assert.equal(wave[(1*4+1)*4+1],.5);
