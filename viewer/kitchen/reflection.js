// Initial and subsequent captures must see the same daylight card and complete
// envelope. Never feed the probe its previous reflection while refreshing it.
export function captureRoomReflection({probe,renderer,scene,materials,card,clipGroup}){
 const cardVisible=card.visible,planes=clipGroup?.clippingPlanes;
 const environments=new Map([...materials].map(m=>[m,m.envMap]));
 card.visible=true;
 if(clipGroup)clipGroup.clippingPlanes=[];
 for(const material of materials){material.envMap=null;material.needsUpdate=true;}
 try{probe.update(renderer,scene);}finally{
  card.visible=cardVisible;
  if(clipGroup)clipGroup.clippingPlanes=planes;
  for(const [material,envMap] of environments){material.envMap=envMap;material.needsUpdate=true;}
 }
}
