"""Reproducibly tessellate manufacturer STEP without synthesizing fitting contours.
Requires gmsh in the project-local .runtime directory; no graphical application is opened.
"""
from pathlib import Path
import sys,json,re,hashlib


def build(project):
    project=Path(project)
    sys.path.insert(0,str(project/'.runtime'))
    import gmsh
    source=project/'exports/fittings/172720.stp'
    gmsh.initialize(['-nopopup'])
    try:
        gmsh.option.setNumber('General.Terminal',0)
        gmsh.model.add('172720')
        gmsh.model.occ.importShapes(str(source));gmsh.model.occ.synchronize()
        gmsh.option.setNumber('Mesh.MeshSizeMin',.8)
        gmsh.option.setNumber('Mesh.MeshSizeMax',2.5)
        gmsh.option.setNumber('Mesh.MeshSizeFromCurvature',32)
        gmsh.model.mesh.generate(2)
        tags,coords,_=gmsh.model.mesh.getNodes()
        indices={int(tag):i for i,tag in enumerate(tags)}
        vertices=[list(map(float,coords[i:i+3])) for i in range(0,len(coords),3)]
        types,_,nodes=gmsh.model.mesh.getElements(2)
        triangles=[]
        for kind,values in zip(types,nodes):
            assert kind==2,kind
            triangles.extend([[indices[int(v)] for v in values[i:i+3]] for i in range(0,len(values),3)])
        out=project/'exports/fittings/172720_mesh.json'
        out.write_text(json.dumps({'source':'172720.stp','source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
            'units':'mm','vertices':vertices,'faces':triangles,'small_mouth_mm':[-7.2,75.2,0],
            'large_tip_mm':[0,0,0],'axis_offset_mm':7.2,'height_mm':75.2,
            'geometry_status':'manufacturer_STEP_tessellation; not_invented_contour'},separators=(',',':')),encoding='utf-8')
        evidence=project/'exports/fittings/172720_axis_evidence.json'
        info=json.loads(evidence.read_text())
        info.update({'small_axis_x_mm':-7.2,'large_axis_x_mm':0,'axis_offset_mm':7.2,
                     'height_mm':75.2,'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
                     'offset_status':'from_STEP_cylinder_axes_not_image_estimate'})
        evidence.write_text(json.dumps(info,indent=2),encoding='utf-8')
        print({'vertices':len(vertices),'triangles':len(triangles),'bounds_mm':[
            [min(v[i] for v in vertices),max(v[i] for v in vertices)] for i in range(3)]})
    finally:gmsh.finalize()


if __name__=='__main__':
    build(Path(__file__).resolve().parent.parent)
