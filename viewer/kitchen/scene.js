import * as THREE from 'three/webgpu';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {mergeGeometries} from 'three/addons/utils/BufferGeometryUtils.js';
import {createFixtures} from '../fixtures.js';

// All sizes derive from the authoritative millimetre model. Finishes are a
// separate display layer; this module never changes the room or fixture data.
export function kitchenDimensions(model){
 const room=model.rooms.find(r=>r.id==='ROOM-06'),points=room.rings.find(r=>r.role==='exterior').points_mm;
 const xs=points.map(p=>p[0]),ys=points.map(p=>p[1]),x0=Math.min(...xs),y0=Math.min(...ys);
 const hood=model.fixture_layout.items.find(f=>f.id==='F06'),hob=model.fixture_layout.items.find(f=>f.id==='F08');
 const hobTop=hob.height_mm+20,hoodBottom=hood.bottom_mm-3,config=model.rendering.kitchen_preview;
 return {x0,y0,width:(Math.max(...xs)-x0)/1000,depth:(Math.max(...ys)-y0)/1000,
  height:model.openings.find(w=>w.id==='N03').head_mm/1000,
  split:(hobTop+(hoodBottom-hobTop)*config.split.fraction_from_hob)/1000,hobTop,hoodBottom};
}
export function createKitchenScene(model,{woodMap=null}={}){
 const size=kitchenDimensions(model),config=model.rendering.kitchen_preview,{width:W,depth:D,height:H,split}=size;
 const root=new THREE.Group();root.name='kitchen_detail';const materials=new Set();
 const ceramic=new THREE.MeshPhysicalMaterial({color:0xf3f1e9,roughness:.23,clearcoat:.9,clearcoatRoughness:.11,ior:1.5});
 const grout=new THREE.MeshStandardMaterial({color:0xd7d3c9,roughness:.8});
 const white=new THREE.MeshStandardMaterial({color:0xf1f0e9,roughness:.65});
 function add(geometry,material,name){const mesh=new THREE.Mesh(geometry,material);mesh.name=name;mesh.castShadow=true;mesh.receiveShadow=true;root.add(mesh);materials.add(material);return mesh;}
 function box(x,y,z,w,h,d,material,name,radius=0){const geometry=radius?new RoundedBoxGeometry(w,h,d,2,Math.min(radius,w/4,h/4,d/4)):new THREE.BoxGeometry(w,h,d);geometry.translate(x,y,z);return add(geometry,material,name);}
 const win=model.openings.find(w=>w.id==='N03'),wx0=(win.box_mm[0]-size.x0)/1000,wx1=(win.box_mm[2]-size.x0)/1000,wb=win.sill_mm/1000,wt=win.head_mm/1000;
 // Complete opaque envelope, including the ceiling, remains in shadow/reflection passes.
 box(W+.06,H/2,D/2,.12,H,D+.16,white,'east_wall');box(W/2,H/2,D+.06,W,H,.12,white,'south_wall');
 box(wx0/2,H/2,-.06,wx0,H,.12,white,'north_left');box((wx1+W)/2,H/2,-.06,W-wx1,H,.12,white,'north_right');
 box((wx0+wx1)/2,wb/2,-.06,wx1-wx0,wb,.12,white,'north_sill_wall');
 if(H>wt)box((wx0+wx1)/2,(wt+H)/2,-.06,wx1-wx0,H-wt,.12,white,'north_lintel');
 box(W/2,H+.02,D/2,W+.2,.04,D+.2,white,'opaque_ceiling');
 const floorGrout=new THREE.MeshStandardMaterial({color:0xaca18b,roughness:.9});box(W/2,-.012-config.floor.grout_recess_mm/1000,D/2,W,.024,D,floorGrout,'floor_grout');
 // Subtract the actual window opening from both brick fields, including edge cuts.
 function pieces(a,b,c,d,opening){
  if(!opening)return [[a,b,c,d]];const [l,lo,r,hi]=opening;
  if(c<=l||a>=r||d<=lo||b>=hi)return [[a,b,c,d]];
  return [[a,b,Math.min(c,l),d],[Math.max(a,r),b,c,d],[Math.max(a,l),b,Math.min(c,r),Math.min(d,lo)],[Math.max(a,l),Math.max(b,hi),Math.min(c,r),d]].filter(q=>q[2]-q[0]>.001&&q[3]-q[1]>.001);
 }
 const counts={lower:0,upper:0,floor:0};
 for(const wall of ['north','east','south']){
  const L=wall==='east'?D:W,opening=wall==='north'?[wx0,wb,wx1,wt]:null;
  const place=(u,y,depth)=>wall==='north'?[u,y,depth]:wall==='east'?[W-depth,y,u]:[u,y,D-depth];
  const make=(w,h,d)=>wall==='east'?new RoundedBoxGeometry(d,h,w,2,.0003):new RoundedBoxGeometry(w,h,d,2,.0003);
  for(const [key,z0,z1,tile] of [['lower',0,split,config.lower_wall.tile_mm],['upper',split,H,config.upper_wall.tile_mm]]){
   const geometries=[],backings=[],tw=tile[0]/1000,th=tile[1]/1000,gap=config.grout.width_mm/1000;
   for(let v=z0;v<z1-1e-6;v+=th)for(let u=0;u<L-1e-6;u+=tw){
    for(const [a,b,c,d] of pieces(u,v,Math.min(L,u+tw),Math.min(z1,v+th),opening)){
     const w=c-a-gap,h=d-b-gap;if(w<=0||h<=0)continue;
     const geom=make(w,h,.008),pos=place((a+c)/2,(b+d)/2,.004);geom.translate(...pos);geometries.push(geom);counts[key]++;
     // Backing top only 0.2mm behind face; no deep channels between tiles.
     const backing=wall==='east'?new THREE.BoxGeometry(.002,d-b,c-a):new THREE.BoxGeometry(c-a,d-b,.002);backing.translate(...place((a+c)/2,(b+d)/2,.0068));backings.push(backing);
    }
   }
   for(const [list,mat,suffix] of [[geometries,ceramic,'tiles'],[backings,grout,'joints']])if(list.length){const merged=mergeGeometries(list);list.forEach(g=>g.dispose());add(merged,mat,wall+'_'+key+'_'+suffix);}
  }
 }
 const plankL=config.floor.plank_length_mm/1000,widths=config.floor.plank_widths_mm.map(w=>w/1000),gap=config.grout.width_mm/1000;
 const woodMaterials=Array.from({length:8},(_,i)=>{
  const map=woodMap?.clone()||null;
  if(map){map.wrapS=map.wrapT=THREE.RepeatWrapping;map.repeat.set(.65,.9);map.offset.set((i*.173)% .35,(i*.127)%.1);map.anisotropy=8;map.needsUpdate=true;}
  return new THREE.MeshStandardMaterial({map,color:new THREE.Color().setScalar(.96+i*.009),roughness:config.floor.roughness});
 });
 for(let z=0,row=0;z<D-1e-6;row++){
  const plankW=widths[row%widths.length],w=Math.min(plankW,D-z);
  for(let x=-(row%3)*plankL/3;x<W;x+=plankL){
   const a=Math.max(0,x),b=Math.min(W,x+plankL);if(b-a<.005)continue;
   const plank=box((a+b)/2,-.004,z+w/2,b-a-gap,.008,w-gap,woodMaterials[(row*3+counts.floor)%8],'wood_grain_tile_'+counts.floor++,.0004);
   plank.userData={nominal_width_m:plankW,nominal_length_m:plankL,long_axis:'x'};
   // Grain follows the rotated long edge. Narrow/wide boards keep their own
   // width and a clipped end samples only its portion of the full plank.
   const positions=plank.geometry.attributes.position,uv=plank.geometry.attributes.uv;
   for(let i=0;i<positions.count;i++)uv.setXY(i,(positions.getZ(i)-z)/plankW,(positions.getX(i)-x)/plankL);
   uv.needsUpdate=true;
  }
  z+=plankW;
 }
 // Reuse the authoritative latest fixture footprints, including the 700mm clearance.
 const wanted=model.fixture_layout.items.filter(f=>f.room_id==='ROOM-06'),props=createFixtures({items:wanted});
 props.position.set(6.4-size.x0/1000,0,3.465-size.y0/1000);
 const finishes=config.fixture_finishes;
 const palette=Object.fromEntries(['stainless','white_glass','black_glass'].map(key=>[key,new THREE.MeshPhysicalMaterial(finishes[key])]));
 palette.stainless.userData.environmentIntensity=finishes.stainless.envMapIntensity;
 Object.values(palette).forEach(m=>materials.add(m));
 // Fine directional grooves live in normal/roughness, not painted grey stripes.
 const brushed=finishes.countertop_brushed,N=512,normalBytes=new Uint8Array(N*N*4),roughBytes=new Uint8Array(N*N*4);
 for(let y=0;y<N;y++)for(let x=0;x<N;x++){
  const k=(y*N+x)*4,phase=y*2.39996;
  const groove=Math.sin(phase)*.55+Math.sin(y*5.173+x*.009)*.3+Math.sin(y*1.137+x*.017)*.15;
  const nz=groove*.65,ny=Math.sqrt(1-nz*nz);
  normalBytes.set([128,Math.round(127.5+nz*127.5),Math.round(127.5+ny*127.5),255],k);
  const r=Math.round(225+groove*23);roughBytes.set([r,r,r,255],k);
 }
 function brushedMap(bytes){const map=new THREE.DataTexture(bytes,N,N);map.wrapS=map.wrapT=THREE.RepeatWrapping;map.magFilter=THREE.LinearFilter;map.minFilter=THREE.LinearMipmapLinearFilter;map.generateMipmaps=true;map.anisotropy=8;map.needsUpdate=true;return map;}
 const countertopSteel=new THREE.MeshPhysicalMaterial({color:brushed.color,metalness:1,roughness:brushed.roughness,anisotropy:brushed.anisotropy,anisotropyRotation:brushed.anisotropyRotation,normalMap:brushedMap(normalBytes),roughnessMap:brushedMap(roughBytes),normalScale:new THREE.Vector2(brushed.normal_scale,brushed.normal_scale)});
 countertopSteel.userData.environmentIntensity=brushed.env_map_intensity;materials.add(countertopSteel);
 const burner=new THREE.MeshStandardMaterial({color:0x35383a,metalness:.65,roughness:.38});
 const display=new THREE.MeshStandardMaterial({color:0x303738,roughness:.24});
 const switchSurfaces=new Map(finishes.switchable.map(id=>[id,[]]));
 props.traverse(mesh=>{if(!mesh.isMesh)return;const id=mesh.parent.userData.fixture_id,index=mesh.parent.children.indexOf(mesh);
  if(mesh.material.transmission>0)return;
  if(switchSurfaces.has(id)){
   // Only the housing changes. Keep the heater display and pipe fittings distinct.
   if(id==='F08'&&index>0)mesh.material=burner;
   else if(id==='F09'&&index===2)mesh.material=display;
   else if(id==='F09'&&index>2)mesh.material=palette.stainless;
   else{mesh.material=palette[finishes.defaults[id]];switchSurfaces.get(id).push(mesh);}
   }else if(id==='F04'&&mesh.userData.surface==='countertop'){
   mesh.material=countertopSteel;
   const position=mesh.geometry.attributes.position,normals=mesh.geometry.attributes.normal,uv=mesh.geometry.attributes.uv,span=brushed.texture_span_mm/1000;
   for(let i=0;i<position.count;i++){
    if(Math.abs(normals.getY(i))>.5)uv.setXY(i,position.getX(i)/span,position.getZ(i)/span);
    else if(Math.abs(normals.getX(i))>.5)uv.setXY(i,position.getZ(i)/span,position.getY(i)/span);
    else uv.setXY(i,position.getX(i)/span,position.getY(i)/span);
   }
   uv.needsUpdate=true;
  }else if(id==='F05')mesh.material=palette.stainless;
  else{mesh.material=mesh.material.clone();mesh.material.color.set(0xeeeae1);mesh.material.roughness=.38;}
  materials.add(mesh.material);
 });root.add(props);
 function setFixtureFinish(id,key){
  if(!switchSurfaces.has(id)||!Object.hasOwn(palette,key))throw new Error('Unknown fixture finish');
  for(const mesh of switchSurfaces.get(id))mesh.material=palette[key];
 }

 // Enamel overlays the existing small tiles without replacing their geometry.
 const backsplash=config.hob_backsplash,counter=model.fixture_layout.items.find(f=>f.id==='F04');
 const panelBottom=counter.height_mm/1000,panelThickness=backsplash.thickness_mm/1000;
 const enamel=new THREE.MeshPhysicalMaterial({color:backsplash.color,metalness:0,roughness:backsplash.roughness,clearcoat:backsplash.clearcoat,clearcoatRoughness:backsplash.clearcoatRoughness,ior:1.5});
 box(W-.008-backsplash.gap_from_tile_face_mm/1000-panelThickness/2,(panelBottom+split)/2,D/2,panelThickness,split-panelBottom,D*backsplash.wall_span_fraction,enamel,'white_enamel_hob_backsplash',.0006);
 // Cabinet front reveals and slim handles; keep sink cutout and hob dimensions intact.
 const doorMat=new THREE.MeshStandardMaterial({color:0xe5e2d9,roughness:.4}),metal=new THREE.MeshStandardMaterial({color:0xb8bcba,metalness:.8,roughness:.26});
 const toX=x=>(x-size.x0)/1000,toZ=z=>(z-size.y0)/1000;
 for(const [a,b] of [[10645,11235],[11240,11825]]){
  box(toX((a+b)/2),.432,toZ(4195),(b-a)/1000,.70,.018,doorMat,'window_cabinet_front',.002);
  box(toX((a+b)/2),.73,toZ(4209),.24,.012,.018,metal,'cabinet_handle',.002);
 }
 for(let y=4230;y<5360;y+=380){box(toX(11927),.432,toZ(y+174),.018,.70,.344,doorMat,'hob_cabinet_front',.002);box(toX(11912),.73,toZ(y+174),.018,.012,.20,metal,'cabinet_handle',.002);}
 // Thin window frame and a softly translucent daylight aperture.
 const glass=new THREE.MeshPhysicalMaterial({color:0xe2edf1,roughness:.18,transparent:true,opacity:.16,depthWrite:false});
 const pane=box((wx0+wx1)/2,(wb+wt)/2,-.05,wx1-wx0,wt-wb,.004,glass,'window_glass');pane.castShadow=false;
 for(const x of [wx0,(wx0+wx1)/2,wx1])box(x,(wb+wt)/2,-.005,.025,wt-wb,.045,white,'window_mullion');
 for(const y of [wb,wt])box((wx0+wx1)/2,y,-.005,wx1-wx0+.025,.025,.045,white,'window_frame');
 box((wx0+wx1)/2,wb-.012,.025,wx1-wx0+.06,.024,.13,white,'window_sill');
 root.userData={...size,tileCounts:counts,revision:config.revision};
 return {root,materials,size,setFixtureFinish,window:{x:(wx0+wx1)/2,y:(wb+wt)/2,width:wx1-wx0,height:wt-wb}};
}
