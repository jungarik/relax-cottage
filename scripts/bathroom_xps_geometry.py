"""Cut 50 mm XPS coverage modules against the measured rough floor outline."""

import csv
from pathlib import Path


def clip(polygon, axis, limit, sign):
    result = []
    for p, q in zip(polygon, polygon[1:] + polygon[:1]):
        p_inside = sign * (p[axis] - limit) >= 0
        q_inside = sign * (q[axis] - limit) >= 0
        if p_inside:
            result.append(p)
        if p_inside != q_inside:
            fraction = (limit - p[axis]) / (q[axis] - p[axis])
            result.append(tuple(a + fraction * (b - a) for a, b in zip(p, q)))
    return result


def cut_plan(floor, depth, right, thickness=50):
    """Use 13 full-width boards and one board for two narrow blanks."""
    board_length, pitch, kerf = 1200, 530, 3
    board, remaining = 0, 0
    pieces = []

    def piece(stock, column, x0, x1, y0, y1):
        polygon = floor
        for axis, limit, sign in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
            polygon = clip(polygon, axis, limit, sign)
        if len(polygon) < 3:
            raise ValueError("Blank does not intersect the floor")
        pieces.append((stock, column, x1-x0, y1-y0, polygon))

    for column in range(1, 8):
        x0 = right - column * pitch
        y = 0
        while y < depth:
            if remaining <= kerf:
                board += 1
                remaining = board_length
            length = min(remaining, depth-y)
            piece(board, column, x0, x0+pitch, y, y+length)
            y += length
            remaining = max(0, remaining-length-kerf)

    left = min(x for x, _ in floor)
    narrow_right = right - 7 * pitch
    if board != 13 or 2 * (narrow_right-left) + kerf > pitch:
        raise ValueError("The proposed 14-board plan does not fit the measured floor")
    piece(14, 8, left, narrow_right, 0, board_length)
    piece(14, 8, left, narrow_right, board_length, depth)
    return pieces


def area(polygon):
    return abs(sum(a*d-b*c for (a,b),(c,d) in zip(polygon, polygon[1:]+polygon[:1]))) / 2


def build(root):
    import bpy

    root = Path(root)
    scene = bpy.data.scenes["Bathroom - rough survey"]
    screed = scene.objects["Rough screed - local Z0"]
    floor = [tuple(round(c*1000, 3) for c in v.co[:2]) for v in screed.data.vertices]
    right = max(x for x, _ in floor)
    depth = max(y for _, y in floor)
    pieces = cut_plan(floor, depth, right)
    if abs(sum(area(p[-1]) for p in pieces) - area(floor)) > 1:
        raise ValueError("Cut plan does not cover the rough floor")
    name = "Bathroom XPS 50 mm - cut plan"
    collection = bpy.data.collections.get(name)
    if collection is None:
        collection = bpy.data.collections.new(name)
        scene.collection.children.link(collection)
    for obj in list(collection.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    with (root / "exports/bathroom_xps_cut_plan.csv").open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(["piece", "stock_board", "strip_from_kitchen", "blank_width_mm",
                         "blank_length_mm", "outline_xy_mm_from_rough_scene_origin"])
        for index, (stock, column, w, length, polygon) in enumerate(pieces, 1):
            vertices = [(x/1000,y/1000,z) for z in (0,.05) for x,y in polygon]
            n = len(polygon)
            faces = [tuple(reversed(range(n))), tuple(range(n,2*n))]
            faces.extend((k,(k+1)%n,(k+1)%n+n,k+n) for k in range(n))
            label = f"XPS {index:02d} / board {stock:02d}"
            mesh = bpy.data.meshes.new(label)
            mesh.from_pydata(vertices, [], faces)
            mesh.update()
            obj = bpy.data.objects.new(label,mesh)
            collection.objects.link(obj)
            obj.color = ((.20,.55,.69,1) if stock % 2 else (.33,.70,.80,1))
            obj["StockBoard"] = stock
            obj["ThicknessMm"] = 50
            writer.writerow([index,stock,column,round(w,1),round(length,1),
                             " ".join(f"{x:.1f}:{y:.1f}" for x,y in polygon)])
    scene["XPSStockBoards"] = 14
    scene["XPSCutPieces"] = len(pieces)
    scene["XPSNetFloorAreaM2"] = area(floor)/1e6
    scene["XPSCutPlanStatus"] = "Verify 1200 mm working length, edge profile and outlet openings before cutting"
    return scene
