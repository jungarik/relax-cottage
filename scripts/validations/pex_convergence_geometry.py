"""Compact double45-degree continuous PEX offsets into a shared chase.
R48 is a RAUTITAN flex16 plumbing-former candidate, not a universal PEX bend rule.
"""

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

import math
import numpy as np


def paths(x, outlet_centers, outlet_z, bottom_z, common_center, pitch=.030, radius=.048):
    ordered=sorted(outlet_centers,key=outlet_centers.get)
    routes={};ends={}
    angle=math.pi/4
    for index,service in enumerate(ordered):
        start=outlet_centers[service]
        target=common_center+(index-.5)*pitch
        sign=1 if target>start else -1
        distance=abs(target-start)
        diagonal=(distance-2*radius*(1-math.cos(angle)))/math.sin(angle)
        assert diagonal>=0, 'Offset too short for selected bend-former radius'
        z0=outlet_z-.052-.035
        points=[(x,start,outlet_z-.052),(x,start,z0)]
        for i in range(1,17):
            t=angle*i/16
            points.append((x,start+sign*radius*(1-math.cos(t)),z0-radius*math.sin(t)))
        a=np.array(points[-1]);b=a+np.array([0,sign*diagonal*math.sin(angle),-diagonal*math.cos(angle)])
        points.append(tuple(b))
        for i in range(1,17):
            t=angle*i/16
            points.append((x,b[1]+sign*radius*(math.cos(angle-t)-math.cos(angle)),
                           b[2]-radius*(math.sin(angle)-math.sin(angle-t))))
        points[-1]=(x,target,points[-1][2])
        ends[service]=points[-1][2]
        routes[service]=points
    join=min(ends.values())
    for service,points in routes.items():
        target=points[-1][1]
        if points[-1][2]>join+1e-8:points.append((x,target,join))
        assert join>bottom_z+.050
        routes[service]={'arm':points,'all':points+[(x,target,bottom_z)],'target_y':target}
    return {'routes':routes,'join_z':join,'common_center_y':common_center,
            'pitch_mm':pitch*1000,'radius_mm':radius*1000,'shared_width_mm':65,
            'bend_basis':'REHAU_flex16_plumbing_bend_former_3D; candidate_only',
            'source':'https://www.rehau.com/downloads/1045684/plumbing-system-rautitan.pdf'}


def buffer_polygon(points, half_width=.0175):
    yz=np.array([[p[1],p[2]] for p in points])
    normals=[]
    for i in range(len(yz)):
        tangent=np.array([0.,-1.]) if i in (0,len(yz)-1) else yz[i+1]-yz[i-1]
        tangent/=np.linalg.norm(tangent)
        normals.append(np.array([-tangent[1],tangent[0]])*half_width)
    return [tuple(p+n) for p,n in zip(yz,normals)]+[tuple(p-n) for p,n in reversed(list(zip(yz,normals)))]


def minimum_separation(first,second):
    def point_segment(p,a,b):
        d=b-a;t=float(np.clip(np.dot(p-a,d)/np.dot(d,d),0,1))
        return np.linalg.norm(p-a-d*t)
    result=float('inf')
    for a,b in zip(first,first[1:]):
        a,b=np.array(a),np.array(b);u=b-a
        for c,d in zip(second,second[1:]):
            c,d=np.array(c),np.array(d);v=d-c;w=a-c
            result=min(result,point_segment(a,c,d),point_segment(b,c,d),point_segment(c,a,b),point_segment(d,a,b))
            A,B,C,D,E=np.dot(u,u),np.dot(u,v),np.dot(v,v),np.dot(u,w),np.dot(v,w)
            den=A*C-B*B
            if den>1e-14:
                s,t=(B*E-C*D)/den,(A*E-B*D)/den
                if 0<=s<=1 and 0<=t<=1:result=min(result,np.linalg.norm(w+s*u-t*v))
    return float(result)
