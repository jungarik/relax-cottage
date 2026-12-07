"""Bathroom tile layout coordinated to the saved finish and substrate geometry."""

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

from pathlib import Path
from math import ceil
from uuid import NAMESPACE_URL, uuid5
import bpy
import bmesh
import ifcopenshell
from ifcopenshell.api import geometry, pset, root, spatial
from ifcopenshell.util.element import get_psets
from ifcopenshell.util.representation import get_context
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon, MultiPoint, box
from shapely.ops import unary_union
from mathutils import Matrix
from room_coordination import bathroom_offset

JOINT = .003
FLOOR_TILE_THICKNESS = .008
WALL_TILE_THICKNESS = .008
WALL_B_ADHESIVE_PLASTER_THICKNESS = .012
WALL_B_300_FINISH_BUILDUP = WALL_TILE_THICKNESS + WALL_B_ADHESIVE_PLASTER_THICKNESS
ROUGH_WALL_FACE_TO_TILE_FACE = .025  # 600x600 wall tile only
WALL_TILE_BACKSET = ROUGH_WALL_FACE_TO_TILE_FACE - WALL_TILE_THICKNESS
WALL_B_300_TILE_BACKSET = WALL_B_300_FINISH_BUILDUP - WALL_TILE_THICKNESS
THICKNESS = .001  # Preview skin for non-tile backing geometry.


def points(obj):
    return [tuple(round(x, 6) for x in obj.matrix_world @ v.co)
            for v in obj.data.vertices]


def bounds(obj):
    coords = list(zip(*points(obj)))
    return tuple(min(v) for v in coords), tuple(max(v) for v in coords)


def surface(obj, axes):
    pts = points(obj)
    return Polygon([tuple(pts[i][a] for a in axes) for i in obj.data.polygons[0].vertices])


def polygons(shape):
    if shape.geom_type == 'Polygon':
        if shape.area > 1e-8:
            yield shape
    elif hasattr(shape, 'geoms'):
        for part in shape.geoms:
            yield from polygons(part)


def material(name, path, colour):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*colour, 1)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    tex = next((n for n in nodes if n.type == 'TEX_IMAGE'), None)
    if tex is None:
        tex = nodes.new('ShaderNodeTexImage')
    if tex.image is None:
        tex.image = bpy.data.images.load(str(path), check_existing=True)
        tex.image.pack()
    shader = next(n for n in nodes if n.type == 'BSDF_PRINCIPLED')
    shader.inputs['Roughness'].default_value = .62
    if name.startswith('Tile · Foggy'):
        grade = next((n for n in nodes if n.type == 'HUE_SAT'), None)
        if grade is None:
            grade = nodes.new('ShaderNodeHueSaturation')
            grade.label = 'Darker neutral grey Foggy'
        grade.inputs['Saturation'].default_value = .24
        grade.inputs['Value'].default_value = .513
        mat.node_tree.links.new(tex.outputs['Color'], grade.inputs['Color'])
        mat.node_tree.links.new(grade.outputs['Color'], shader.inputs['Base Color'])
    else:
        mat.node_tree.links.new(tex.outputs['Color'], shader.inputs['Base Color'])
    nodes.active = tex
    return mat


def solid_mesh(name, poly, mapper, datum, nominal, foggy, thickness=THICKNESS):
    verts, faces, coords, index = [], [], [], {}

    def vertex(u, v, depth):
        key = (round(u, 9), round(v, 9), depth)
        if key not in index:
            index[key] = len(verts)
            verts.append(mapper(u, v, depth))
            uv = ((u-datum[0])/nominal, (v-datum[1])/nominal)
            # Sample the unmarked central swatch of the supplied Foggy photo.
            coords.append(tuple(.25+.50*x for x in uv) if foggy else uv)
        return index[key]

    for triangle in constrained_delaunay_triangles(poly).geoms:
        xy = list(triangle.exterior.coords)[:-1]
        faces.append([vertex(*p, thickness) for p in xy])
        faces.append([vertex(*p, 0) for p in reversed(xy)])
    for ring in (poly.exterior, *poly.interiors):
        xy = list(ring.coords)
        for a, b in zip(xy, xy[1:]):
            faces.append([vertex(*a, 0), vertex(*b, 0), vertex(*b, thickness), vertex(*a, thickness)])

    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    editable = bmesh.new()
    editable.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(editable, faces=list(editable.faces))
    editable.to_mesh(mesh)
    editable.free()
    mesh.update()
    uv = mesh.uv_layers.new(name='Tile photo')
    for loop in mesh.loops:
        uv.data[loop.index].uv = coords[loop.vertex_index]
    return mesh


def build(project, foggy_path, shower_path):
    project = Path(project)
    ifc = project/'models/house.ifc'
    model = ifcopenshell.open(str(ifc))
    room = next(product for product in model.by_type('IfcSpace') if product.Name == 'Bathroom')
    transform = bathroom_offset(room)
    body = get_context(model, 'Model', 'Body', 'MODEL_VIEW')
    assert body is not None
    source = bpy.data.collections['SOURCE | Bathroom - finish design']
    proposed = bpy.data.collections['Bathroom finished interior - proposal']
    furniture = bpy.data.scenes['02 House - furniture']
    target = bpy.data.collections['VIEW | furniture | Bathroom | Structure']
    frame = bpy.data.objects['VIEW frame | furniture | Bathroom']
    obj = bpy.data.objects
    foggy = material('Tile · Foggy grey 600 × 600', foggy_path, (.378,.378,.378))
    motif = material('Tile · shower pattern 300 × 300', shower_path, (.52,.53,.54))
    floor_z = bounds(obj['Floor tile 600 nominal'])[1][2]
    back = bounds(obj['Wall B grout'])[1][1]
    partition = obj['Finished shower partition']
    pl, ph = bounds(partition)
    wet_x = ph[0]
    right_x = bounds(obj['Finished kitchen-side wall'])[1][0]
    curb_blocks = [obj[name] for name in ('AAC C01-1','AAC C01-2')]
    curb_extent = [bounds(block) for block in curb_blocks]
    curb_x = min(a[0] for a,b in curb_extent)
    curb_end = max(b[0] for a,b in curb_extent)
    curb_front = min(a[1] for a,b in curb_extent)
    wet_y = max(b[1] for a,b in curb_extent)
    curb_top = max(b[2] for a,b in curb_extent)
    assert abs(curb_x-wet_x-.002)<1e-6 and abs(curb_end-right_x)<1e-6
    wet = box(wet_x, wet_y, right_x, back)
    drain_front, drain_end = bounds(obj['FALA · channel front'])
    drain = box(drain_front[0], drain_front[1], drain_end[0],
                bounds(obj['FALA · channel rear'])[1][1])
    assert wet.contains(drain)
    clip_height = box(-10, floor_z, 10, 10)
    hide = {o.name for o in proposed.objects if o.name.startswith('Wall B tile ')}
    hide.add('Finished shower curb')
    entries = []
    grout_faces = []

    def tile_grid(zone, shape, mapper, nominal=.6, anchor=None, camera=True):
        joint = JOINT
        min_u, min_v, max_u, max_v = shape.bounds
        u, v = anchor or (min_u, min_v)
        assert u <= min_u+1e-6 and v <= min_v+1e-6
        for row in range(ceil((max_v-v)/nominal)):
            for col in range(ceil((max_u-u)/nominal)):
                a, b = u+col*nominal, v+row*nominal
                j_left = JOINT if col == 0 else joint
                cell = box(a+j_left/2, b+joint/2, a+nominal-joint/2, b+nominal-joint/2)
                for index, piece in enumerate(polygons(shape.intersection(cell))):
                    entries.append((f'{zone} {row+1:02d}-{col+1:02d}.{index+1}',
                                    piece, mapper, (a,b), nominal, camera))

    dry = set()
    for old in proposed.objects:
        if not old.name.startswith('Floor tile 600 nominal'):
            continue
        lo, hi = bounds(old)
        if old.modifiers:
            raise ValueError(f'Unexpected unbaked floor modifier: {old.name}')
        face = unary_union([Polygon([(points(old)[i][0], points(old)[i][1]) for i in f.vertices])
                            for f in old.data.polygons if f.normal.z > .99])
        # A former perimeter preview extended past the stock width at the skew wall.
        stock_limit = box(hi[0]-.599, -10, hi[0], 10)
        dry_face = face.intersection(stock_limit).difference(wet).buffer(-.0005,join_style=2)
        for index, piece in enumerate(polygons(dry_face)):
            entries.append((f'Floor outside shower {old.name.split(".")[-1]} {index+1}',
                            piece, lambda u,v,d:(u,v,floor_z-FLOOR_TILE_THICKNESS+d),
                            (lo[0]-JOINT/2,lo[1]-JOINT/2), .6, True))
        dry.add(old.name)
    hide.update(dry)
    tile_grid('Shower floor', wet.difference(drain), lambda u,v,d:(u,v,floor_z-FLOOR_TILE_THICKNESS+d), .3,
              (wet_x,wet_y))
    for old in proposed.objects:
        if old.name.startswith(('Finish tile patch at former shower drain end',
                                 'Finish floor repair after drain relocation')):
            lo, hi = bounds(old)
            if wet.buffer(.001).covers(box(lo[0],lo[1],hi[0],hi[1])):
                hide.add(old.name)

    low, high = bounds(obj['Wall B grout'])
    def rear(u,v,d,backset=WALL_TILE_BACKSET):
        return u, back-backset-d, v
    wall_b_outside = box(low[0],floor_z,wet_x,high[2])
    wall_b_inside = box(wet_x,floor_z,high[0],high[2])
    tile_grid('Wall B outside shower', wall_b_outside, rear)
    rear_300 = lambda u,v,d: rear(u,v,d,WALL_B_300_TILE_BACKSET)
    tile_grid('Wall B inside shower', wall_b_inside, rear_300, .3)
    grout_faces.extend((
        ('Wall B outside shower tile joints', wall_b_outside,
         lambda u,v,d: rear(u,v,.0068+d)),
        ('Wall B inside shower tile joints', wall_b_inside,
         lambda u,v,d: rear_300(u,v,.0068+d)),
    ))

    surfaces = (
        ('Wall A main', 'Finish reflected Wall A - full height', (0,2), (0,1,0)),
        ('Wall A continuation', 'Finish reflected Wall A continuation face', (0,2), (0,1,0)),
        ('Wall A above entrance', 'Finish reflected Wall A above yard doorway', (0,2), (0,1,0)),
        ('Wall A step', 'Finish reflected Single wall A step toward boiler room', (1,2), (-1,0,0)),
        ('Boiler-side wall near A', 'Finished Wall D from A to boiler doorway', (1,2), (1,0,0)),
        ('Boiler-side wall above doorway', 'Finished Wall D over boiler doorway', (1,2), (1,0,0)),
        ('Boiler-side wall near B', 'Finished Wall D from boiler doorway to B', (1,2), (1,0,0)),
        ('Kitchen-side wall', 'Finished kitchen-side wall', (1,2), (-1,0,0)),
    )
    for zone, name, axes, normal in surfaces:
        original = obj[name]
        coords = points(original)
        shape = surface(original, axes).intersection(clip_height)
        other = next(i for i in range(3) if i not in axes)
        low_v, high_v = min(q[axes[0]] for q in coords), max(q[axes[0]] for q in coords)
        lo = next(q[other] for q in coords if q[axes[0]] == low_v)
        hi = next(q[other] for q in coords if q[axes[0]] == high_v)
        def wall_face(u,v,d,axes=axes,other=other,lo=lo,hi=hi,a=low_v,b=high_v,normal=normal):
            xyz = [0.0]*3
            xyz[axes[0]], xyz[axes[1]] = u,v
            xyz[other] = lo+(hi-lo)*(u-a)/(b-a)+normal[other]*(d+WALL_TILE_BACKSET)
            return tuple(xyz)
        if zone == 'Boiler-side wall near A':
            # Horizontal distance is measured along the signed wall line in plan.
            stop = low_v + .400 / (1 + ((hi-lo)/(high_v-low_v))**2)**.5
            shape = shape.difference(box(low_v-.001,floor_z-.001,stop,floor_z+.900))
        if zone == 'Wall A main':
            tile_start = floor_z + .900
            shape = shape.intersection(box(-10,tile_start,10,10))
            tile_grid(zone,shape,wall_face,anchor=(low_v,floor_z),camera=original.visible_camera)
        else:
            tile_grid(zone, shape, wall_face, camera=original.visible_camera)
        if zone != 'Wall A main':
            grout_faces.append((f'{zone} tile joints', shape,
                                lambda u,v,d,mapper=wall_face: mapper(u,v,.0068+d)))
        else:
            grout_faces.append((f'{zone} tile joints', shape,
                                lambda u,v,d,mapper=wall_face: mapper(u,v,.0068+d)))

    for label, x, sign in [('room side',pl[0],-1),('shower side',ph[0],1)]:
        side = [v for v in points(partition) if v[0] == x]
        section = MultiPoint([(v[1],v[2]) for v in side]).convex_hull.intersection(clip_height)
        side_mapper = lambda u,v,d,x=x,s=sign:(x+s*(d+WALL_TILE_BACKSET),u,v)
        tile_grid('Shower partition '+label, section, side_mapper)
        grout_faces.append((f'Shower partition {label} tile joints', section,
                            lambda u,v,d,mapper=side_mapper: mapper(u,v,.0068+d)))
        if label == 'room side':
            grout_faces.append(('Shower partition room side',section,lambda u,v,d,x=x:(x+.0008-d,u,v)))
    curb_start = wet_x + THICKNESS
    curb_span = box(curb_start,curb_front,curb_end,wet_y)
    curb_face = box(curb_start,floor_z,curb_end,curb_top)
    tile_grid('Shower curb top',curb_span,lambda u,v,d:(u,v,curb_top+d),
              anchor=(wet_x,curb_front))
    tile_grid('Shower curb bathroom face',curb_face,lambda u,v,d:(u,curb_front-d,v),
              anchor=(wet_x,floor_z))
    tile_grid('Shower curb shower face',curb_face,lambda u,v,d:(u,wet_y+d,v),
              anchor=(wet_x,floor_z))
    grout_faces.extend((
        ('Shower curb top',curb_span,lambda u,v,d:(u,v,curb_top+d-.0008)),
        ('Shower curb bathroom face',curb_face,lambda u,v,d:(u,curb_front-d+.0008,v)),
        ('Shower curb shower face',curb_face,lambda u,v,d:(u,wet_y+d-.0008,v)),
    ))
    tip = [v for v in points(partition) if v[1] == pl[1]]
    cap = MultiPoint([(v[0],v[2]) for v in tip]).convex_hull.intersection(clip_height)
    partition_end_mapper = lambda u,v,d:(u,pl[1]-(d+WALL_TILE_BACKSET),v)
    tile_grid('Shower partition end', cap, partition_end_mapper)
    grout_faces.append(('Shower partition end',cap,lambda u,v,d:(u,pl[1]+.0008-d,v)))
    grout_faces.append(('Shower partition end tile joints',cap,
                        lambda u,v,d,mapper=partition_end_mapper: mapper(u,v,.0068+d)))

    top = obj['Finished Bathroom countertop']
    low, high = bounds(top)
    profile = unary_union([Polygon([(points(top)[i][0], points(top)[i][1]) for i in face.vertices])
                           for face in top.data.polygons if face.normal.z > .99])
    bore = obj['Basin Ø45 bore datum']
    opening = MultiPoint([(v[0],v[1]) for v in points(bore)]).convex_hull
    slab = model.by_guid(top['IFC GlobalId'])
    if not get_psets(slab).get('Bathroom_AcrylicCountertop'):
        tile_grid('Countertop top', profile.difference(opening), lambda u,v,d:(u,v,high[2]+d))
        tile_grid('Countertop front edge', box(low[0],low[2],high[0],high[2]),
                  lambda u,v,d:(u,low[1]-d,v))
        tile_grid('Countertop end edge', box(low[1],low[2],high[1],high[2]),
                  lambda u,v,d:(high[0]+d,u,v))
    support_collection = bpy.data.collections.get('Bathroom brick countertop support')
    bricks = [o for o in support_collection.objects
              if o.name.startswith(('Brick support R','Mortar support bed','Mortar support vertical'))] if support_collection else []
    extents = [bounds(o) for o in bricks]
    if extents:
        lx, ly, lz = [min(a[i] for a,b in extents) for i in range(3)]
        hx, hy, hz = [max(b[i] for a,b in extents) for i in range(3)]
        for label, x, sign in [('vanity side',lx,-1),('room side',hx,1)]:
            tile_grid('Countertop support '+label, box(ly,floor_z,hy,hz),
                      lambda u,v,d,x=x,s=sign:(x+s*d,u,v))
        tile_grid('Countertop support front edge', box(lx,floor_z,hx,hz), lambda u,v,d:(u,ly-d,v))

    wc_front = obj['Bathroom WC gypsumboard face']
    wy = bounds(wc_front)[0][1]
    wc_points = points(wc_front)
    front = unary_union([
        Polygon([(wc_points[i][0],wc_points[i][2]) for i in face.vertices])
        for face in wc_front.data.polygons
        if all(wc_points[i][1] == wy for i in face.vertices)
    ])
    wa, wb = bounds(obj['Bathroom WC gypsumboard top'])
    # One centred full tile with equal cuts on both ends, continued over the cap.
    centre = (wa[0]+wb[0])/2
    anchor_x = centre-.9
    wc_cap = box(wa[0],wa[1],wb[0],wb[1])
    tile_grid('WC boxing front', front, lambda u,v,d:(u,wy-d,v), anchor=(anchor_x,floor_z))
    tile_grid('WC boxing top', wc_cap,lambda u,v,d:(u,v,wb[2]+d),anchor=(anchor_x,wa[1]))
    # Narrow exposed return above the countertop, on the left end of the boxing.
    counter_top = bounds(obj['Finished Bathroom countertop'])[1][2]
    return_face = box(wa[1],counter_top,back-.012,wb[2])
    tile_grid('WC boxing countertop-side return',return_face,lambda u,v,d:(wa[0]-d,u,v))

    grout_faces.extend((
        ('WC boxing front',front,lambda u,v,d:(u,wy-d+.0008,v)),
        ('WC boxing top',wc_cap,lambda u,v,d:(u,v,wb[2]+d-.0008)),
    ))

    from bathroom_yard_reveal_tiles import reveal_tiles
    entries.extend((label, poly, mapper, anchor, .6, True)
                   for label, poly, mapper, anchor in reveal_tiles())

    staging = bpy.data.collections.new('Bathroom tile layout staging')
    grout = bpy.data.materials.get('Foggy · mid-grey joint preview') or bpy.data.materials.new('Foggy · mid-grey joint preview')
    grout.diffuse_color = (.07,.07,.07,1)
    grout.use_nodes = True
    grout_shader = next(n for n in grout.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    grout_shader.inputs['Base Color'].default_value = grout.diffuse_color
    grout_shader.inputs['Roughness'].default_value = .86
    for label, shape, mapper in grout_faces:
        for index, poly in enumerate(polygons(shape),1):
            name = f'Finish joint backing | {label} {index}'
            mesh = solid_mesh(name,poly,mapper,(0,0),1,False)
            mesh.materials.append(grout)
            backing = obj.new(name,mesh)
            backing['_BathroomTileLayoutFresh'] = True
            backing['EngineeringCategory'] = 'Structure'
            backing['BathroomTileLayout'] = True
            staging.objects.link(backing)
    products = []
    prior = {o.GlobalId:o for o in model.by_type('IfcCovering') if o.Name and o.Name.startswith('Bathroom tile | ')}
    names = set()
    for label, poly, mapper, datum, nominal, camera in entries:
        name = 'Bathroom tile | '+label
        assert name not in names, name
        names.add(name)
        key = ifcopenshell.guid.compress(uuid5(NAMESPACE_URL, room.GlobalId+'/'+name).hex)
        mesh = solid_mesh(name,poly,mapper,datum,nominal,nominal==.6,
                          FLOOR_TILE_THICKNESS if 'floor' in label.lower() else WALL_TILE_THICKNESS)
        mesh.materials.append(foggy if nominal == .6 else motif)
        tile = obj.new(name,mesh)
        tile['_BathroomTileLayoutFresh'] = True
        staging.objects.link(tile)
        tile.visible_camera = camera
        tile['EngineeringCategory'] = 'Structure'
        tile['IFC GlobalId'] = key
        tile['Nominal size mm'] = int(nominal*1000)
        if key in prior:
            root.remove_product(model, product=prior.pop(key))
        product = model.create_entity('IfcCovering', GlobalId=key, Name=name,
                                      PredefinedType='FLOORING' if 'floor' in label.lower() else 'CLADDING')
        project_verts = [tuple(float(x) for x in (v.co[:]+transform)) for v in mesh.vertices]
        anchor = project_verts[0]
        location = model.create_entity('IfcCartesianPoint', Coordinates=tuple(1000*x for x in anchor))
        axis = model.create_entity('IfcAxis2Placement3D', Location=location)
        product.ObjectPlacement = model.create_entity('IfcLocalPlacement', RelativePlacement=axis)
        local = [tuple(x-a for x,a in zip(v,anchor)) for v in project_verts]
        rep = geometry.add_mesh_representation(model,context=body,vertices=[local],
                                                faces=[[list(f.vertices) for f in mesh.polygons]])
        geometry.assign_representation(model,product=product,representation=rep)
        products.append(product)
    for product in prior.values():
        root.remove_product(model,product=product)
    spatial.assign_container(model,products=products,relating_structure=room)
    for product in products:
        if product.Name and product.Name.startswith(('Bathroom tile | Wall A ', 'Bathroom tile | Wall B ',
                                                 'Bathroom tile | Boiler-side wall ',
                                                 'Bathroom tile | Kitchen-side wall ',
                                                 'Bathroom tile | Shower partition ')):
            layout_pset=pset.add_pset(model,product=product,name='Bathroom_RoughWallTileSetout')
            is_300 = product.Name.startswith('Bathroom tile | Wall B inside shower ')
            face_setback_mm = 20 if is_300 else 25
            pset.edit_pset(model,pset=layout_pset,properties={
                'RoughWallFaceToVisibleTileFaceMm':face_setback_mm,
                'NominalTileSizeMm':300 if is_300 else 600,
                'TileThicknessMm':8,
                'GeometricBackingGapMm':face_setback_mm-8,
                'BackingMaterialStatus':'Not specified by this geometric set-out'
            })
    info = model.by_id(get_psets(room)['Bathroom_FinishDesignProposal']['id'])
    pset.edit_pset(model,pset=info,properties={
        'TileSizesIllustrative':'Superseded by TileSizesConfirmed',
        'TileSizesConfirmed':'Foggy grey 600x600 mm; shower floor and shower portion of wall B patterned 300x300 mm; acrylic countertop excluded',
        'TileLayoutStatus':'Preliminary cut layout with 3 mm joints; floor and wall tile thickness 8 mm',
        'TileReferenceImages':'8736243_14.jpeg (Foggy); 541519.460.webp (shower)',
        'BlenderScene':'02 House - furniture',
        'Palette':'Darker neutral Foggy grey; patterned shower tile; natural oak; chrome',
        'ShowerCurbAndWCBoxing':'Foggy grey 600x600 mm, centred grid on WC boxing'})
    pset.edit_pset(model,pset=info,properties={
        'FloorBuildUpMm':120,'FloorXPSMm':50,'FloorScreedAndAdhesiveReserveMm':62,
        'WallBFinishBuildUpMm':25,'WallBTileThicknessMm':8,
        'WallB600GeometricBackingGapMm':17,
        'WallB600BackingMaterialStatus':'Not specified by this geometric set-out',
        'WallB300FinishBuildUpMm':20,
        'WallB300AdhesiveAndPlasterThicknessMm':12,
        'WallBFinishBuildUpReference':'25 mm to visible face of 600x600 outside-shower tile; 300x300 inside-shower tile remains 20 mm',
        'WallB300AdhesiveAndPlasterSplitStatus':'Combined 12 mm reserve for 300x300 inside-shower tile; split remains unselected.',
        'FloorTileThicknessMm':8,'TileJointMm':3,
        'WallARecessUntiledHeightAboveFinishedFloorMm':900,
        'WallCUntiledHeightAboveFinishedFloorMm':900,'WallCUntiledLengthFromAMm':400,
        'FloorLevelReference':'Top of tile, 120 mm above rough screed'})
    temp=ifc.with_suffix('.ifc.tmp')
    model.write(str(temp))
    readback=ifcopenshell.open(str(temp))
    assert all(readback.by_guid(o.GlobalId).Representation for o in products)
    assert len(products)==len(entries)>100
    for o in list(obj):
        if (not o.get('_BathroomTileLayoutFresh')
                and (o.get('BathroomTileLayout')
                     or o.name.startswith(('Bathroom tile | ', 'Finish joint backing | '))
                     or (o.get('SceneViewSource') or '').startswith(('Bathroom tile | ', 'Finish joint backing | ')))):
            bpy.data.objects.remove(o,do_unlink=True)
    previous=bpy.data.collections.get('Bathroom tile layout')
    if previous is not None:
        bpy.data.collections.remove(previous)
    staging.name='Bathroom tile layout'
    source.children.link(staging)
    for tile in staging.objects:
        tile['BathroomTileLayout']=True
        if '_BathroomTileLayoutFresh' in tile:
            del tile['_BathroomTileLayoutFresh']
    curb_display = bpy.data.collections.get('Bathroom shower curb AAC source links')
    if curb_display is None:
        curb_display = bpy.data.collections.new('Bathroom shower curb AAC source links')
        source.children.link(curb_display)
    for block in curb_blocks:
        if block.name not in curb_display.objects:
            curb_display.objects.link(block)
    for tile in [*staging.objects,*curb_blocks]:
        prior_view = obj.get('VIEW furniture Bathroom | '+tile.name)
        if prior_view is not None:
            bpy.data.objects.remove(prior_view,do_unlink=True)
        copy=tile.copy()
        copy.hide_viewport=False
        copy.hide_render=False
        if tile in staging.objects[:]:
            copy['BathroomTileLayout']=True
        copy.name='VIEW furniture Bathroom | '+tile.name
        target.objects.link(copy)
        copy['SceneViewSource']=tile.name
        copy['SceneViewRoom']='Bathroom'
        copy['SceneViewStyle']='furniture'
        copy.parent=frame
        copy.matrix_parent_inverse=Matrix.Identity(4)
        follow=copy.constraints.new('COPY_TRANSFORMS')
        follow.name='Follow authoritative source transform'
        follow.target=tile
        follow.target_space='WORLD'
        follow.owner_space='LOCAL'
    rough=bpy.data.collections['SOURCE | Bathroom - rough survey']
    for tile in staging.objects:
        if tile.get('Nominal size mm'):
            rough.objects.link(tile)

    for name in hide:
        original=obj[name]
        original.hide_viewport=True
        original.hide_render=True
        cp=obj.get('VIEW furniture Bathroom | '+name)
        if cp is not None:
            cp.hide_viewport=True
            cp.hide_render=True
    grate = obj['VIEW furniture Bathroom | FALA · Olimp grille - pattern illustrative']
    if target not in grate.users_collection:
        target.objects.link(grate)
    services = bpy.data.collections['VIEW | furniture | Bathroom | Services']
    if services in grate.users_collection:
        services.objects.unlink(grate)
    furniture.display.shading.color_type='MATERIAL'
    temp.replace(ifc)
    print('Tiles by format:',sum(o.get('Nominal size mm')==600 for o in staging.objects),
          sum(o.get('Nominal size mm')==300 for o in staging.objects))
    print('Shower floor bounds and channel cut:',wet.bounds,drain.bounds)
