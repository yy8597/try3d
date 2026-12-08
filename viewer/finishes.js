import * as THREE from 'three';

// Room-side surfaces from actual union edges: openings remain empty and adjacent rooms stay white.
export async function createBathroomFinishes(data,clip){
 const root=new THREE.Group();root.name='bathroom_tile_preview';
 const spec=data.wall_finishes;if(!spec)return root;
 const room=data.rooms.find(r=>r.id===spec.room_id),pts=room.rings.flatMap(r=>r.points_mm);
 const xs=pts.map(p=>p[0]),ys=pts.map(p=>p[1]);
 const bounds=[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)];
 const loader=new THREE.TextureLoader(),source=spec.pbr_source;
 const images=await Promise.all(['diffuse.jpg','normal.jpg','roughness.jpg'].map(name=>loader.loadAsync('../'+source.local_directory+'/'+name)));
 function material(config){
  // Rebuild the millimetre tile layout using a real ceramic-face sample; no source grout is baked in.
  const size=2048,cell=size/4,[sx,sy,sw,sh]=source.face_sample_px;
  function atlas(background){const c=document.createElement('canvas');c.width=c.height=size;const ctx=c.getContext('2d');ctx.fillStyle=background;ctx.fillRect(0,0,size,size);return {canvas:c,ctx};}
  const albedo=atlas('#deddd7'),normal=atlas('rgb(128,128,255)'),roughness=atlas('rgb(235,235,235)'),base=new THREE.Color(config.color);
  for(let y=0;y<4;y++)for(let x=0;x<4;x++){
   const gx=config.grout_mm/config.tile_mm[0]*cell,gy=config.grout_mm/config.tile_mm[1]*cell;
   const rect=[x*cell+gx/2,y*cell+gy/2,cell-gx,cell-gy];
   const tile=document.createElement('canvas');tile.width=tile.height=cell;const ctx=tile.getContext('2d');
   ctx.drawImage(images[0].image,sx,sy,sw,sh,0,0,cell,cell);
   const pixels=ctx.getImageData(0,0,cell,cell),v=Math.sin(x*17+y*31)*(config===spec.white?.002:.012);
   const lookup=Array.from({length:766},(_,sum)=>{const variation=(sum/765-.65)*(config===spec.white?.10:.20)+v;const c=base.clone().multiplyScalar(1+variation).convertLinearToSRGB();return [c.r*255,c.g*255,c.b*255];});
   for(let i=0;i<pixels.data.length;i+=4){
    const rgb=lookup[pixels.data[i]+pixels.data[i+1]+pixels.data[i+2]];
    pixels.data[i]=rgb[0];pixels.data[i+1]=rgb[1];pixels.data[i+2]=rgb[2];
   }
   ctx.putImageData(pixels,0,0);albedo.ctx.drawImage(tile,...rect);
   normal.ctx.drawImage(images[1].image,sx,sy,sw,sh,...rect);
   roughness.ctx.drawImage(images[2].image,sx,sy,sw,sh,...rect);
   // Glossy glaze rather than the original worn-floor roughness.
   roughness.ctx.globalCompositeOperation='source-atop';roughness.ctx.fillStyle='rgba(40,40,40,.78)';roughness.ctx.fillRect(...rect);roughness.ctx.globalCompositeOperation='source-over';
  }
  // A narrow ceramic edge roll catches grazing light without adding thin stripe patterns.
  const normals=normal.ctx.getImageData(0,0,size,size),edge=config===spec.white?3:7;
  for(let y=0;y<size;y++)for(let x=0;x<size;x++){
   const u=x%cell,v=y%cell,gx=config.grout_mm/config.tile_mm[0]*cell/2,gy=config.grout_mm/config.tile_mm[1]*cell/2;
   if(u<gx||u>cell-gx||v<gy||v>cell-gy)continue;
   const dx=u-gx<edge?-(1-(u-gx)/edge):cell-gx-u<edge?1-(cell-gx-u)/edge:0;
   const dy=v-gy<edge?1-(v-gy)/edge:cell-gy-v<edge?-(1-(cell-gy-v)/edge):0;
   if(dx||dy){const i=(y*size+x)*4;normals.data[i]=128+dx*65;normals.data[i+1]=128+dy*65;normals.data[i+2]=240;}
  }
  normal.ctx.putImageData(normals,0,0);
  function texture(canvas,color=false){const t=new THREE.CanvasTexture(canvas);if(color)t.colorSpace=THREE.SRGBColorSpace;t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=8;return t;}
  const normalMap=texture(normal.canvas);
  return new THREE.MeshPhysicalMaterial({map:texture(albedo.canvas,true),normalMap,normalScale:new THREE.Vector2(config.normal_strength,config.normal_strength),roughnessMap:texture(roughness.canvas),roughness:1,metalness:0,ior:spec.surface_finish?.ior??1.5,iridescence:spec.surface_finish?.iridescence??0,iridescenceIOR:spec.surface_finish?.iridescence_ior??1.3,iridescenceThicknessRange:spec.surface_finish?.iridescence_thickness_nm??[100,400],clearcoat:config.clearcoat,clearcoatRoughness:config.clearcoat_roughness,clearcoatNormalMap:normalMap,clearcoatNormalScale:new THREE.Vector2(.35,.35),envMapIntensity:.65,clippingPlanes:[clip],side:THREE.FrontSide});
 }

 const materials={green:material(spec.green),white:material(spec.white)};
 for(const band of data.solids)for(const ring of band.rings){
  const p=ring.points_mm;
  for(let i=0;i<p.length-1;i++){
   const a=p[i],b=p[i+1];let start,end,normal,kind='white';
   const [x0,y0,x1,y1]=bounds;
   if(Math.abs(a[0]-b[0])<.001&&(Math.abs(a[0]-x0)<.01||Math.abs(a[0]-x1)<.01)){
    const low=Math.max(y0,Math.min(a[1],b[1])),high=Math.min(y1,Math.max(a[1],b[1]));if(high<=low)continue;
    const east=Math.abs(a[0]-x1)<.01;normal=[east?-1:1,0];start=[a[0],low];end=[a[0],high];
   }else if(Math.abs(a[1]-b[1])<.001&&(Math.abs(a[1]-y0)<.01||Math.abs(a[1]-y1)<.01)){
    const low=Math.max(x0,Math.min(a[0],b[0])),high=Math.min(x1,Math.max(a[0],b[0]));if(high<=low)continue;
    normal=[0,Math.abs(a[1]-y0)<.01?1:-1];start=[low,a[1]];end=[high,a[1]];
   }else continue;
   const segments=[];
   const green=spec.green_face,vertical=normal[0]!==0;
   if(vertical&&Math.abs(start[0]-green.coordinate_mm)<.01){
    const cuts=[start[1],...green.along_y_mm.filter(y=>y>start[1]&&y<end[1]),end[1]];
    for(let j=0;j<cuts.length-1;j++){
     const mid=(cuts[j]+cuts[j+1])/2;
     segments.push({start:[start[0],cuts[j]],end:[end[0],cuts[j+1]],kind:mid>=green.along_y_mm[0]&&mid<=green.along_y_mm[1]?'green':'white'});
    }
   }else segments.push({start,end,kind:'white'});
   for(const segment of segments){
   const z0=band.bottom_mm,z1=band.top_mm,config=spec[segment.kind],along=normal[0]!==0?1:0;
   const coords=[[...segment.start,z0],[...segment.end,z0],[...segment.end,z1],[...segment.start,z1]];
   const positions=coords.flatMap(([x,y,z])=>[(x+normal[0]*2)/1000-6.4,z/1000,(y+normal[1]*2)/1000-3.465]);
   const uv=coords.flatMap(q=>[q[along]/(config.tile_mm[0]*4),q[2]/(config.tile_mm[1]*4)]);
   const geometry=new THREE.BufferGeometry();geometry.setAttribute('position',new THREE.Float32BufferAttribute(positions,3));geometry.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
   const v1=new THREE.Vector3().fromArray(positions,3).sub(new THREE.Vector3().fromArray(positions,0));
   const v2=new THREE.Vector3().fromArray(positions,6).sub(new THREE.Vector3().fromArray(positions,0));
   const n=v1.cross(v2);geometry.setIndex(n.x*normal[0]+n.z*normal[1]>0?[0,1,2,0,2,3]:[0,2,1,0,3,2]);geometry.computeVertexNormals();
   const face=new THREE.Mesh(geometry,materials[segment.kind]);face.name='ROOM02_'+segment.kind+'_'+z0;face.receiveShadow=true;root.add(face);
   }
  }
 }
 return root;
}
