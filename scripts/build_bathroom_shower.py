"""Bathroom-local preview props; no structural geometry or floor-area edits."""
import bpy,math
from mathutils import Vector

def build_shower(cube,material,spec):
 def bar(name,a,b,r):
  a,b=Vector(a),Vector(b);delta=b-a
  bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=r,depth=delta.length,location=(a+b)/2)
  ob=bpy.context.object;ob.name='Shower '+name;ob.rotation_euler=delta.to_track_quat('Z','Y').to_euler();ob.data.materials.append(material)
  for face in ob.data.polygons:face.use_smooth=True
  return ob
 x,y=spec['shower_wall_position'];h=spec['mixer_height_m'];top=spec['riser_top_m']
 bar('riser',(x,y,h),(x,y,top),.012)
 bar('mixer',(x-.025,y-.13,h),(x-.025,y+.13,h),.022)
 for q in [y-.115,y+.115]:bar('wall mount',(x,q,h),(1.709,q,h),.025)
 bar('rain arm',(x,y,top),(x-.30,y,top),.013)
 bar('rain head',(x-.30,y,spec['rain_head_height_m']-.025),(x-.30,y,spec['rain_head_height_m']),spec['rain_head_diameter_m']/2)
 bar('handset',(x-.055,y-.13,1.4),(x-.10,y-.13,1.61),.018)
 bar('handset head',(x-.10,y-.13,1.59),(x-.12,y-.13,1.64),.04)
 # Flexible hanging hose, formed as a smooth tube rather than a rigid block.
 points=[(x-.04-.10*math.sin(math.pi*t),y-.13,h-.48*math.sin(math.pi*t)+.35*t) for t in [i/32 for i in range(33)]]
 curve=bpy.data.curves.new('Shower hose','CURVE');curve.dimensions='3D';curve.bevel_depth=.008;curve.bevel_resolution=3
 spline=curve.splines.new('POLY');spline.points.add(len(points)-1)
 for point,co in zip(spline.points,points):point.co=(*co,1)
 ob=bpy.data.objects.new('Shower hose',curve);bpy.context.scene.collection.objects.link(ob);ob.data.materials.append(material)
 bpy.context.view_layer.objects.active=ob;ob.select_set(True);bpy.ops.object.convert(target='MESH');ob.select_set(False)
 boundary=spec['curb_boundary_y_m'];w=spec['curb_width_m']
 cube('Shower water curb',(.01,boundary-w/2,0),(1.71,boundary+w/2,spec['curb_height_m']),material,.004)
 rod=spec['curtain_rod_height_m'];bar('curtain rod',(.02,boundary,rod),(1.70,boundary,rod),.012)
 # The gathered curtain sits at the toilet-wall end, leaving the shower visible.
 left,right=spec['curtain_gather_x_m'];bottom,top=spec['curtain_bottom_m'],spec['curtain_top_m']
 vertices=[];faces=[];cols,rows=96,16
 for j in range(rows+1):
  v=j/rows
  for i in range(cols+1):
   t=i/cols;xx=left+(right-left)*t
   yy=boundary-.025-.035*math.sin(t*math.pi*14)-.012*(1-v)*math.sin(t*math.pi*3)
   vertices.append((xx,yy,bottom+(top-bottom)*v))
 for j in range(rows):
  for i in range(cols):
   k=j*(cols+1)+i;faces.append((k,k+1,k+cols+2,k+cols+1))
 mesh=bpy.data.meshes.new('Shower curtain folds');mesh.from_pydata(vertices,[],faces);mesh.update()
 ob=bpy.data.objects.new('Shower curtain gathered toilet side',mesh);bpy.context.scene.collection.objects.link(ob)
 fabric=material.copy();fabric.name='White curtain preview';fabric.node_tree.nodes.get('Principled BSDF').inputs['Roughness'].default_value=.85;fabric.node_tree.nodes.get('Principled BSDF').inputs['Coat Weight'].default_value=0;fabric.use_backface_culling=False;ob.data.materials.append(fabric)
 for face in mesh.polygons:face.use_smooth=True
 mod=ob.modifiers.new('Curtain thickness','SOLIDIFY');mod.thickness=.0015
 for i in range(8):
  xx=left+(right-left)*(i+.5)/8
  bpy.ops.mesh.primitive_torus_add(major_radius=.023,minor_radius=.004,major_segments=16,minor_segments=8,location=(xx,boundary,rod-.013),rotation=(0,math.pi/2,0))
  ob=bpy.context.object;ob.name='Shower curtain ring';ob.data.materials.append(material)
