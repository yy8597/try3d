import {DataTexture,RGBAFormat,HalfFloatType,DataUtils,LinearFilter,LinearMipmapLinearFilter} from 'three/webgpu';
const cache=new WeakMap();
// Height-image gradients -> tangent-space coat normals. Pixel Y runs downward.
export function heightNormalData(pixels,width,height,strengthU,strengthV){
 const data=new Float32Array(width*height*4);
 const value=(x,y)=>pixels[((y+height)%height*width+(x+width)%width)*4]/255;
 for(let y=0;y<height;y++)for(let x=0;x<width;x++){
  const dx=(value(x+1,y)-value(x-1,y))*.5*width*strengthU;
  const dy=(value(x,y+1)-value(x,y-1))*.5*height*strengthV;
  const length=Math.hypot(dx,dy,1),i=(y*width+x)*4;
  data[i]=-.5*dx/length+.5;data[i+1]=.5*dy/length+.5;
  data[i+2]=.5/length+.5;data[i+3]=1;
 }
 return data;
}
export function coatNormalFromHeight(heightMap,spec,kind,heightScale){
 const vertical=spec.surface_finish.coat_vertical_slope_multiplier??1;
 const key=[kind,heightScale,vertical,...spec[kind].tile_mm].join(':');
 let entries=cache.get(heightMap);if(!entries){entries=new Map();cache.set(heightMap,entries);}
 if(entries.has(key))return entries.get(key);
 const image=heightMap.image;let pixels=image.data;
 if(!pixels){const canvas=document.createElement('canvas');canvas.width=image.width;canvas.height=image.height;const context=canvas.getContext('2d');context.drawImage(image,0,0);pixels=context.getImageData(0,0,image.width,image.height).data;}
 // GLB face UV spans verify nominal 1/4-square cube islands. Vertical
 // slope has an explicit artistic gain, independent of physical height.
 // Physical face dimensions keep large white tiles from inheriting green-tile slope.
 const [widthMm,heightMm]=spec[kind].tile_mm;
 const data=heightNormalData(pixels,image.width,image.height,heightScale*.25/(widthMm/1000),heightScale*.25*vertical/(heightMm/1000));
 const texture=new DataTexture(Uint16Array.from(data,v=>DataUtils.toHalfFloat(v)),image.width,image.height,RGBAFormat,HalfFloatType);
 texture.minFilter=LinearMipmapLinearFilter;texture.magFilter=LinearFilter;
 texture.flipY=heightMap.flipY;texture.generateMipmaps=true;texture.needsUpdate=true;
 entries.set(key,texture);return texture;
}
