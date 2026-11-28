"""Saved room-to-project transforms; survey dimensions stay in their local frames."""
import numpy as np
from ifcopenshell.util.element import get_psets

def bathroom_offset(room):
    p=get_psets(room).get('Bathroom_CoordinationFrame',{})
    return np.array([p.get('LocalToProjectXMm',-4179),p.get('LocalToProjectYMm',-139),p.get('LocalToProjectZMm',-100)],float)/1000

def kitchen_y(room):
    return get_psets(room).get('Kitchen_CoordinationFrame',{}).get('InsideWallAProjectYMm',0)/1000

def kitchen_z(room):
    """Project Z of kitchen local rough screed; local height measurements stay unchanged."""
    return get_psets(room).get('Kitchen_CoordinationFrame',{}).get('RoughScreedProjectZMm',0)/1000
