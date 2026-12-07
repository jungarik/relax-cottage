"""Fingerprint the placement and geometry of pre-contract bathroom sources."""
from array import array
import hashlib


def legacy_signature(obj):
    digest = hashlib.sha256()
    def add(values):
        digest.update(array("f", values).tobytes())
    node = obj
    while node:
        for matrix in (node.matrix_basis, node.matrix_parent_inverse):
            for row in matrix:
                add(row)
        node = node.parent
    if obj.type == "MESH":
        coords = array("f", [0]) * (3 * len(obj.data.vertices))
        obj.data.vertices.foreach_get("co", coords)
        digest.update(coords.tobytes())
    elif obj.type == "CURVE":
        for spline in obj.data.splines:
            for point in (*spline.points, *spline.bezier_points):
                add(point.co)
    return digest.hexdigest()
