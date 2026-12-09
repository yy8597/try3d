import * as THREE from 'three';

// One interface builds the requested white props, independently of wall geometry.
// Coordinates are plan X/Y millimetres, with height Z. Scene units are metres/Y-up.
export function createFixtures(layout){
 const root=new THREE.Group();root.name='white_fixtures_provisional';
 const white=new THREE.MeshStandardMaterial({color:0xf7f7f5,roughness:.8});
 const glass=new THREE.MeshPhysicalMaterial({color:0xe8f4f6,roughness:.08,metalness:0,transmission:.9,thickness:.006,ior:1.5,transparent:true,opacity:.55,depthWrite:false});
 const inset=new THREE.MeshStandardMaterial({color:0xdfe3e5,roughness:.9});
 const p=(x,y,z)=>new THREE.Vector3(x/1000-6.4,z/1000,y/1000-3.465);
 function add(group,geometry,x,y,z,material=white){const m=new THREE.Mesh(geometry,material);m.position.copy(p(x,y,z));m.castShadow=true;m.receiveShadow=true;group.add(m);return m;}
 function box(group,bottom,top,z0,z1,material=white){const [x0,y0]=bottom,[x1,y1]=top;return add(group,new THREE.BoxGeometry((x1-x0)/1000,(z1-z0)/1000,(y1-y0)/1000),(x0+x1)/2,(y0+y1)/2,(z0+z1)/2,material);}
 function slab(group,outline,z0,z1,holes=[]){const points=outline.map(([x,y])=>new THREE.Vector2(x/1000,-y/1000));const shape=new THREE.Shape(points);for(const [a,b,c,d] of holes)shape.holes.push(new THREE.Path([[a,b],[c,b],[c,d],[a,d]].map(([x,y])=>new THREE.Vector2(x/1000,-y/1000))));const geometry=new THREE.ExtrudeGeometry(shape,{depth:(z1-z0)/1000,bevelEnabled:false});geometry.rotateX(-Math.PI/2);geometry.translate(-6.4,z0/1000,-3.465);const mesh=new THREE.Mesh(geometry,white);mesh.castShadow=true;mesh.receiveShadow=true;group.add(mesh);return mesh;}
 for(const item of layout.items){
  const group=new THREE.Group();group.name=item.id+'_'+item.name;group.userData={fixture_id:item.id,status:item.status};root.add(group);
  const [a,b,c,d]=item.box_mm,cx=(a+c)/2,cy=(b+d)/2,h=item.height_mm;
  if(item.kind==='counter'){
   box(group,[a+18,b+18],[c-18,d-18],70,h-item.thickness_mm);
   box(group,[a,b],[c,d],h-item.thickness_mm,h);
   box(group,[a-3,cy-4],[a+4,cy+4],100,h-70,inset);
  }else if(item.kind==='kitchen_counter'){
   const hole=item.sink_cutout_mm;
   // Hollow sink cabinet: side supports do not fill the basin volume.
   box(group,[a+18,b+18],[hole[0]-20,4210-18],80,h-40);
   box(group,[hole[2]+20,b+18],[c-18,4210-18],80,h-40);
   box(group,[11920+18,4210],[c-18,d-18],80,h-40);
   box(group,[hole[0]-20,4150],[hole[2]+20,4190],80,h-40);
   slab(group,item.polygon_mm,h-item.thickness_mm,h,[hole]).userData.surface='countertop';
  }else if(item.kind==='sink'){
   const base=h-item.basin_depth_mm,t=18;
   box(group,[a,b],[c,d],base,base+t,inset);
   for(const rect of [[a,b,a+t,d],[c-t,b,c,d],[a,b,c,b+t],[a,d-t,c,d]])box(group,rect.slice(0,2),rect.slice(2),base,h);
   slab(group,[[a-15,b-15],[c+15,b-15],[c+15,d+15],[a-15,d+15]],h,h+8,[[a+t,b+t,c-t,d-t]]);
   const curve=new THREE.CatmullRomCurve3([p(cx,b-45,h),p(cx,b-45,item.tap_height_mm-70),p(cx,b+10,item.tap_height_mm),p(cx,b+100,item.tap_height_mm-20),p(cx,b+100,item.tap_height_mm-80)]);
   const faucet=new THREE.Mesh(new THREE.TubeGeometry(curve,28,.012,10,false),white);faucet.castShadow=true;group.add(faucet);
  }else if(item.kind==='hob'){
   const burnerX=item.burner_center_x_mm??cx;
   box(group,[a,b],[c,d],item.bottom_mm,h);
   for(const y of [b+210,d-210]){
    const ring=add(group,new THREE.TorusGeometry(.115,.012,8,32),burnerX,y,h+8);ring.rotation.x=-Math.PI/2;
    add(group,new THREE.CylinderGeometry(.052,.052,.016,24),burnerX,y,h+8);
    box(group,[burnerX-145,y-8],[burnerX+145,y+8],h+8,h+20);
    box(group,[burnerX-8,y-145],[burnerX+8,y+145],h+8,h+20);
   }
  }else if(item.kind==='hood'){
   box(group,[a,b],[c,d],item.bottom_mm,item.bottom_mm+120);
   box(group,[c-300,cy-180],[c-15,cy+180],item.bottom_mm+120,h);
   for(let i=0;i<5;i++)box(group,[a+100+i*65,b+100],[a+115+i*65,d-100],item.bottom_mm-3,item.bottom_mm,inset);
  }else if(item.kind==='water_heater'){
   // Shared massing for white and detailed views; product and routing provisional.
   box(group,[a,b],[c,d-8],item.bottom_mm,h);
   box(group,[a+10,d-8],[c-10,d],item.bottom_mm+12,h-12);
   box(group,[cx-48,d],[cx+48,d+3],item.bottom_mm+130,item.bottom_mm+165,inset);
   for(const x of [cx-65,cx+65]){
    const knob=add(group,new THREE.CylinderGeometry(.016,.016,.012,20),x,d+6,item.bottom_mm+85);knob.rotation.x=Math.PI/2;
    add(group,new THREE.CylinderGeometry(.009,.009,.12,12),x,b+100,item.bottom_mm-60);
   }
  }else if(item.kind==='fridge'){
   box(group,[a,b],[c,d-20],30,h);
   box(group,[a+5,d-20],[c-5,d],45,600);
   box(group,[a+5,d-20],[c-5,d],615,h-10);
   box(group,[a+35,d],[a+55,d+25],710,1120);
   box(group,[a+35,d],[a+55,d+25],200,420);
  }else if(item.kind==='sliding_door'){
   box(group,[a,b],[c,d],h-45,h);box(group,[a,b],[c,d],0,12,inset);
   // Three framed glass leaves stack at the jamb adjacent to F07 (fridge).
   // Sliding stack is a provisional preview of the requested three-panel door.
   const count=item.panel_count,length=(d-b)/count+20,frame=22;
   for(let k=0;k<count;k++){
    const x=a+5+k*28,y=b+12+k*12,z0=25,z1=h-50;
    for(const rect of [[x,y,x+16,y+frame],[x,y+length-frame,x+16,y+length]])box(group,rect.slice(0,2),rect.slice(2),z0,z1);
    box(group,[x,y+frame],[x+16,y+length-frame],z0,z0+frame);
    box(group,[x,y+frame],[x+16,y+length-frame],z1-frame,z1);
    const pane=box(group,[x+5,y+frame],[x+11,y+length-frame],z0+frame,z1-frame,glass);
    // Standard shadow maps treat glass as opaque; omit pane shadow, retain frame shadows.
    pane.castShadow=false;
    box(group,[x+16,y+length-65],[x+25,y+length-45],850,1200);
   }
  }else if(item.kind==='toilet'){
   box(group,[c-150,b+25],[c,d-25],50,h);
   box(group,[c-160,b+15],[c+5,d-15],h-25,h);
   const pedestal=add(group,new THREE.CylinderGeometry(.13,.11,.30,32),cx-40,cy,180);pedestal.scale.x=1.4;
   const bowl=add(group,new THREE.SphereGeometry(1,32,20),cx-45,cy,335);bowl.scale.set(.27,.13,.185);
   const seat=add(group,new THREE.TorusGeometry(.147,.025,12,48),cx-75,cy,440);seat.rotation.x=-Math.PI/2;seat.scale.x=1.55;
   const recess=add(group,new THREE.CircleGeometry(.123,40),cx-75,cy,434,inset);recess.rotation.x=-Math.PI/2;recess.scale.x=1.55;
  }
  group.traverse(node=>{if(node.isMesh&&!node.name)node.name=group.name+'_'+group.children.indexOf(node);});
 }
 return root;
}
