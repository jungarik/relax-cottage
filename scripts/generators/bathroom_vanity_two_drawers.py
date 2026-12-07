
# Resolve the project root and expose the four script packages to local imports.
from pathlib import Path as _KitchenPath
import sys as _KitchenSys
_KITCHEN_FILE = globals().get("__file__")
_KITCHEN_SEARCH = _KitchenPath(_KITCHEN_FILE).resolve().parents if _KITCHEN_FILE else (_KitchenPath.cwd(), *_KitchenPath.cwd().parents)
_KITCHEN_PROJECT_ROOT = next(p for p in _KITCHEN_SEARCH if (p / "models").is_dir() and (p / "scripts").is_dir())
if str(_KITCHEN_PROJECT_ROOT) not in _KitchenSys.path:
    _KitchenSys.path.insert(0, str(_KITCHEN_PROJECT_ROOT))
from scripts._bootstrap import configure_import_paths as _configure_kitchen_imports
_configure_kitchen_imports(_KITCHEN_PROJECT_ROOT)

import bpy,pathlib,sys,re,numpy as np,ifcopenshell
from mathutils import Vector
from ifcopenshell.api import root,geometry,pset,aggregate
from ifcopenshell.util.representation import get_context
from ifcopenshell.util.element import get_psets
p=_KITCHEN_PROJECT_ROOT;sys.path.insert(0,str(p/'scripts'))
from room_coordination import bathroom_offset
path=p/'models/house.ifc';m=ifcopenshell.open(str(path))
room=next(e for e in m.by_type('IfcSpace') if e.Name=='Bathroom')
frame=Vector(bathroom_offset(room))
vanity=m.by_guid('3ZEjlYKCzBQeEyz$9WFvxa')
body=get_context(m,'Model','Body','MODEL_VIEW')
def edit(e,key,values):
 old=get_psets(e).get(key)
 ps=m.by_id(old['id']) if old else pset.add_pset(m,product=e,name=key)
 pset.edit_pset(m,pset=ps,properties=values)
vanity.Name='Bathroom vanity - 800 mm two drawers'
edit(vanity,'Bathroom_VanityLayout',{'DrawerCount':2,'UpperFrontHeightMm':353.5,'LowerFrontHeightMm':353.5,
 'FrontJointMm':3,'ProposedTopFrontHeightMm':None,'TopFrontHeightMm':353.5,'LowerFronts':None,
 'CarcassBottomAboveFinishedFloorMm':100,'TopDrawerTrapCutout':'Internal box and drain clearance pending'})
objects=bpy.data.objects
for label,seed,za,zb in (('lower','bottom',.225,.5785),('upper','top shallow',.5815,.935)):
 name='Bathroom vanity '+label+' drawer'
 item=next((e for e in m.by_type('IfcFurniture') if e.Name==name),None)
 if item is None:item=root.create_entity(m,ifc_class='IfcFurniture',name=name)
 aggregate.assign_object(m,products=[item],relating_object=vanity)
 for o in list(objects):
  if o.get('SceneViewSource') or not o.name.startswith('Vanity drawer · '+seed):continue
  coords=[o.matrix_world@v.co for v in o.data.vertices]
  lo=min(v.z for v in coords);hi=max(v.z for v in coords)
  # Historical project-frame previews use project Z; authoring sources use the rough-screed frame.
  adjustment=frame.z if min(v.x for v in coords)<-1 else 0
  inv=o.matrix_world.inverted()
  mesh=o.data.copy()
  for vert,pt in zip(mesh.vertices,coords):
   pt.z=za+adjustment+(pt.z-lo)/(hi-lo)*(zb-za)
   vert.co=inv@pt
  mesh.update();o.data=mesh;o['IFC GlobalId']=item.GlobalId
  for cp in objects:
   if cp.get('SceneViewSource')==o.name:
    cp.data=mesh;cp['IFC GlobalId']=item.GlobalId;cp.hide_render=False;cp.hide_viewport=False
  if o.name=='Vanity drawer · '+seed:
   loc=np.eye(4)
   origin=Vector((.926,1.527,za))+frame
   loc[:3,3]=origin
   geometry.edit_object_placement(m,product=item,matrix=loc,is_si=True)
   for rep in list(item.Representation.Representations) if item.Representation else []:
    geometry.unassign_representation(m,product=item,representation=rep);geometry.remove_representation(m,representation=rep)
   pts=[tuple(o.matrix_world@v.co+frame-origin) for v in mesh.vertices]
   rep=geometry.add_mesh_representation(m,context=body,vertices=[pts],faces=[[list(f.vertices) for f in mesh.polygons]])
   geometry.assign_representation(m,product=item,representation=rep)
 edit(item,'Bathroom_VanityDrawer',{'FrontHeightMm':353.5,'VisibleGapMm':3,'Representation':'Front envelope; internal hardware pending'})
for o in objects:
 if o.get('SceneViewSource',o.name).startswith('Vanity drawer · middle'):
  o.hide_viewport=True;o.hide_render=True
out=m.by_guid('1iNYBsn1H1FhmdNXHhOUoR')
ps=get_psets(out)['CountertopSocketWaste']
assert ps['AxisAboveFinishedFloorMm']==530,ps
edit(out,'Bathroom_WallWasteOutletDesign',{'AxisAboveFinishedFloorMm':530,'HeightStatus':'User-confirmed from Geberit drawing'})
sources={o.name:o for o in bpy.data.collections['Countertop waste - shared socket assembly'].objects}
for o in objects:
 n=o.get('SceneViewSource','')
 if n in sources:
  src=sources[n]
  o.data=src.data
  for k in o.constraints:
   if k.type=='COPY_TRANSFORMS':k.target=src
tmp=path.with_suffix('.ifc.tmp');m.write(str(tmp));tmp.replace(path)
import house_scene_views,house_material_presentation
bpy.context.window.scene=bpy.data.scenes['01 House - schematic']
house_scene_views.add_schematic_outlines(p)
house_material_presentation.apply(p)
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath)
print('Verified 530 mm outlet and restored linked views')
