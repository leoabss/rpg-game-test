"""Genera piezas de TERRENO caminables (escaleras, puentes, plataforma, pendiente,
acantilado) low-poly a partir de los PNG de assets/town_pack/ (referencia y
textura; los PNG no se modifican, se embeben en el GLB). Mismo estilo que
tools/build_modular_pieces.py (y reutiliza sus utilidades).

Uso (Blender en background, desde la raíz del proyecto):
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python tools/build_terrain_pieces.py -- [--only a,b] [--preview DIR]

Salida: assets/models/pueblo_pack/<nombre>.glb + .json, scenes/props/pueblo/<nombre>.tscn.

CONVENCIONES (ejes de Godot: X derecha, Y arriba, Z hacia la cámara):
  - Desniveles estándar de 1 m y 2 m (escaleras cortas = 1 m, largas = 2 m;
    plataforma: nivel bajo 1 m y alto 2 m; acantilado 2 m; pendiente 1 m).
  - TERRENO (plataforma, acantilado, pendiente): pivote en la esquina
    delantera-izquierda-inferior; ocupa +X y -Z (hacia el fondo).
  - ESCALERAS: pivote en el pie (borde delantero, centrado en X, en el suelo);
    suben hacia -Z. Para apoyarla contra una cara frontal en z = zf: colocarla en
    z = zf + run (run en el .json). Colisión: rampa invisible (prisma convexo).
  - PUENTES: pivote en el centro del extremo inicial, a nivel del suelo; 6 m de luz.
    Ambos cruzan hacia +X (puente_madera: tablones a lo largo, postes en las 4
    esquinas; puente_piedra: arco de perfil, como su PNG).
    Rampas de acceso en ambos extremos y barandas con colisión.
  - Pendientes y rampas < 40° (CharacterBody3D sube hasta 45° por defecto).
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_modular_pieces as mp  # noqa: E402  (Png, export, rutas)

OUT_MODELS, OUT_SCENES = mp.OUT_MODELS, mp.OUT_SCENES


def B(p):
    """Godot (x, y, z) -> Blender (x, -z, y)."""
    return Vector((p[0], -p[2], p[1]))


def face(bm, uvl, png, mat, pts, uv_px, out):
    """Cara con vértices en ejes de Godot, UV en píxeles del PNG y normal hacia `out`."""
    vs = [bm.verts.new(B(p)) for p in pts]
    f = bm.faces.new(vs)
    f.normal_update()
    if f.normal.dot(B(out)) < 0:
        f.normal_flip()  # los UV se asignan por vértice (abajo), el giro no los afecta
    f.material_index = mat
    for loop in f.loops:
        i = vs.index(loop.vert)
        loop[uvl].uv = png.uv(*uv_px[i])
    return f


def face_world_uv(bm, uvl, mat, pts, out, tile=3.0):
    """Cara horizontal/inclinada con UV del mundo (X, -Z) / tile: textura repetible."""
    vs = [bm.verts.new(B(p)) for p in pts]
    f = bm.faces.new(vs)
    f.normal_update()
    if f.normal.dot(B(out)) < 0:
        f.normal_flip()
    f.material_index = mat
    for loop in f.loops:
        p = pts[vs.index(loop.vert)]
        loop[uvl].uv = (p[0] / tile, -p[2] / tile)
    return f


# Césped repetible (sacado de town_pack/suelo_cesped_02.png por build_town_pack.py floors):
# las tapas de césped del PNG son recortes de 40-100 px; estirados sobre 4-6 m se ven
# como píxeles enormes y borrosos. Las caras de roca siguen usando su recorte del PNG.
GRASS_TILE = os.path.join(mp.ROOT, "assets", "textures", "suelos", "suelo_cesped_02.png")
GRASS_MAT = 1


def rect_uv(rect):
    """(x0, y0, x1, y1) px -> UV de una cara vista de frente: abajo-izq, abajo-der, arriba-der, arriba-izq."""
    x0, y0, x1, y1 = rect
    return [(x0, y1), (x1, y1), (x1, y0), (x0, y0)]


def box(bm, uvl, png, mat, x0, x1, y0, y1, z0, z1, rects, skip=()):
    """Caja alineada a ejes (z0 > z1: z0 = frente). rects: front, side, top (px)."""
    f, s, t = rects["front"], rects.get("side", rects["front"]), rects.get("top", rects["front"])
    if "front" not in skip:
        face(bm, uvl, png, mat, [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], rect_uv(f), (0, 0, 1))
    if "back" not in skip:
        face(bm, uvl, png, mat, [(x1, y0, z1), (x0, y0, z1), (x0, y1, z1), (x1, y1, z1)], rect_uv(s), (0, 0, -1))
    if "top" not in skip:
        # tapa: abajo del recorte = frente (z0), arriba = fondo (z1)
        face(bm, uvl, png, mat, [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], rect_uv(t), (0, 1, 0))
    if "left" not in skip:
        face(bm, uvl, png, mat, [(x0, y0, z1), (x0, y0, z0), (x0, y1, z0), (x0, y1, z1)], rect_uv(s), (-1, 0, 0))
    if "right" not in skip:
        face(bm, uvl, png, mat, [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)], rect_uv(s), (1, 0, 0))


def make_material(name, png, alpha, double_sided=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = png.img
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        rnd = nt.nodes.new("ShaderNodeMath")
        rnd.operation = "ROUND"
        nt.links.new(tex.outputs["Alpha"], rnd.inputs[0])
        nt.links.new(rnd.outputs[0], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.95
    mat.use_backface_culling = not double_sided
    return mat


# ==================================================================================
# Piezas
# ==================================================================================

STAIRS = {
    # inner: zona de peldaños en el PNG (x0, y0, x1, y1); stringers: columnas laterales.
    "escalera_piedra_01": {"H": 1.0, "n": 3, "run": 1.5, "inner": (24, 18, 85, 84), "sl": (6, 6, 24, 84), "sr": (85, 6, 103, 84)},
    "escalera_piedra_02": {"H": 1.0, "n": 5, "run": 1.5, "inner": (24, 16, 62, 84), "sl": (6, 8, 24, 84), "sr": (62, 8, 79, 84)},
    "escalera_piedra_03": {"H": 1.0, "n": 5, "run": 1.5, "inner": (20, 9, 60, 85), "sl": (6, 7, 20, 85), "sr": (60, 7, 73, 85)},
    "escalera_piedra_larga_01": {"H": 2.0, "n": 6, "run": 3.0, "W": 3.0, "inner": (25, 11, 88, 112), "sl": (7, 5, 25, 114), "sr": (88, 5, 105, 114)},
    "escalera_piedra_larga_02": {"H": 2.0, "n": 6, "run": 3.0, "W": 3.0, "inner": (25, 12, 88, 112), "sl": (7, 5, 25, 114), "sr": (88, 5, 107, 114)},
}
STAIR_W, STRINGER_W = 2.0, 0.3


def build_stairs(name, cfg, bm, uvl, png):
    H, n, run = cfg["H"], cfg["n"], cfg["run"]
    width = cfg.get("W", STAIR_W)
    d, r = run / n, H / n
    hw, iw = width / 2, width / 2 - STRINGER_W
    ix0, iy0, ix1, iy1 = cfg["inner"]
    bh = (iy1 - iy0) / n
    for i in range(n):
        k = n - 1 - i  # banda desde arriba (el PNG tiene el peldaño más alto arriba)
        by0 = iy0 + k * bh
        tread = (ix0, by0, ix1, by0 + bh * 0.6)
        riser = (ix0, by0 + bh * 0.6, ix1, by0 + bh)
        z0, z1 = -i * d, -(i + 1) * d
        y0, y1 = i * r, (i + 1) * r
        face(bm, uvl, png, 0, [(-iw, y0, z0), (iw, y0, z0), (iw, y1, z0), (-iw, y1, z0)], rect_uv(riser), (0, 0, 1))
        face(bm, uvl, png, 0, [(-iw, y1, z0), (iw, y1, z0), (iw, y1, z1), (-iw, y1, z1)], rect_uv(tread), (0, 1, 0))
    # Cara trasera (normalmente contra la plataforma).
    face(bm, uvl, png, 0, [(iw, 0, -run), (-iw, 0, -run), (-iw, H, -run), (iw, H, -run)], rect_uv(cfg["sl"]), (0, 0, -1))
    # Zancas laterales: prisma con tapa inclinada (de r+0.15 delante a H+0.15 detrás).
    for side, rect in ((-1, cfg["sl"]), (1, cfg["sr"])):
        xo, xi = side * hw, side * iw
        yf, yb = r + 0.15, H + 0.15
        sx0, sy0, sx1, sy1 = rect
        prof = [(0, 0), (-run, 0), (-run, yb), (0, yf)]  # (z, y)
        uv_side = [(sx0, sy1), (sx0, sy0), (sx1, sy0), (sx1, sy1)]
        face(bm, uvl, png, 0, [(xo, y, z) for z, y in prof], uv_side, (side, 0, 0))
        face(bm, uvl, png, 0, [(xi, y, z) for z, y in prof], uv_side, (-side, 0, 0))
        # tapa inclinada: abajo del PNG = frente
        face(bm, uvl, png, 0, [(min(xo, xi), yf, 0), (max(xo, xi), yf, 0), (max(xo, xi), yb, -run), (min(xo, xi), yb, -run)],
             rect_uv(rect), (0, 1, 0.3))
        face(bm, uvl, png, 0, [(min(xo, xi), 0, 0), (max(xo, xi), 0, 0), (max(xo, xi), yf, 0), (min(xo, xi), yf, 0)],
             rect_uv((sx0, sy1 - 8, sx1, sy1)), (0, 0, 1))
    pts = [(x, y, z) for x in (-hw, hw) for (y, z) in ((0, 0), (0, -run), (H, -run))]
    info = {"kind": "escalera", "rise_m": H, "run_m": run, "width_m": width, "steps": n,
            "slope_deg": round(math.degrees(math.atan2(H, run)), 1),
            "bbox": [-hw, hw, 0, H + 0.15, -run, 0]}
    return info, [{"type": "convex", "points": pts}]


def build_platform(name, bm, uvl, png):
    # Recortes SIEMPRE dentro de la zona opaca del PNG (los bordes del arte son
    # irregulares y con transparencia; con material opaco saldrían artefactos).
    grass_hi = (55, 18, 150, 55)
    rock_hi = (45, 64, 155, 98)
    grass_lo = grass_hi  # la franja de césped bajo es muy fina: se usa la misma hierba
    rock_lo = (15, 122, 170, 148)
    # Nivel bajo: 6 x 6 m, 1 m de alto. Nivel alto: 4 x 3.5 m, hasta 2 m, al fondo-derecha (como el PNG).
    box(bm, uvl, png, 0, 0, 6, 0, 1, 0, -6, {"front": rock_lo, "side": rock_lo}, skip=("top",))
    box(bm, uvl, png, 0, 1.5, 5.5, 1, 2, -2.5, -6, {"front": rock_hi, "side": rock_hi}, skip=("top",))
    face_world_uv(bm, uvl, GRASS_MAT, [(0, 1, 0), (6, 1, 0), (6, 1, -6), (0, 1, -6)], (0, 1, 0))
    face_world_uv(bm, uvl, GRASS_MAT, [(1.5, 2, -2.5), (5.5, 2, -2.5), (5.5, 2, -6), (1.5, 2, -6)], (0, 1, 0))
    info = {"kind": "terreno", "levels_m": [1.0, 2.0], "size_m": [6, 2, 6], "upper": {"x": [1.5, 5.5], "z": [-2.5, -6]},
            "bbox": [0, 6, 0, 2, -6, 0]}
    col = [{"type": "box", "center": [3, 0.5, -3], "size": [6, 1, 6]},
           {"type": "box", "center": [3.5, 1.5, -4.25], "size": [4, 1, 3.5]}]
    return info, col


def build_cliff(name, bm, uvl, png):
    grass, rock = (12, 16, 152, 40), (12, 44, 152, 78)
    box(bm, uvl, png, 0, 0, 4, 0, 2, 0, -2, {"front": rock, "side": rock}, skip=("top",))
    face_world_uv(bm, uvl, GRASS_MAT, [(0, 2, 0), (4, 2, 0), (4, 2, -2), (0, 2, -2)], (0, 1, 0))
    info = {"kind": "terreno", "height_m": 2.0, "size_m": [4, 2, 2], "bbox": [0, 4, 0, 2, -2, 0]}
    return info, [{"type": "box", "center": [2, 1, -1], "size": [4, 2, 2]}]


def build_slope(name, bm, uvl, png):
    L, H, D = 4.0, 1.0, 3.0
    grass, rock = (9, 34, 52, 60), (10, 68, 104, 93)
    # Alta a la izquierda (x=0) como el PNG; baja hacia +X.
    face_world_uv(bm, uvl, GRASS_MAT, [(0, H, 0), (L, 0, 0), (L, 0, -D), (0, H, -D)], (0.2, 1, 0))
    gx0, gy0, gx1, gy1 = rock
    face(bm, uvl, png, 0, [(0, 0, 0), (L, 0, 0), (0, H, 0)], [(gx0, gy1), (gx1, gy1), (gx0, gy0)], (0, 0, 1))
    face(bm, uvl, png, 0, [(L, 0, -D), (0, 0, -D), (0, H, -D)], [(gx1, gy1), (gx0, gy1), (gx0, gy0)], (0, 0, -1))
    face(bm, uvl, png, 0, [(0, 0, -D), (0, 0, 0), (0, H, 0), (0, H, -D)], rect_uv(rock), (-1, 0, 0))
    pts = [(0, 0, 0), (L, 0, 0), (0, H, 0), (0, 0, -D), (L, 0, -D), (0, H, -D)]
    info = {"kind": "terreno", "rise_m": H, "size_m": [L, H, D], "slope_deg": round(math.degrees(math.atan2(H, L)), 1),
            "bbox": [0, L, 0, H, -D, 0]}
    return info, [{"type": "convex", "points": pts}]


def build_wood_bridge(name, bm, uvl, png):
    """Cruza hacia +X (en el PNG los tablones van a lo largo y hay postes en ambos
    extremos laterales). Pivote: centro del extremo inicial (x=0), a nivel del suelo."""
    L, W, deck_y = 6.0, 2.5, 0.35
    hw = W / 2
    deck = (33, 22, 110, 76)                         # tablones: PNG x -> X, PNG y -> Z (arriba = fondo)
    frame_l, frame_r = (10, 20, 32, 86), (108, 20, 132, 86)  # vigas de los extremos
    post_tl, post_tr = (12, 8, 32, 30), (108, 8, 130, 30)
    post_bl, post_br = (10, 70, 34, 101), (108, 70, 132, 101)
    edge = (40, 70, 105, 78)                         # canto del tablero (franja inferior de tablones)
    box(bm, uvl, png, 0, 0, L, 0.2, deck_y, hw - 0.15, -hw + 0.15, {"front": edge, "side": frame_l, "top": deck})
    # Vigas a lo largo de ambos bordes y travesaños en los extremos.
    for z0, z1 in ((hw, hw - 0.15), (-hw + 0.15, -hw)):
        box(bm, uvl, png, 0, 0, L, 0.05, deck_y + 0.08, z0, z1, {"front": edge, "side": frame_l, "top": edge})
    for x0, x1, fr in ((-0.2, 0.0, frame_l), (L, L + 0.2, frame_r)):
        box(bm, uvl, png, 0, x0, x1, 0.0, deck_y + 0.05, hw, -hw, {"front": fr, "side": fr, "top": fr})
    # Postes en las 4 esquinas (los del frente con las linternas del PNG).
    for (x, z, rect) in ((0, hw, post_bl), (L, hw, post_br), (0, -hw, post_tl), (L, -hw, post_tr)):
        box(bm, uvl, png, 0, x - 0.18, x + 0.18, 0, 1.2, z + 0.18, z - 0.18, {"front": rect, "side": rect, "top": (rect[0], rect[1], rect[2], rect[1] + 6)})
    # Colisión: tablero con rampas de acceso de 1 m en ambos extremos + paredes
    # invisibles a los lados (el PNG no tiene barandas).
    deck_pts = [(x, y, z) for z in (-hw + 0.2, hw - 0.2) for (x, y) in ((-1.0, 0), (0, deck_y), (L, deck_y), (L + 1.0, 0))]
    col = [{"type": "convex", "points": deck_pts},
           {"type": "box", "center": [L / 2, 0.6, hw], "size": [L + 0.4, 1.2, 0.2]},
           {"type": "box", "center": [L / 2, 0.6, -hw], "size": [L + 0.4, 1.2, 0.2]}]
    info = {"kind": "puente", "span_m": L, "direction": "+X", "deck_y_m": deck_y, "width_m": W,
            "bbox": [-1.0, L + 1.0, 0, 1.2, -hw, hw]}
    return info, col


def build_stone_bridge(name, bm, uvl, png):
    L, W = 6.0, 2.5
    zo, zi = W / 2, W / 2 - 0.3  # cara exterior e interior del pretil
    N = 12
    body = (30, 8, 178, 97)       # zona entre pilares (pretil + arco)
    pil_l, pil_r = (8, 10, 30, 96), (178, 10, 201, 96)
    deck_top_px, arch_top_px, bottom_px = 14, 62, 96

    def deck(x):  # altura del tablero (caminable)
        u = (x - L / 2) / (L / 2)
        return 0.3 + 1.0 * (1 - u * u)

    def arch(x):  # intradós del arco
        u = (x - L / 2) / (L / 2 * 0.86)
        return max(0.0, 1.0 * (1 - u * u))

    top_y = max(deck(L / 2) + 0.5, 1.8)

    def uv_at(x, y):
        bx0, by0, bx1, by1 = body
        return (bx0 + (bx1 - bx0) * x / L, by1 - (by1 - by0) * y / top_y)

    xs = [L * i / N for i in range(N + 1)]
    walk_tris, wall_tris = [], []
    for a, b in zip(xs[:-1], xs[1:]):
        for z, out in ((zo, 1), (-zo, -1)):  # tímpanos delantero y trasero
            pts = [(a, arch(a), z), (b, arch(b), z), (b, deck(b) + 0.5, z), (a, deck(a) + 0.5, z)]
            face(bm, uvl, png, 0, pts, [uv_at(p[0], p[1]) for p in pts], (0, 0, out))
        for z0, z1, out in ((zo, zi, 1), (-zi, -zo, -1)):  # tapa del pretil
            pts = [(a, deck(a) + 0.5, z0), (b, deck(b) + 0.5, z0), (b, deck(b) + 0.5, z1), (a, deck(a) + 0.5, z1)]
            face(bm, uvl, png, 0, pts, [uv_at(p[0], top_y - 0.05) for p in pts[:2]] + [uv_at(p[0], top_y) for p in pts[2:]], (0, 1, 0))
        for z, out in ((zi, -1), (-zi, 1)):  # cara interior del pretil
            pts = [(a, deck(a), z), (b, deck(b), z), (b, deck(b) + 0.5, z), (a, deck(a) + 0.5, z)]
            face(bm, uvl, png, 0, pts, [uv_at(p[0], p[1]) for p in pts], (0, 0, out))
            wall_tris += [pts[0], pts[1], pts[2], pts[0], pts[2], pts[3]]
        # tablero caminable
        pts = [(a, deck(a), zi), (b, deck(b), zi), (b, deck(b), -zi), (a, deck(a), -zi)]
        face(bm, uvl, png, 0, pts, [uv_at(p[0], top_y * 0.55) for p in pts[:2]] + [uv_at(p[0], top_y * 0.75) for p in pts[2:]], (0, 1, 0))
        walk_tris += [pts[0], pts[1], pts[2], pts[0], pts[2], pts[3]]
        if arch(a) > 0 or arch(b) > 0:  # intradós (bajo el arco)
            pts = [(a, arch(a), -zo), (b, arch(b), -zo), (b, arch(b), zo), (a, arch(a), zo)]
            face(bm, uvl, png, 0, pts, [uv_at(min(max(p[0], 0.6), L - 0.6), top_y * 0.7) for p in pts], (0, -1, 0))
    # Rampas de acceso (piedra) desde el suelo hasta y = 0.3 en cada extremo.
    for xa, xb, ya, yb in ((-1.0, 0.0, 0.0, deck(0)), (L, L + 1.0, deck(L), 0.0)):
        pts = [(xa, ya, zi), (xb, yb, zi), (xb, yb, -zi), (xa, ya, -zi)]
        face(bm, uvl, png, 0, pts, [uv_at(1.0, top_y * 0.6), uv_at(2.0, top_y * 0.6), uv_at(2.0, top_y * 0.8), uv_at(1.0, top_y * 0.8)], (0, 1, 0))
        walk_tris += [pts[0], pts[1], pts[2], pts[0], pts[2], pts[3]]
    # Pilares en las 4 esquinas.
    for x, rect in ((0.0, pil_l), (L, pil_r)):
        for z in (zo - 0.25, -zo + 0.25):
            box(bm, uvl, png, 0, x - 0.3, x + 0.3, 0, 1.9, z + 0.3, z - 0.3, {"front": rect, "side": rect, "top": (rect[0], rect[1], rect[2], rect[1] + 8)})
    col = [{"type": "concave", "tris": walk_tris + wall_tris}]
    for x in (0.0, L):
        for z in (zo - 0.25, -zo + 0.25):
            col.append({"type": "box", "center": [x, 0.95, z], "size": [0.6, 1.9, 0.6]})
    info = {"kind": "puente", "span_m": L, "direction": "+X", "deck_y_m": [round(deck(0), 2), round(deck(L / 2), 2)],
            "width_m": W, "bbox": [-1.0, L + 1.0, 0, 1.9, -zo, zo]}
    return info, col


PIECES = {**{n: ("stairs", c) for n, c in STAIRS.items()},
          "plataforma_cesped_dos_niveles": ("platform", None),
          "borde_cesped_acantilado": ("cliff", None),
          "pendiente_cesped": ("slope", None),
          "puente_madera": ("wood_bridge", None),
          "puente_piedra": ("stone_bridge", None)}


def build(name):
    kind, cfg = PIECES[name]
    png = mp.Png(name)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    if kind == "stairs":
        info, col = build_stairs(name, cfg, bm, uvl, png)
    else:
        info, col = {"platform": build_platform, "cliff": build_cliff, "slope": build_slope,
                     "wood_bridge": build_wood_bridge, "stone_bridge": build_stone_bridge}[kind](name, bm, uvl, png)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(make_material(name + "_mat", png, alpha=False))
    if kind in ("platform", "cliff", "slope"):
        grass = bpy.data.images.load(GRASS_TILE, check_existing=True)
        mesh.materials.append(make_material(name + "_cesped", type("P", (), {"img": grass})(), alpha=False))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    info.update({"name": name, "faces": len(mesh.polygons)})
    return obj, info, col


def write_scene(info, col):
    name = info["name"]
    subs, nodes = [], []
    fmt = lambda v: "%.4f" % v  # noqa: E731
    for i, c in enumerate(col):
        sid = "Shape%d" % i
        if c["type"] == "box":
            subs.append('[sub_resource type="BoxShape3D" id="%s"]\nsize = Vector3(%s)\n' % (sid, ", ".join(fmt(v) for v in c["size"])))
            pos = ", ".join(fmt(v) for v in c["center"])
        elif c["type"] == "convex":
            pts = ", ".join(fmt(v) for p in c["points"] for v in p)
            subs.append('[sub_resource type="ConvexPolygonShape3D" id="%s"]\npoints = PackedVector3Array(%s)\n' % (sid, pts))
            pos = "0, 0, 0"
        else:
            pts = ", ".join(fmt(v) for p in c["tris"] for v in p)
            subs.append('[sub_resource type="ConcavePolygonShape3D" id="%s"]\ndata = PackedVector3Array(%s)\nbackface_collision = true\n' % (sid, pts))
            pos = "0, 0, 0"
        nodes.append('[node name="Col%d" type="CollisionShape3D" parent="."]\ntransform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, %s)\nshape = SubResource("%s")\n' % (i, pos, sid))
    pascal = "".join(p.capitalize() for p in name.split("_"))
    text = ('[gd_scene format=3]\n\n[ext_resource type="PackedScene" path="res://assets/models/pueblo_pack/%s.glb" id="1_model"]\n\n' % name
            + "\n".join(subs) + '\n[node name="%s" type="StaticBody3D"]\n\n[node name="Model" parent="." instance=ExtResource("1_model")]\n\n' % pascal
            + "\n".join(nodes))
    with open(os.path.join(OUT_SCENES, name + ".tscn"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def render_preview(obj, info, out_dir):
    """Render 3/4 (~30° desde arriba, de frente) encuadrando la pieza, como el pack."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "TEXTURE"
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 500, 400
    x0, x1, y0, y1, z0, z1 = info["bbox"]
    center = B(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = max(x1 - x0, (y1 - y0) + (z1 - z0) * 0.5) * 1.15
    pitch = math.radians(32)
    cam.location = center + Vector((0, -math.cos(pitch), math.sin(pitch))) * 30
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    os.makedirs(out_dir, exist_ok=True)
    sc.render.filepath = os.path.join(out_dir, info["name"] + ".png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only, preview = None, None
    for i in range(0, len(argv) - 1, 2):
        if argv[i] == "--only":
            only = set(argv[i + 1].split(","))
        elif argv[i] == "--preview":
            preview = argv[i + 1]
    for name in PIECES:
        if only and name not in only:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obj, info, col = build(name)
        mp.export(obj, name)
        with open(os.path.join(OUT_MODELS, name + ".json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(info, f, indent=1)
        write_scene(info, col)
        if preview:
            render_preview(obj, info, preview)
        print("TERRENO %-30s caras=%d %s" % (name, info["faces"], {k: v for k, v in info.items() if k in ("rise_m", "run_m", "slope_deg", "span_m", "deck_y_m")}))


if __name__ == "__main__":
    main()
