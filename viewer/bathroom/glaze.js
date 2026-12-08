import {coatNormalFromHeight} from './glaze-normal.js';
// Apply the same finish to independent realtime/path-tracing material instances.
// Tile colours and per-piece tone variants stay intact; grout/props are excluded.
export function applyTileGlaze(material,spec,heightMaps,source){
 const kind=material.name.startsWith('Sage glaze')?'green':material.name.startsWith('White glazed')?'white':null;
 if(!kind)return false;
 const finish=spec.surface_finish,profile=spec[kind];
 material.roughness=profile.roughness;
 material.clearcoat=profile.clearcoat;
 material.clearcoatRoughness=profile.clearcoat_roughness;
 material.metalness=finish.metalness;material.ior=finish.ior;
 material.iridescence=finish.iridescence;
 material.iridescenceIOR=finish.iridescence_ior;
 [material.iridescenceThicknessMinimum,material.iridescenceThicknessMaximum]=finish.iridescence_thickness_nm;
 material.bumpMap=heightMaps[kind==='green'?0:1];
 material.bumpScale=source.height_maps[kind].bump_scale_m*(finish.relief_multiplier_by_kind?.[kind]??finish.bump_scale_multiplier);
 material.clearcoatNormalMap=coatNormalFromHeight(material.bumpMap,spec,kind,material.bumpScale);
 material.clearcoatNormalScale.setScalar(1);
 material.userData.surfaceFinish=finish.name_zh;
 material.needsUpdate=true;
 return true;
}
