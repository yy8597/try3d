import {DataTexture,RGBAFormat,UnsignedByteType,RepeatWrapping,SRGBColorSpace,BufferAttribute,Vector3,Color,LinearFilter,LinearMipmapLinearFilter} from 'three/webgpu';

// One deterministic material definition for realtime and progressive scenes.
// Generated locally: no texture fetch, external source, lightmap or offline bake.
export function applyBathroomSurfaces(model,spec){
 if(!spec)return;
 const s=spec.floor,n=s.texture_size,colour=new Uint8Array(n*n*4),height=new Uint8Array(n*n*4);
 const base=new Color(s.base_colour).convertLinearToSRGB();
 const joint=new Color(s.decorative_joint_colour||s.joint_colour).convertLinearToSRGB();
 const hash=(x,y)=>{let h=Math.imul(x+Math.imul(y,374761393)+s.texture_seed,668265263);h=Math.imul(h^(h>>>13),1274126177);return ((h^(h>>>16))>>>0)/4294967295;};
 function noise(x,y,period){
  const ix=Math.floor(x),iy=Math.floor(y),sx=x-ix,sy=y-iy,u=sx*sx*(3-2*sx),v=sy*sy*(3-2*sy);
  const h=(a,b)=>hash((a+period)%period,(b+period)%period);
  return (h(ix,iy)*(1-u)+h(ix+1,iy)*u)*(1-v)+(h(ix,iy+1)*(1-u)+h(ix+1,iy+1)*u)*v;
 }
 for(let y=0;y<n;y++)for(let x=0;x<n;x++){
  const broad=noise(x/n*4,y/n*4,4)-.5,grain=noise(x/n*36,y/n*36,36)-.5;
  const fine=hash(x,y)-.5,pore=Math.max(0,noise(x/n*80,y/n*80,80)-.72);
  const shade=1+broad*.10+grain*.045+fine*.016-pore*.23,k=(y*n+x)*4;
  colour[k]=Math.min(255,base.r*255*shade);colour[k+1]=Math.min(255,base.g*255*shade);colour[k+2]=Math.min(255,base.b*255*shade);colour[k+3]=255;
  const h=128+grain*28+fine*12-pore*150;height[k]=height[k+1]=height[k+2]=h;height[k+3]=255;
  if(s.decorative_grid_mm){
   // Printed/pressed divisions on one large tile, not separate 150mm slabs.
   // Pixel coverage antialiases narrow shallow seams without a deep channel.
   const distance=(pixel,axis)=>{
    const mm=(pixel+.5)/n*s.tile_mm[axis],p=s.decorative_grid_mm;
    return Math.min(mm%p,p-mm%p);
   };
   const d=Math.min(distance(x,0),distance(y,1)),pixelMm=Math.max(...s.tile_mm)/n;
   const coverage=Math.max(0,Math.min(1,(s.decorative_joint_mm/2+pixelMm/2-d)/pixelMm));
   for(let c=0;c<3;c++)colour[k+c]=colour[k+c]*(1-coverage)+[joint.r,joint.g,joint.b][c]*255*coverage;
   height[k]=height[k+1]=height[k+2]=h*(1-coverage)+50*coverage;
  }
 }
 const texture=bytes=>{const t=new DataTexture(bytes,n,n,RGBAFormat,UnsignedByteType);t.wrapS=t.wrapT=RepeatWrapping;t.magFilter=LinearFilter;t.minFilter=LinearMipmapLinearFilter;t.generateMipmaps=true;t.needsUpdate=true;return t;};
 const map=texture(colour),bump=texture(height);map.colorSpace=SRGBColorSpace;
 model.updateMatrixWorld(true);
 model.traverse(mesh=>{
  if(!mesh.isMesh||!/^Limestone[ _]floor[ _]tile/.test(mesh.name))return;
  const geometry=mesh.geometry.clone(),p=geometry.attributes.position,uv=new Float32Array(p.count*2);
  for(let i=0;i<p.count;i++){
   const world=new Vector3().fromBufferAttribute(p,i).applyMatrix4(mesh.matrixWorld);
   uv[i*2]=world.x/(s.tile_mm[0]/1000);uv[i*2+1]=-world.z/(s.tile_mm[1]/1000);
  }
  geometry.setAttribute('uv',new BufferAttribute(uv,2));mesh.geometry=geometry;
  const mat=mesh.material;mat.color.set(0xffffff);mat.map=map;mat.bumpMap=bump;mat.bumpScale=s.bump_scale_m;
  mat.roughness=s.roughness;mat.metalness=0;mat.clearcoat=0;mat.needsUpdate=true;
 });
}
