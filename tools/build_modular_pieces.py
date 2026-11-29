"""Genera piezas MODULARES low-poly (muros, vallas, rejas, portones, pilares) a
partir de los PNG de assets/town_pack/, usándolos como referencia y como textura
(los PNG no se modifican; se empaquetan dentro del GLB).

Uso (Blender en background, desde la raíz del proyecto):
  "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup \
      --python tools/build_modular_pieces.py -- [--only a,b] [--preview DIR]

Salida por pieza:
  assets/models/pueblo_pack/<nombre>.glb     (textura del PNG embebida, filtro Closest)
  assets/models/pueblo_pack/<nombre>.json    (medidas, para escenas y catálogo)
  scenes/props/pueblo/<nombre>.tscn          (StaticBody3D + GLB + colisión de caja)
  DIR/<nombre>.png (con --preview)           (render 3/4 como el PNG, para comparar)

CONVENCIÓN MODULAR (ejes de Godot):
  - Un TRAMO va de x=0 a x=L metros (L redondo: 1, 2, 4, 6), con el pivote en el
    centro de su poste/pilar INICIAL, en el suelo, y el muro centrado en z=0.
  - El tramo incluye su poste inicial y los intermedios, pero NO el final: al
    encadenar tramos (x = 0, L, 2L...) cada poste aparece una sola vez y no hay
    huecos. Para cerrar una tirada se pone un pilar/poste suelto en x = L.
  - Postes intermedios en múltiplos de 0.5 m.
  - Alturas y grosores estándar por tipo (no por PNG: el pack no tiene una escala
    única), así piezas del mismo tipo empalman a la misma altura.

CÓMO SE MODELA (tipo "fill"):
  - solid: cuerpo macizo (caja) entre postes -> muros de piedra / tierra.
  - panel: plano con textura recortada por alpha (double-sided) entre postes ->
    rejas, portones, vallas de tablas y estacas (los huecos del PNG quedan huecos).
  Los postes son cajas. Cada cara se texturiza con el recorte correspondiente del
  PNG: frente = la zona del PNG, tapa = franja superior, lados = franja lateral.
"""
import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "assets", "town_pack")
OUT_MODELS = os.path.join(ROOT, "assets", "models", "pueblo_pack")
OUT_SCENES = os.path.join(ROOT, "scenes", "props", "pueblo")

# Estándares por tipo (metros). body_h: altura del relleno; post_h/post_w: postes;
# thick: grosor del relleno macizo.
TYPES = {
    "piedra":      {"fill": "solid", "body_h": 1.0, "post_h": 1.4, "post_w": 0.5, "thick": 0.45},
    "piedra_baja": {"fill": "panel", "body_h": 0.8, "post_h": 1.0, "post_w": 0.4, "thick": 0.1},
    "tierra":      {"fill": "solid", "body_h": 1.8, "post_h": 1.9, "post_w": 0.4, "thick": 0.5},
    "estacas":     {"fill": "panel", "body_h": 1.2, "post_h": 1.2, "post_w": 0.14, "thick": 0.12},
    "tablas":      {"fill": "panel", "body_h": 0.9, "post_h": 1.05, "post_w": 0.18, "thick": 0.12},
    "reja":        {"fill": "panel", "body_h": 1.45, "post_h": 1.7, "post_w": 0.5, "thick": 0.08},
    "porton":      {"fill": "panel", "body_h": 2.2, "post_h": 2.4, "post_w": 0.6, "thick": 0.08},
    "barrera":     {"fill": "panel", "body_h": 1.25, "post_h": 1.6, "post_w": 0.6, "thick": 0.12},
}

# Piezas: png, tipo, L (m), postes en px del PNG [(x0, x1), ...] incluyendo el
# final (solo para mapear la textura; no se genera). Sin postes = relleno a todo lo ancho.
# kind: "tramo" (por defecto), "pilar" (poste suelto centrado), "esquina".
PIECES = {
    "muro_piedra":            {"type": "piedra", "L": 4, "posts": [(8, 31), (117, 135), (194, 216)]},
    "muro_piedra_bajo":       {"type": "piedra_baja", "L": 1, "posts": [(7, 20), (65, 78)]},
    "muro_piedra_corto":      {"type": "piedra", "L": 2, "posts": [(10, 29), (91, 110)]},
    "muro_piedra_largo":      {"type": "piedra", "L": 6, "posts": [(10, 50), (140, 154), (178, 191), (255, 278)]},
    "muro_piedra_musgo_01":   {"type": "piedra", "L": 4, "posts": [(10, 29), (148, 170)]},
    "muro_piedra_musgo_02":   {"type": "piedra", "L": 4, "posts": [(7, 29), (87, 96), (142, 162)]},
    "muro_piedra_musgo_03":   {"type": "piedra", "L": 4, "posts": [(9, 27), (140, 159)]},
    "segmento_muro_piedra_01": {"type": "piedra", "L": 1, "posts": [], "body_h": 1.3},
    "segmento_muro_piedra_02": {"type": "piedra", "L": 1, "posts": [], "body_h": 1.3},
    "pilar_muro_01":          {"type": "piedra", "kind": "pilar"},
    "pilar_muro_02":          {"type": "piedra", "kind": "pilar"},
    "pilar_muro_03":          {"type": "piedra", "kind": "pilar"},
    "columna_piedra":         {"type": "piedra", "kind": "pilar", "post_w": 1.2, "post_h": 1.6},
    "pared_tierra_01":        {"type": "tierra", "L": 2, "posts": []},
    "pared_tierra_02":        {"type": "tierra", "L": 4, "posts": [(2, 16), (148, 163)]},
    "valla_estacas_corta":    {"type": "estacas", "L": 1, "posts": []},
    "valla_estacas_media":    {"type": "estacas", "L": 1, "posts": []},
    "valla_estacas_larga":    {"type": "estacas", "L": 2, "posts": []},
    "valla_madera_baja":      {"type": "tablas", "L": 2, "posts": [(12, 25), (71, 88)]},
    "valla_madera_con_enredadera": {"type": "tablas", "L": 2, "posts": [(10, 24), (83, 97)]},
    # Esquina: poste de su PNG; los travesaños se toman de valla_madera_baja (en su PNG casi no se ven).
    "valla_madera_esquina":   {"type": "tablas", "kind": "esquina", "L": 1, "posts": [(40, 57)],
                               "fill_png": "valla_madera_baja", "fill_posts": [(12, 25), (71, 88)]},
    "reja_hierro_con_pilares": {"type": "reja", "L": 4, "posts": [(9, 31), (133, 155)]},
    "reja_hierro_corta":      {"type": "reja", "L": 1, "posts": [(6, 27), (46, 66)]},
    "reja_hierro_larga":      {"type": "reja", "L": 4, "posts": [(7, 26), (140, 157)]},
    "porton_hierro":          {"type": "porton", "L": 4, "posts": [(8, 32), (126, 150)]},
    "porton_madera_barrera":  {"type": "barrera", "L": 4, "posts": [(9, 37), (131, 159)]},
}


# --- Análisis del PNG ------------------------------------------------------------

class Png:
    def __init__(self, name):
        self.path = os.path.join(PACK, name + ".png")
        self.img = bpy.data.images.load(self.path, check_existing=True)
        self.img.colorspace_settings.name = "sRGB"
        self.w, self.h = self.img.size
        px = list(self.img.pixels[:])
        # alpha por píxel, filas de ARRIBA hacia abajo
        self.alpha = [[px[((self.h - 1 - y) * self.w + x) * 4 + 3] >= 0.5 for x in range(self.w)] for y in range(self.h)]

    def col_top(self, x):
        for y in range(self.h):
            if self.alpha[y][x]:
                return y
        return self.h

    def bottom(self):
        for y in range(self.h - 1, -1, -1):
            if any(self.alpha[y]):
                return y + 1
        return self.h

    def bbox_x(self):
        xs = [x for x in range(self.w) if self.col_top(x) < self.h]
        return min(xs), max(xs) + 1

    def top_in(self, x0, x1, pct=0.5):
        tops = sorted(self.col_top(x) for x in range(int(x0), int(x1)) if self.col_top(x) < self.h)
        return tops[int(pct * (len(tops) - 1))] if tops else 0

    def uv(self, x, y):
        return (x / self.w, 1.0 - y / self.h)


# --- Geometría -------------------------------------------------------------------
# Ejes de Blender: X = largo, -Y = frente (hacia la cámara de Godot, +Z), Z arriba.

def add_quad(bm, uvl, verts, rect, png, mat_idx, flip_u=False):
    """verts: 4 puntos (abajo-izq, abajo-der, arriba-der, arriba-izq) vistos de frente.
    rect: (x0, y0, x1, y1) en px del PNG (y hacia abajo)."""
    x0, y0, x1, y1 = rect
    if flip_u:
        x0, x1 = x1, x0
    uvs = [png.uv(x0, y1), png.uv(x1, y1), png.uv(x1, y0), png.uv(x0, y0)]
    vs = [bm.verts.new(v) for v in verts]
    f = bm.faces.new(vs)
    f.material_index = mat_idx
    for loop, uv in zip(f.loops, uvs):
        loop[uvl].uv = uv
    return f


def strip(rect, side, frac=0.18):
    x0, y0, x1, y1 = rect
    if side == "top":
        return (x0, y0, x1, y0 + max(2, (y1 - y0) * frac))
    return (x0, y0, x0 + max(2, (x1 - x0) * frac), y1)


# El pack está dibujado en 3/4 (~30° desde arriba): la parte alta de cada objeto en el
# PNG es su cara SUPERIOR vista en escorzo. Esa franja (profundidad_px * sin 30°) va a
# la tapa de la caja y el resto al frente; si no, la tapa se ve dos veces.
TOP_FORESHORTEN = 0.5


def add_box(bm, uvl, xa, xb, depth, height, rect, png, mat_idx, z0=0.0, m_per_px=None):
    """Caja de x=xa..xb, grosor `depth` centrado en y=0, de z0 a z0+height."""
    d = depth / 2
    zt = z0 + height
    x0, y0, x1, y1 = rect
    if m_per_px:
        band = min((depth / m_per_px) * TOP_FORESHORTEN, (y1 - y0) * 0.35)
        top = (x0, y0, x1, y0 + band)
        rect = (x0, y0 + band, x1, y1)
    else:
        top = strip(rect, "top")
    side = strip(rect, "side")
    # frente (-Y) y atrás (+Y, espejado)
    add_quad(bm, uvl, [(xa, -d, z0), (xb, -d, z0), (xb, -d, zt), (xa, -d, zt)], rect, png, mat_idx)
    add_quad(bm, uvl, [(xb, d, z0), (xa, d, z0), (xa, d, zt), (xb, d, zt)], rect, png, mat_idx)
    # tapa
    add_quad(bm, uvl, [(xa, -d, zt), (xb, -d, zt), (xb, d, zt), (xa, d, zt)], top, png, mat_idx)
    # lados
    add_quad(bm, uvl, [(xa, d, z0), (xa, -d, z0), (xa, -d, zt), (xa, d, zt)], side, png, mat_idx)
    add_quad(bm, uvl, [(xb, -d, z0), (xb, d, z0), (xb, d, zt), (xb, -d, zt)], side, png, mat_idx)


def add_panel(bm, uvl, xa, xb, height, rect, png, mat_idx, y=0.0, z0=0.0):
    add_quad(bm, uvl, [(xa, y, z0), (xb, y, z0), (xb, y, z0 + height), (xa, y, z0 + height)], rect, png, mat_idx)


def make_material(name, png, double_sided):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = png.img
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    # Alpha recortado (glTF MASK): Math Round sobre el alpha.
    rnd = nt.nodes.new("ShaderNodeMath")
    rnd.operation = "ROUND"
    nt.links.new(tex.outputs["Alpha"], rnd.inputs[0])
    nt.links.new(rnd.outputs[0], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = 0.0
    bsdf.inputs["Roughness"].default_value = 0.9
    mat.use_backface_culling = not double_sided
    return mat


# --- Construcción de una pieza -----------------------------------------------------

def build_piece(name, spec):
    cfg = dict(TYPES[spec["type"]])
    cfg.update({k: v for k, v in spec.items() if k in ("body_h", "post_h", "post_w", "thick")})
    kind = spec.get("kind", "tramo")
    png = Png(name)
    bottom = png.bottom()
    bm = bmesh.new()
    uvl = bm.loops.layers.uv.new("UVMap")
    mats = [make_material(name + "_solido", png, False), make_material(name + "_panel", png, True)]
    fill_mat = 0 if cfg["fill"] == "solid" else 1
    pw, ph = cfg["post_w"], cfg["post_h"]

    if kind == "pilar":
        bx0, bx1 = png.bbox_x()
        rect = (bx0, png.top_in(bx0, bx1, 0.2), bx1, bottom)
        add_box(bm, uvl, -pw / 2, pw / 2, pw, ph, rect, png, 0, m_per_px=pw / (bx1 - bx0))
        L, H, T = 0.0, ph, pw
    else:
        L = float(spec["L"])
        posts = spec.get("posts", [])
        # El relleno puede tomar la textura de otro PNG (esquina: travesaños de valla_madera_baja).
        fpng = Png(spec["fill_png"]) if spec.get("fill_png") else png
        fposts = spec.get("fill_posts", posts)
        if fpng is not png:
            mats += [make_material(name + "_relleno_solido", fpng, False), make_material(name + "_relleno_panel", fpng, True)]
            fill_mat += 2
        fbottom = fpng.bottom()
        if len(fposts) >= 2:
            fill_x0 = (fposts[0][0] + fposts[0][1]) / 2
            fill_x1 = (fposts[-1][0] + fposts[-1][1]) / 2
        else:
            fill_x0, fill_x1 = fpng.bbox_x()
        scale = L / (fill_x1 - fill_x0)  # m por px horizontal
        # Relleno: tope = mediana (macizo) o cuartil (panel) de los tops fuera de los postes.
        inner = [x for x in range(int(fill_x0), int(fill_x1)) if not any(a <= x < b for a, b in fposts)]
        tops = sorted(fpng.col_top(x) for x in inner if fpng.col_top(x) < fpng.h) or [0]
        fill_top = tops[len(tops) // 4] if cfg["fill"] == "panel" else tops[len(tops) // 2]
        fill_rect = (fill_x0, fill_top, fill_x1, fbottom)
        if cfg["fill"] == "solid":
            add_box(bm, uvl, 0.0, L, cfg["thick"], cfg["body_h"], fill_rect, fpng, fill_mat, m_per_px=scale)
        else:
            add_panel(bm, uvl, 0.0, L, cfg["body_h"], fill_rect, fpng, fill_mat)
        # Postes: todos menos el último (lo pone el tramo siguiente o un pilar suelto).
        # En la esquina el único poste es el de la esquina (x=0).
        post_list = posts if kind == "esquina" else (posts[:-1] if len(posts) >= 2 else [])
        first_top = png.top_in(*post_list[0], 0.2) if post_list else 0
        for i, (a, b) in enumerate(post_list):
            c = (a + b) / 2
            x = 0.0 if kind == "esquina" else round(((c - fill_x0) * scale) * 2) / 2  # múltiplos de 0.5 m
            top_px = png.top_in(a, b, 0.2)
            rect = (a, top_px, b, bottom)
            w, h = pw, ph
            if i > 0:
                # Postes intermedios: ancho y alto proporcionales al PNG (suelen ser
                # remates decorativos más finos y bajos que los pilares de los extremos).
                w = min(pw, max(0.2, (b - a) * scale))
                h = max(cfg["body_h"] + 0.1, ph * (bottom - top_px) / max(1, bottom - first_top))
            add_box(bm, uvl, x - w / 2, x + w / 2, w, h, rect, png, 0, m_per_px=w / (b - a))
        if kind == "esquina":
            # Segundo lado hacia atrás (-Z en Godot = +Y en Blender), compartiendo el poste.
            geom_side = bmesh.new()
            uvl2 = geom_side.loops.layers.uv.new("UVMap")
            add_panel(geom_side, uvl2, 0.0, L, cfg["body_h"], fill_rect, fpng, fill_mat)
            geom_side.transform(Matrix.Rotation(math.radians(90), 4, "Z"))
            tmp = bpy.data.meshes.new("tmp")
            geom_side.to_mesh(tmp)
            geom_side.free()
            bm.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        H = max(cfg["body_h"], ph if posts else 0)
        T = max(cfg["thick"], pw if posts else 0)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for m in mats:
        mesh.materials.append(m)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj, {"name": name, "kind": kind, "type": spec["type"], "length_m": L, "height_m": H,
                 "thickness_m": T, "post_w": pw, "fill": cfg["fill"], "faces": len(mesh.polygons)}


def export(obj, name):
    os.makedirs(OUT_MODELS, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT_MODELS, name + ".glb"), export_format="GLB",
                              use_selection=True, export_yup=True, export_image_format="AUTO",
                              export_materials="EXPORT", export_texcoords=True, export_normals=True)


def write_scene(info):
    name = info["name"]
    L, H, T = info["length_m"], info["height_m"], info["thickness_m"]
    if info["kind"] == "pilar":
        cx, cz, sx, sz = 0.0, 0.0, T, T
    elif info["kind"] == "esquina":
        cx, cz, sx, sz = L / 2, 0.0, L + 0.2, 0.2  # lado X; el lado Z va en otra forma
    else:
        cx, cz, sx, sz = L / 2, 0.0, L, max(T, 0.2)
    shapes = [f'[sub_resource type="BoxShape3D" id="Box"]\nsize = Vector3({sx:.3f}, {H:.3f}, {sz:.3f})\n']
    nodes = [f'[node name="CollisionShape3D" type="CollisionShape3D" parent="."]\n'
             f'transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {cx:.3f}, {H / 2:.3f}, {cz:.3f})\nshape = SubResource("Box")\n']
    if info["kind"] == "esquina":
        shapes.append(f'[sub_resource type="BoxShape3D" id="Box2"]\nsize = Vector3(0.2, {H:.3f}, {L:.3f})\n')
        nodes.append(f'[node name="CollisionShape3D2" type="CollisionShape3D" parent="."]\n'
                     f'transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, {H / 2:.3f}, {-L / 2:.3f})\nshape = SubResource("Box2")\n')
    pascal = "".join(p.capitalize() for p in name.split("_"))
    text = (f'[gd_scene format=3]\n\n[ext_resource type="PackedScene" path="res://assets/models/pueblo_pack/{name}.glb" id="1_model"]\n\n'
            + "\n".join(shapes) + f'\n[node name="{pascal}" type="StaticBody3D"]\n\n'
            f'[node name="Model" parent="." instance=ExtResource("1_model")]\n\n' + "\n".join(nodes))
    os.makedirs(OUT_SCENES, exist_ok=True)
    with open(os.path.join(OUT_SCENES, name + ".tscn"), "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def render_preview(obj, info, out_dir):
    """Render 3/4 parecido al ángulo del pack (cámara ortográfica, ~30° desde arriba)."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "TEXTURE"
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = 600, 300
    for o in sc.objects:
        o.hide_render = o is not obj and o.type == "MESH"
    cam_data = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cam_data)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam_data.type = "ORTHO"
    L = max(info["length_m"], info["thickness_m"])
    cam_data.ortho_scale = max(L + 1.2, info["height_m"] * 2.3)
    center = Vector((info["length_m"] / 2, 0, info["height_m"] / 2))
    pitch = math.radians(28)
    cam.location = center + Vector((0, -math.cos(pitch), math.sin(pitch))) * 20
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    os.makedirs(out_dir, exist_ok=True)
    sc.render.filepath = os.path.join(out_dir, info["name"] + ".png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only, preview = None, None
    i = 0
    while i < len(argv):
        if argv[i] == "--only":
            only = set(argv[i + 1].split(","))
        elif argv[i] == "--preview":
            preview = argv[i + 1]
        i += 2
    for name, spec in PIECES.items():
        if only and name not in only:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        obj, info = build_piece(name, spec)
        export(obj, name)
        with open(os.path.join(OUT_MODELS, name + ".json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(info, f, indent=1)
        write_scene(info)
        if preview:
            render_preview(obj, info, preview)
        print("PIEZA %-28s L=%.1f H=%.2f T=%.2f caras=%d" % (name, info["length_m"], info["height_m"], info["thickness_m"], info["faces"]))


if __name__ == "__main__":
    main()
