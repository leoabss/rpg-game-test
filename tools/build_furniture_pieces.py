"""Genera MOBILIARIO low-poly (bancas, mesas redondas, mesa con taburetes, mesas de
mercado y pescadería) a partir de los PNG de assets/town_pack/ (referencia y
textura; los PNG no se modifican, se embeben en el GLB). Mismo estilo y salida que
tools/build_modular_pieces.py y tools/build_terrain_pieces.py (reutiliza sus utilidades).

Uso (Blender en background, desde la raíz del proyecto):
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python tools/build_furniture_pieces.py -- [--only a,b] [--preview DIR]

CONVENCIONES (ejes de Godot):
  - Pivote en la BASE, al CENTRO de la huella (x=0, z=0, y=0). El frente mira a +Z.
  - Medidas reales respecto al héroe (1.65 m): asiento de banca 0.45 m, mesas 0.75 m
    (la pequeña 0.6), mesas de mercado/pescadería 0.8 m.
  - Colisión: una caja con la huella y la altura de la pieza.
  - Mercancía (mercado, pescadería): sobre un EXPOSITOR INCLINADO hacia el frente
    (~42°). Con la cámara baja del juego (18°) una tapa horizontal se ve casi de
    canto; inclinada, la mercancía del PNG se lee bien.
"""
import json
import math
import os
import sys

import bmesh
import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_modular_pieces as mp  # noqa: E402
import build_terrain_pieces as tp  # noqa: E402

face, box, rect_uv = tp.face, tp.box, tp.rect_uv

# --- Bancas -------------------------------------------------------------------------
# seat: tapa del asiento en el PNG; edge: canto frontal; legs: patas izq/der; back: respaldo.
BENCHES = {
    "banco_01": {"L": 1.6, "seat": (10, 9, 96, 27), "edge": (10, 27, 96, 33), "legs": [(14, 33, 24, 45), (78, 33, 90, 45)]},
    "banco_02": {"L": 1.2, "seat": (10, 9, 74, 26), "edge": (10, 26, 74, 33), "legs": [(12, 33, 22, 45), (60, 33, 70, 45)]},
    "banco_largo": {"L": 2.0, "seat": (9, 9, 105, 30), "edge": (9, 30, 105, 37), "legs": [(12, 37, 24, 48), (88, 37, 100, 48)]},
    "banco_con_respaldo_01": {"L": 1.6, "seat": (9, 30, 87, 42), "edge": (9, 42, 87, 48), "legs": [(12, 48, 22, 58), (74, 48, 84, 58)],
                              "back": (17, 9, 80, 30), "post": (10, 9, 17, 42)},
    "banco_con_respaldo_02": {"L": 1.0, "seat": (9, 28, 60, 40), "edge": (9, 40, 60, 46), "legs": [(12, 46, 20, 57), (47, 46, 56, 57)],
                              "back": (14, 9, 54, 28), "post": (12, 9, 18, 40)},
}
# El pack dibuja muebles robustos (tablas gruesas, patas cortas y anchas): se
# respetan las alturas reales pero con grosores generosos.
SEAT_H, SEAT_T, BENCH_D = 0.45, 0.12, 0.42
LEG_W = 0.15

# --- Mesas redondas ---------------------------------------------------------------------
# top: elipse de la tapa en el PNG (cx, cy, rx, ry); rim: franja del canto; leg: recorte de pata.
ROUND_TABLES = {
    "mesa_redonda_01": {"rx": 0.65, "rz": 0.5, "h": 0.75, "top": (44, 26, 35, 17), "rim": (10, 38, 78, 48), "leg": (14, 46, 24, 60)},
    "mesa_redonda_02": {"rx": 0.45, "rz": 0.45, "h": 0.75, "top": (32, 26, 23, 19), "rim": (10, 40, 55, 48), "leg": (14, 46, 22, 54)},
    "mesa_redonda_03": {"rx": 0.7, "rz": 0.5, "h": 0.75, "top": (44, 23, 35, 14), "rim": (10, 32, 78, 42), "leg": (12, 40, 22, 53)},
    "mesa_redonda_pequena": {"rx": 0.35, "rz": 0.35, "h": 0.6, "top": (33, 20, 24, 11), "rim": (10, 26, 56, 34), "leg": (13, 34, 20, 47)},
}

# --- Mesas con mercancía (expositor inclinado) ------------------------------------------
MARKET = {
    "mesa_mercado_con_mercancia": {"W": 1.6, "D": 0.9, "h": 0.8, "goods": (12, 10, 92, 55), "edge": (10, 55, 92, 62),
                                   "legs": [(12, 60, 24, 78), (78, 60, 90, 78)]},
    "mesa_pescaderia": {"W": 2.0, "D": 1.0, "h": 0.8, "goods": (14, 10, 124, 52), "edge": (10, 52, 126, 64),
                        "legs": [(16, 62, 30, 76), (104, 62, 118, 76)]},
}
DISPLAY_RISE = 0.7  # el fondo del expositor queda 0.7 m más alto que el frente (~42°)


def ellipse_top(bm, uvl, png, cx, cz, rx, rz, y, top_px, rim_px, thick, n=20):
    """Tapa elíptica (n-gono) proyectada sobre la elipse del PNG + canto."""
    pcx, pcy, prx, pry = top_px
    pts, uvs = [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        x, z = cx + rx * math.cos(a), cz + rz * math.sin(a)
        pts.append((x, y, z))
        # +Z (frente) = abajo en el PNG
        uvs.append((pcx + prx * math.cos(a), pcy + pry * math.sin(a)))
    face(bm, uvl, png, 0, pts, uvs, (0, 1, 0))
    x0, y0, x1, y1 = rim_px
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
        p = [(cx + rx * math.cos(t), yy, cz + rz * math.sin(t)) for t, yy in ((a, y - thick), (b, y - thick), (b, y), (a, y))]
        u = [x0 + (x1 - x0) * (0.5 + 0.5 * math.cos(t)) for t in (a, b, b, a)]
        face(bm, uvl, png, 0, p, [(u[0], y1), (u[1], y1), (u[2], y0), (u[3], y0)],
             (math.cos((a + b) / 2), 0, math.sin((a + b) / 2)))


def leg(bm, uvl, png, x, z, w, h, rect):
    box(bm, uvl, png, 0, x - w / 2, x + w / 2, 0, h, z + w / 2, z - w / 2, {"front": rect, "side": rect, "top": rect}, skip=("top",))


def build_bench(name, c, bm, uvl, png):
    L, D = c["L"], BENCH_D
    box(bm, uvl, png, 0, -L / 2, L / 2, SEAT_H - SEAT_T, SEAT_H, D / 2, -D / 2, {"front": c["edge"], "side": c["edge"], "top": c["seat"]})
    for (sign, rect) in ((-1, c["legs"][0]), (1, c["legs"][1])):
        x = sign * (L / 2 - 0.2)
        box(bm, uvl, png, 0, x - LEG_W / 2, x + LEG_W / 2, 0, SEAT_H - SEAT_T, D / 2 - 0.04, -D / 2 + 0.04, {"front": rect, "side": rect}, skip=("top",))
    H = SEAT_H
    if "back" in c:
        zb = -D / 2 + 0.05
        box(bm, uvl, png, 0, -L / 2 + 0.06, L / 2 - 0.06, SEAT_H + 0.08, 0.95, zb + 0.04, zb - 0.04, {"front": c["back"], "side": c["post"], "top": c["post"]})
        for sign in (-1, 1):
            x = sign * (L / 2 - 0.04)
            box(bm, uvl, png, 0, x - 0.05, x + 0.05, SEAT_H, 1.0, zb + 0.05, zb - 0.05, {"front": c["post"], "side": c["post"], "top": c["post"]})
        H = 1.0
    info = {"kind": "mueble", "size_m": [L, H, D], "seat_y_m": SEAT_H, "bbox": [-L / 2, L / 2, 0, H, -D / 2, D / 2]}
    return info, [{"type": "box", "center": [0, H / 2, 0], "size": [L, H, D]}]


def build_round(name, c, bm, uvl, png):
    rx, rz, h = c["rx"], c["rz"], c["h"]
    ellipse_top(bm, uvl, png, 0, 0, rx, rz, h, c["top"], c["rim"], 0.1)
    for a in (45, 135, 225, 315):
        t = math.radians(a)
        leg(bm, uvl, png, rx * 0.68 * math.cos(t), rz * 0.68 * math.sin(t), 0.14, h - 0.1, c["leg"])
    info = {"kind": "mueble", "size_m": [rx * 2, h, rz * 2], "table_y_m": h, "bbox": [-rx, rx, 0, h, -rz, rz]}
    return info, [{"type": "box", "center": [0, h / 2, 0], "size": [rx * 1.8, h, rz * 1.8]}]


def build_table_stools(name, bm, uvl, png):
    # Mesa (Ø1.0 m, 0.75 m) + dos taburetes (asiento 0.45 m) a izquierda y detrás a la derecha.
    ellipse_top(bm, uvl, png, 0, 0, 0.5, 0.5, 0.75, (72, 30, 26, 20), (48, 46, 98, 56), 0.1)
    for a in (45, 135, 225, 315):
        t = math.radians(a)
        leg(bm, uvl, png, 0.33 * math.cos(t), 0.33 * math.sin(t), 0.14, 0.65, (70, 56, 78, 70))
    stools = [(-0.85, 0.1, 0.24, (30, 32, 16, 14), (16, 40, 44, 50), (24, 50, 32, 64)),
              # El taburete derecho del PNG está tapado por la mesa y en sombra (salía casi
              # negro): usa la textura del izquierdo, que se ve entero.
              (0.8, -0.35, 0.2, (30, 32, 16, 14), (16, 40, 44, 50), (24, 50, 32, 64))]
    for x, z, r, top, rim, legr in stools:
        # Taburete macizo tipo tocón (como en el PNG): el canto baja hasta el suelo.
        ellipse_top(bm, uvl, png, x, z, r, r, 0.45, top, (rim[0], rim[1], rim[2], legr[3]), 0.45, n=12)
    info = {"kind": "mueble", "size_m": [2.15, 0.75, 1.0], "table_y_m": 0.75, "bbox": [-1.1, 1.05, 0, 0.75, -0.55, 0.5]}
    col = [{"type": "box", "center": [0, 0.375, 0], "size": [0.9, 0.75, 0.9]},
           {"type": "box", "center": [-0.85, 0.225, 0.1], "size": [0.45, 0.45, 0.45]},
           {"type": "box", "center": [0.8, 0.225, -0.35], "size": [0.38, 0.45, 0.38]}]
    return info, col


def build_market(name, c, bm, uvl, png):
    W, D, h = c["W"], c["D"], c["h"]
    hw, hd = W / 2, D / 2
    # Cuerpo de la mesa (tablero) y patas.
    box(bm, uvl, png, 0, -hw, hw, h - 0.08, h, hd, -hd, {"front": c["edge"], "side": c["edge"], "top": c["edge"]})
    for (sign, rect) in ((-1, c["legs"][0]), (1, c["legs"][1])):
        for z in (hd - 0.1, -hd + 0.1):
            leg(bm, uvl, png, sign * (hw - 0.14), z, 0.14, h - 0.08, rect)
    # Expositor inclinado: frente a h+0.05, fondo a h+0.05+DISPLAY_RISE.
    yf, yb = h + 0.05, h + 0.05 + DISPLAY_RISE
    zf, zb = hd - 0.06, -hd + 0.06
    face(bm, uvl, png, 0, [(-hw + 0.04, yf, zf), (hw - 0.04, yf, zf), (hw - 0.04, yb, zb), (-hw + 0.04, yb, zb)],
         rect_uv(c["goods"]), (0, 1, 0.6))
    # Laterales del expositor (triángulos), trasera y listón frontal.
    for sign in (-1, 1):
        x = sign * (hw - 0.04)
        face(bm, uvl, png, 0, [(x, h, zf), (x, h, zb), (x, yb, zb), (x, yf, zf)], rect_uv(c["edge"]), (sign, 0, 0))
    face(bm, uvl, png, 0, [(hw - 0.04, h, zb), (-hw + 0.04, h, zb), (-hw + 0.04, yb, zb), (hw - 0.04, yb, zb)], rect_uv(c["edge"]), (0, 0, -1))
    box(bm, uvl, png, 0, -hw, hw, h, yf + 0.06, hd, hd - 0.06, {"front": c["edge"], "side": c["edge"], "top": c["edge"]})
    H = yb
    info = {"kind": "mueble", "size_m": [W, H, D], "table_y_m": h, "display_tilt_deg": round(math.degrees(math.atan2(DISPLAY_RISE, zf - zb)), 1),
            "bbox": [-hw, hw, 0, H, -hd, hd]}
    return info, [{"type": "box", "center": [0, H / 2, 0], "size": [W, H, D]}]


PIECES = {**{n: ("bench", c) for n, c in BENCHES.items()},
          **{n: ("round", c) for n, c in ROUND_TABLES.items()},
          "mesa_con_taburetes": ("stools", None),
          **{n: ("market", c) for n, c in MARKET.items()}}


def build(name):
    kind, cfg = PIECES[name]
    png = mp.Png(name)
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    if kind == "bench":
        info, col = build_bench(name, cfg, bm, uvl, png)
    elif kind == "round":
        info, col = build_round(name, cfg, bm, uvl, png)
    elif kind == "stools":
        info, col = build_table_stools(name, bm, uvl, png)
    else:
        info, col = build_market(name, cfg, bm, uvl, png)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.materials.append(tp.make_material(name + "_mat", png, alpha=False))
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    info.update({"name": name, "faces": len(mesh.polygons)})
    return obj, info, col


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
        with open(os.path.join(mp.OUT_MODELS, name + ".json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(info, f, indent=1)
        tp.write_scene(info, col)
        if preview:
            tp.render_preview(obj, info, preview)
        print("MUEBLE %-28s caras=%d tam=%s" % (name, info["faces"], [round(v, 2) for v in info["size_m"]]))


if __name__ == "__main__":
    main()
