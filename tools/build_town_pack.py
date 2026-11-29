"""Genera los assets del pack del pueblo (assets/town_pack) para Godot.

Uso (Python 3 con Pillow y numpy, desde la raíz del proyecto):
    python tools/build_town_pack.py            # todo
    python tools/build_town_pack.py sprites    # solo sprites 2D
    python tools/build_town_pack.py models     # solo escenas de modelos 3D (desde los .report.json)
    python tools/build_town_pack.py floors     # solo texturas de suelo
    python tools/build_town_pack.py catalog    # solo scenes/catalogo_assets.tscn

Después: Godot --headless --path . --import

Qué hace:
- sprites: copia los PNG elegidos a assets/sprites/pueblo/ quitando fondo blanco
  conectado al borde (si lo hay), y crea scenes/props/pueblo/sprites/<nombre>.tscn:
  Sprite3D (billboard Y, nearest, alpha cut -> proyecta sombra, shaded), pivote en
  la base (offset calculado del bbox opaco), escala por CATEGORÍA (altura real de un
  sprite de referencia; todos los de la categoría comparten m/px, así conservan su
  tamaño relativo), colisión simple opcional y OmniLight cálida en los faroles.
  Ojo: el pack dibuja los objetos pequeños muy grandes respecto a los edificios (una
  vasija mide casi lo que una puerta), por eso no se usa una escala única.
- models: escenas scenes/props/pueblo/<modelo>.tscn para los .glb ya optimizados con
  tools/optimize_model.py (lee <modelo>.report.json: tamaño y huella de paredes).
- floors: recorta la cara superior de suelo_*.png (y agua/orilla de orilla_agua.png),
  la hace repetible sin costuras y crea un StandardMaterial3D (.tres) con UV triplanar
  en coordenadas del mundo (1 repetición = ancho_px * FLOOR_M_PER_PX metros).
- catalog: scenes/catalogo_assets.tscn con todo ordenado por categoría, etiquetas y
  el héroe (estatua de referencia + jugador controlable).
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PACK = os.path.join(ROOT, "assets", "town_pack")
SPRITES_OUT = os.path.join(ROOT, "assets", "sprites", "pueblo")
SPRITE_SCENES = os.path.join(ROOT, "scenes", "props", "pueblo", "sprites")
MODEL_SCENES = os.path.join(ROOT, "scenes", "props", "pueblo")
MODELS_DIR = os.path.join(ROOT, "assets", "models", "pueblo")
FLOORS_OUT = os.path.join(ROOT, "assets", "textures", "suelos")

HERO_PIXEL_SIZE = 1.65 / 46  # m/px del héroe (character_height / body_height_px)

# --- Sprites 2D ----------------------------------------------------------------
# prefijo -> (sprite de referencia, altura real en m de su parte opaca, colisión, extras)
# colisión: None o (radio, alto) de un cilindro.
SPRITE_CATEGORIES = [
    ("arbol_", "arbol_01", 5.5, (0.35, 2.0), {"occluder": True}),
    ("arbusto", "arbusto", 0.9, None, {}),
    ("flores_", "flores_blancas_01", 0.45, None, {}),
    ("macetero_flores_", "macetero_flores_01", 0.75, (0.3, 0.7), {}),
    ("vasija_", "vasija_01", 0.75, (0.3, 0.75), {}),
    ("cesta_con_verduras_", "cesta_con_verduras_01", 0.7, (0.25, 0.6), {}),
    ("taburete_", "taburete_01", 0.55, (0.22, 0.5), {}),
    ("silla_madera", "silla_madera", 1.0, (0.25, 0.9), {}),
    ("estanteria_mercancia_", "estanteria_mercancia_01", 2.0, (0.55, 2.0), {}),
    ("tablon_anuncios", "tablon_anuncios", 2.0, (0.5, 2.0), {}),
    ("farol_", "farol_01", 3.2, (0.15, 3.0), {"light": True}),
    ("estandarte_", "estandarte_rojo", 3.0, (0.15, 3.0), {}),
    ("estatua_", "estatua_encapuchada", 3.4, (0.5, 3.0), {}),
    ("linterna_piedra_", "linterna_piedra_01", 1.5, (0.3, 1.5), {}),
    ("pilar_piedra", "pilar_piedra", 2.2, (0.3, 2.2), {}),
    ("poste_madera", "poste_madera", 1.3, (0.12, 1.3), {}),
    # Puesto rojo: el .glb de TRELLIS salió roto (solo el toldo); se usa el PNG.
    ("puesto_mercado_rojo", "puesto_mercado_rojo", 2.6, None, {"box": (2.4, 1.1, 1.2)}),
]

# --- Modelos 3D ------------------------------------------------------------------
# nombre -> tipo ("edificio": colisión de paredes de hasta 4 m + proxy de oclusión;
# "objeto": colisión de la huella a media altura).
MODELS_3D = {
    "iglesia": "edificio", "casa_entramado_3_pisos": "edificio", "casa_entramado_grande": "edificio",
    "casa_piedra_techo_azul": "edificio", "castillo_con_torre": "edificio", "tienda_con_toldo": "edificio",
    "pozo_piedra": "objeto", "carreta": "objeto", "puesto_mercado_azul": "objeto",
}
# Mismo ajuste de material que casa_comun / casa_carreta.
PROP_MATERIAL = {
    "brightness": "1.12", "saturation": "1.2", "contrast": "1.06",
    "tint": "Color(1, 0.96, 0.9, 1)", "roughness": "0.9", "specular": "0.25",
}
# Correcciones de material por modelo (sobre PROP_MATERIAL), medidas contra el PNG
# del pack: la carreta salió rojiza (tono 9° vs 30° del PNG) y ya bastante saturada.
MATERIAL_OVERRIDES = {
    "carreta": {"hue_shift": "0.05", "saturation": "0.8", "brightness": "0.85", "specular": "0.15", "roughness": "0.95"},
}

# --- Suelos ------------------------------------------------------------------------
FLOOR_M_PER_PX = 0.03
# nombre de salida -> (png de origen, recorte (x0, y0, x1, y1) de la cara superior, ejes repetibles)
FLOORS = {
    "suelo_adoquin_01": ("suelo_adoquin_01", (12, 10, 110, 100), "xy"),
    "suelo_adoquin_02": ("suelo_adoquin_02", (12, 10, 113, 90), "xy"),
    "suelo_adoquin_03": ("suelo_adoquin_03", (10, 8, 111, 88), "xy"),
    "suelo_adoquin_con_cesped": ("suelo_adoquin_con_cesped", (10, 8, 107, 90), "xy"),
    "suelo_arena": ("suelo_arena", (10, 8, 95, 88), "xy"),
    "suelo_cesped_01": ("suelo_cesped_01", (12, 10, 113, 68), "xy"),
    "suelo_cesped_02": ("suelo_cesped_02", (10, 8, 109, 103), "xy"),
    "suelo_cesped_03": ("suelo_cesped_03", (12, 10, 113, 105), "xy"),
    "suelo_tierra_01": ("suelo_tierra_01", (10, 10, 95, 103), "xy"),
    "suelo_tierra_02": ("suelo_tierra_02", (12, 10, 119, 147), "xy"),
    "suelo_tierra_borde_piedra": ("suelo_tierra_borde_piedra", (10, 10, 107, 100), "xy"),
    # orilla_agua es una pieza de esquina: se sacan agua (repetible en X e Y) y una
    # franja de orilla césped -> piedras -> agua (repetible solo en X).
    "agua": ("orilla_agua", (100, 100, 198, 146), "xy"),
    "orilla_agua": ("orilla_agua", (14, 8, 92, 145), "x"),
}

PIXEL_ART_IMPORT_MIPMAPS = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=0
mipmaps/generate=true
detect_3d/compress_to=0
"""


def rel(path):
    return "res://" + os.path.relpath(path, ROOT).replace(os.sep, "/")


def pascal(name):
    return "".join(p.capitalize() for p in name.split("_"))


def fmt(v):
    return ("%.4f" % v).rstrip("0").rstrip(".") if abs(v) > 1e-9 else "0"


# ==================================================================================
# Sprites
# ==================================================================================

def remove_white_background(rgba):
    """Pone alpha 0 a los píxeles casi blancos conectados al borde de la imagen o a
    zonas transparentes (fondo blanco / halo blanco). Devuelve cuántos quitó."""
    h, w, _ = rgba.shape
    rgb = rgba[..., :3].astype(int)
    alpha = rgba[..., 3]
    whiteish = (rgb.min(axis=2) > 232) & ((rgb.max(axis=2) - rgb.min(axis=2)) < 20) & (alpha > 0)
    if not whiteish.any():
        return 0
    seeds = np.zeros((h, w), bool)
    seeds[0, :] = seeds[-1, :] = True
    seeds[:, 0] = seeds[:, -1] = True
    transparent = alpha == 0
    # Semillas: píxeles blanquecinos en el borde o tocando transparencia.
    near_transparent = np.zeros((h, w), bool)
    t = np.pad(transparent, 1, constant_values=True)
    for dy, dx in ((0, 1), (2, 1), (1, 0), (1, 2)):
        near_transparent |= t[dy:dy + h, dx:dx + w]
    frontier = whiteish & (seeds | near_transparent)
    mask = frontier.copy()
    while frontier.any():
        g = np.pad(frontier, 1)
        grow = g[:-2, 1:-1] | g[2:, 1:-1] | g[1:-1, :-2] | g[1:-1, 2:]
        frontier = grow & whiteish & ~mask
        mask |= frontier
    rgba[mask, 3] = 0
    return int(mask.sum())


def sprite_category(name):
    for prefix, ref, height, coll, extra in SPRITE_CATEGORIES:
        if name == prefix or name.startswith(prefix):
            return prefix, ref, height, coll, extra
    return None


def opaque_bbox(path):
    a = np.array(Image.open(path).convert("RGBA"))[..., 3] >= 128
    ys, xs = np.nonzero(a)
    return xs.min(), xs.max() + 1, ys.min(), ys.max() + 1, a.shape[1], a.shape[0]


def build_sprites():
    os.makedirs(SPRITES_OUT, exist_ok=True)
    os.makedirs(SPRITE_SCENES, exist_ok=True)
    names = sorted(f[:-4] for f in os.listdir(PACK) if f.endswith(".png") and not f.startswith("_"))
    chosen = [n for n in names if sprite_category(n) and not n.startswith("suelo_")]
    # m/px por categoría, desde el sprite de referencia.
    scale = {}
    for prefix, ref, height, _, _ in SPRITE_CATEGORIES:
        x0, x1, y0, y1, _, _ = opaque_bbox(os.path.join(PACK, ref + ".png"))
        scale[prefix] = height / (y1 - y0)
    info = {}
    for n in chosen:
        prefix, ref, height, coll, extra = sprite_category(n)
        img = np.array(Image.open(os.path.join(PACK, n + ".png")).convert("RGBA"))
        removed = remove_white_background(img)
        out_png = os.path.join(SPRITES_OUT, n + ".png")
        Image.fromarray(img).save(out_png)
        x0, x1, y0, y1, w, h = opaque_bbox(out_png)
        px = scale[prefix]
        info[n] = {
            "pixel_size": px, "width_m": (x1 - x0) * px, "height_m": (y1 - y0) * px,
            "offset": ((w / 2.0) - (x0 + x1) / 2.0, y1 - h / 2.0), "white_removed": removed,
        }
        write_sprite_scene(n, info[n], coll, extra)
    with open(os.path.join(SPRITE_SCENES, "_sprites.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=1)
    removed = {k: v["white_removed"] for k, v in info.items() if v["white_removed"]}
    print("sprites: %d escenas; m/px por categoría: %s" % (
        len(info), ", ".join("%s=%.4f" % (k.rstrip("_"), v) for k, v in scale.items())))
    print("  fondo blanco quitado: %s" % (removed if removed else "ninguno (todos venían con transparencia)"))
    return info


def write_sprite_scene(name, inf, coll, extra):
    out = os.path.join(SPRITE_SCENES, name + ".tscn")
    ext = ['[ext_resource type="Texture2D" path="%s" id="1_tex"]' % rel(os.path.join(SPRITES_OUT, name + ".png"))]
    sub, nodes = [], []
    ox, oy = inf["offset"]
    nodes.append('[node name="%s" type="Node3D"]\n' % pascal(name))
    nodes.append(
        '[node name="Sprite" type="Sprite3D" parent="."]\n'
        'offset = Vector2(%s, %s)\npixel_size = %s\nbillboard = 2\nshaded = true\n'
        'alpha_cut = 1\ntexture_filter = 0\ntexture = ExtResource("1_tex")\n' % (fmt(ox), fmt(oy), fmt(inf["pixel_size"])))
    if coll or "box" in extra:
        nodes.append('[node name="Collision" type="StaticBody3D" parent="."]\ncollision_mask = 0\n')
        if "box" in extra:
            bx, by, bz = extra["box"]
            sub.append('[sub_resource type="BoxShape3D" id="Shape"]\nsize = Vector3(%s, %s, %s)\n' % (bx, by, bz))
            cy = by / 2
        else:
            r, hh = coll
            sub.append('[sub_resource type="CylinderShape3D" id="Shape"]\nheight = %s\nradius = %s\n' % (hh, r))
            cy = hh / 2
        nodes.append('[node name="CollisionShape3D" type="CollisionShape3D" parent="Collision"]\n'
                     'transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, %s, 0)\nshape = SubResource("Shape")\n' % fmt(cy))
    if extra.get("light"):
        # Luz a la altura de la linterna (85% de la altura), sin sombras: el propio
        # sprite está en el plano de la luz y taparía un cono (ver faroles en CLAUDE.md).
        nodes.append('[node name="Light" type="OmniLight3D" parent="."]\n'
                     'transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, %s, 0.2)\n'
                     'light_color = Color(1, 0.6, 0.27, 1)\nlight_energy = 2.5\nlight_volumetric_fog_energy = 1.5\n'
                     'omni_range = 7.0\nomni_attenuation = 1.4\n' % fmt(inf["height_m"] * 0.85))
    if extra.get("occluder"):
        h = inf["height_m"]
        sub.append('[sub_resource type="BoxShape3D" id="Occ"]\nsize = Vector3(%s, %s, %s)\n' % (
            fmt(inf["width_m"] * 0.8), fmt(h * 0.6), fmt(inf["width_m"] * 0.8)))
        nodes.append('[node name="CameraOccluder" type="StaticBody3D" parent="." groups=["camera_occluder_proxy"]]\n'
                     'collision_layer = 8\ncollision_mask = 0\n')
        nodes.append('[node name="CollisionShape3D" type="CollisionShape3D" parent="CameraOccluder"]\n'
                     'transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, %s, 0)\nshape = SubResource("Occ")\n' % fmt(h * 0.65))
    text = "[gd_scene format=3]\n\n" + "\n".join(ext) + "\n\n" + "\n".join(sub) + ("\n" if sub else "") + "\n".join(nodes)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


# ==================================================================================
# Modelos 3D
# ==================================================================================

def build_models():
    os.makedirs(MODEL_SCENES, exist_ok=True)
    out = {}
    for name, kind in MODELS_3D.items():
        rep_path = os.path.join(MODELS_DIR, name + ".report.json")
        if not os.path.exists(rep_path):
            print("  falta %s (corre optimize_model.py antes)" % rep_path)
            continue
        rep = json.load(open(rep_path, encoding="utf-8"))
        w, h, d = rep["size_godot_m"]
        fp = rep["walls_footprint_godot"]
        fx, fz = fp["size_xz"]
        cx, _, cz = fp["center"]
        if kind == "edificio":
            ch = min(4.0, h * 0.6)
            box = (fx * 0.92, ch, fz * 0.92)
        else:
            ch = min(h * 0.7, 2.0)
            box = (fx * 0.85, ch, fz * 0.85)
        params = dict(PROP_MATERIAL, **MATERIAL_OVERRIDES.get(name, {}))
        mat = "\n".join("shader_parameter/%s = %s" % kv for kv in params.items())
        text = f'''[gd_scene format=3]

[ext_resource type="PackedScene" path="{rel(os.path.join(MODELS_DIR, name + '.glb'))}" id="1_model"]
[ext_resource type="Shader" path="res://shaders/prop_hd2d.gdshader" id="2_shader"]
[ext_resource type="Texture2D" path="{rel(os.path.join(MODELS_DIR, name + '_albedo.png'))}" id="3_albedo"]
[ext_resource type="Script" path="res://scripts/props/model_prop.gd" id="4_prop"]

[sub_resource type="ShaderMaterial" id="Mat"]
render_priority = 0
shader = ExtResource("2_shader")
shader_parameter/albedo_texture = ExtResource("3_albedo")
{mat}

[sub_resource type="BoxShape3D" id="Box_body"]
size = Vector3({fmt(box[0])}, {fmt(box[1])}, {fmt(box[2])})

[sub_resource type="BoxShape3D" id="Box_occluder"]
size = Vector3({fmt(w * 0.95)}, {fmt(h * 0.95)}, {fmt(d * 0.95)})

[node name="{pascal(name)}" type="StaticBody3D"]
script = ExtResource("4_prop")
material = SubResource("Mat")

[node name="Model" parent="." instance=ExtResource("1_model")]

[node name="Body" type="CollisionShape3D" parent="."]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {fmt(cx)}, {fmt(box[1] / 2)}, {fmt(cz)})
shape = SubResource("Box_body")

[node name="CameraOccluder" type="StaticBody3D" parent="." groups=["camera_occluder_proxy"]]
collision_layer = 8
collision_mask = 0

[node name="CollisionShape3D" type="CollisionShape3D" parent="CameraOccluder"]
transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, {fmt(h * 0.5)}, 0)
shape = SubResource("Box_occluder")
'''
        with open(os.path.join(MODEL_SCENES, name + ".tscn"), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        out[name] = {"width_m": w, "height_m": h, "depth_m": d}
        print("  %-24s %5.1f x %5.1f x %5.1f m  colisión %.1f x %.1f x %.1f" % (name, w, h, d, *box))
    return out


# ==================================================================================
# Suelos
# ==================================================================================

def make_seamless(a, axes, band=0.25):
    """Mezcla la imagen con una copia desplazada media vuelta solo en una franja junto
    a los bordes (el centro queda intacto): los bordes pasan a ser contenido interior,
    continuo al envolver."""
    a = a.astype(np.float32)
    for axis in ({"x": 1, "y": 0}[c] for c in axes):
        n = a.shape[axis]
        rolled = np.roll(a, n // 2, axis=axis)
        t = np.arange(n) / (n - 1)
        edge = np.minimum(t, 1 - t) / band  # 0 en el borde, >=1 lejos
        w = np.clip(edge, 0, 1)
        w = w * w * (3 - 2 * w)  # smoothstep
        shape = [1, 1, 1]
        shape[axis] = n
        w = w.reshape(shape)
        a = a * w + rolled * (1 - w)
    return np.clip(a, 0, 255).astype(np.uint8)


def build_floors():
    os.makedirs(FLOORS_OUT, exist_ok=True)
    out = {}
    for name, (src, box, axes) in FLOORS.items():
        im = Image.open(os.path.join(PACK, src + ".png")).convert("RGBA").crop(box)
        rgb = np.array(im)[..., :3]
        seamless = make_seamless(rgb, axes)
        png = os.path.join(FLOORS_OUT, name + ".png")
        Image.fromarray(seamless, "RGB").save(png)
        with open(png + ".import", "w", encoding="utf-8", newline="\n") as f:
            f.write(PIXEL_ART_IMPORT_MIPMAPS)
        tile_w = seamless.shape[1] * FLOOR_M_PER_PX
        tile_h = seamless.shape[0] * FLOOR_M_PER_PX
        water = name == "agua"
        mat = f'''[gd_resource type="StandardMaterial3D" format=3]

[ext_resource type="Texture2D" path="{rel(png)}" id="1_tex"]

[resource]
albedo_texture = ExtResource("1_tex")
roughness = {"0.2" if water else "0.95"}
metallic_specular = {"0.6" if water else "0.3"}
texture_filter = 4
uv1_scale = Vector3({fmt(1 / tile_w)}, {fmt(1 / tile_h)}, {fmt(1 / tile_h)})
uv1_triplanar = true
uv1_world_triplanar = true
'''
        with open(os.path.join(FLOORS_OUT, name + ".tres"), "w", encoding="utf-8", newline="\n") as f:
            f.write(mat)
        out[name] = (tile_w, tile_h, axes)
        print("  %-26s %3dx%-3d px -> repetición %.2f x %.2f m (%s)" % (name, seamless.shape[1], seamless.shape[0], tile_w, tile_h,
                                                                     "X e Y" if axes == "xy" else "solo X"))
    return out


# ==================================================================================
# Catálogo
# ==================================================================================

class Scene:
    def __init__(self):
        self.ext, self.sub, self.nodes, self._ids = [], [], [], {}

    def res(self, kind, path):
        if path not in self._ids:
            self._ids[path] = "%d_r" % (len(self._ids) + 1)
            self.ext.append('[ext_resource type="%s" path="%s" id="%s"]' % (kind, path, self._ids[path]))
        return self._ids[path]

    def text(self):
        return "[gd_scene format=3]\n\n" + "\n".join(self.ext) + "\n\n" + "\n".join(self.sub) + "\n" + "\n".join(self.nodes)


def T(x=0.0, y=0.0, z=0.0, rot_y=0.0):
    c, s = math.cos(math.radians(rot_y)), math.sin(math.radians(rot_y))
    return "Transform3D(%s, 0, %s, 0, 1, 0, %s, 0, %s, %s, %s, %s)" % (fmt(c), fmt(-s), fmt(s), fmt(c), fmt(x), fmt(y), fmt(z))


def label(sc, parent, name, text, x, y, z, size=32, color="Color(1, 0.96, 0.85, 1)"):
    sc.nodes.append(
        f'[node name="{name}" type="Label3D" parent="{parent}"]\ntransform = {T(x, y, z)}\n'
        f'pixel_size = 0.01\nbillboard = 1\ncast_shadow = 0\nmodulate = {color}\noutline_modulate = Color(0.1, 0.06, 0.03, 1)\n'
        f'text = "{text}"\nfont_size = {size}\noutline_size = {max(6, size // 5)}\n')


def load_modular_pieces():
    d = os.path.join(ROOT, "assets", "models", "pueblo_pack")
    if not os.path.isdir(d):
        return {}
    out = {}
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            info = json.load(open(os.path.join(d, f), encoding="utf-8"))
            out[info["name"]] = info
    return out


def build_terrain_example(sc, terr, ox, oz):
    """Ejemplo combinado: acantilado de 2 m + escalera larga, plataforma de dos
    niveles con escaleras de 1 m, pendiente y un arroyo con los dos puentes.
    Las posiciones siguen las convenciones de build_terrain_pieces.py."""
    node = "EjemploTerreno"
    sc.nodes.append(f'[node name="{node}" type="Node3D" parent="."]\ntransform = {T(ox, 0, oz)}\n')
    label(sc, node, "Titulo", "Ejemplo: acantilado + escaleras + plataforma + pendiente + arroyo con puentes", -2.0, 4.0, 2.0, 56)

    def put(name, x, y, z, tag):
        res = sc.res("PackedScene", "res://scenes/props/pueblo/%s.tscn" % name)
        sc.nodes.append(f'[node name="{tag}" parent="{node}" instance=ExtResource("{res}")]\ntransform = {T(x, y, z)}\n')

    for i in range(3):  # acantilado de 12 m (3 tramos de 4 m), 2 m de alto
        put("borde_cesped_acantilado", 4.0 * i, 0, 0, "Acantilado%d" % i)
    run2 = terr["escalera_piedra_larga_01"]["run_m"]
    put("escalera_piedra_larga_01", 6.0, 0, run2, "EscaleraAcantilado")   # sube 2 m hasta el borde
    put("plataforma_cesped_dos_niveles", 15.0, 0, 0, "Plataforma")
    run1 = terr["escalera_piedra_01"]["run_m"]
    put("escalera_piedra_01", 17.0, 0, run1, "EscaleraNivel1")            # suelo -> nivel 1 m
    put("escalera_piedra_02", 18.5, 1.0, -2.5 + run1, "EscaleraNivel2")  # nivel 1 m -> 2 m
    put("pendiente_cesped", 21.0, 0, -1.5, "Pendiente")                   # alta (1 m) contra la plataforma
    # Arroyo de 4 m (x 31..35) a lo largo de Z, con los dos puentes de 6 m cruzándolo.
    water = sc.res("Material", "res://assets/textures/suelos/agua.tres")
    sc.sub.append('[sub_resource type="PlaneMesh" id="Arroyo"]\nsize = Vector2(4, 18)\n')
    sc.nodes.append(f'[node name="Arroyo" type="MeshInstance3D" parent="{node}"]\ntransform = {T(33.0, 0.03, -3.0)}\n'
                    f'mesh = SubResource("Arroyo")\nmaterial_override = ExtResource("{water}")\n')
    put("puente_madera", 30.0, 0, 2.0, "PuenteMadera")
    put("puente_piedra", 30.0, 0, -6.0, "PuentePiedra")


def build_catalog(sprites, models, floors):
    sc = Scene()
    env = sc.res("Environment", "res://resources/hd2d_environment.tres")
    light_script = sc.res("Script", "res://scripts/levels/hd2d_lighting.gd")
    player = sc.res("PackedScene", "res://scenes/player/player.tscn")
    cam = sc.res("PackedScene", "res://scenes/camera/octopath_camera.tscn")
    vig = sc.res("PackedScene", "res://scenes/ui/vignette.tscn")
    hero_frames = sc.res("SpriteFrames", "res://resources/hero_frames.tres")
    grass = sc.res("Material", "res://assets/textures/suelos/suelo_cesped_02.tres")
    sc.sub.append('[sub_resource type="PlaneMesh" id="Ground_mesh"]\nmaterial = ExtResource("%s")\nsize = Vector2(170, 220)\n' % grass)
    sc.sub.append('[sub_resource type="BoxShape3D" id="Ground_shape"]\nsize = Vector3(170, 1, 220)\n')
    sc.sub.append('[sub_resource type="PlaneMesh" id="Swatch"]\nsize = Vector2(4, 4)\n')
    sc.nodes.append('[node name="CatalogoAssets" type="Node3D"]\n')
    sc.nodes.append(f'[node name="WorldEnvironment" type="WorldEnvironment" parent="."]\nenvironment = ExtResource("{env}")\n')
    sc.nodes.append('[node name="Sun" type="DirectionalLight3D" parent="."]\n'
                    'transform = Transform3D(0.5, 0, 0.866025, 0.406574, 0.882948, -0.234736, -0.764655, 0.469472, 0.441474, 0, 30, 0)\n'
                    'light_color = Color(1, 0.82, 0.6, 1)\nlight_energy = 2.2\nlight_angular_distance = 1.5\n'
                    'shadow_enabled = true\nshadow_bias = 0.05\ndirectional_shadow_mode = 1\ndirectional_shadow_max_distance = 80.0\n')
    sc.nodes.append(f'[node name="Lighting" type="Node" parent="." node_paths=PackedStringArray("sun", "world_environment")]\n'
                    f'script = ExtResource("{light_script}")\nsun = NodePath("../Sun")\nworld_environment = NodePath("../WorldEnvironment")\n')
    sc.nodes.append('[node name="Ground" type="StaticBody3D" parent="."]\n')
    sc.nodes.append('[node name="Mesh" type="MeshInstance3D" parent="Ground"]\ntransform = %s\nmesh = SubResource("Ground_mesh")\n' % T(0, 0, 70))
    sc.nodes.append('[node name="CollisionShape3D" type="CollisionShape3D" parent="Ground"]\ntransform = %s\nshape = SubResource("Ground_shape")\n' % T(0, -0.5, 70))

    def hero_marker(parent, x, z):
        sc.nodes.append(f'[node name="HeroeEscala" type="AnimatedSprite3D" parent="{parent}"]\ntransform = {T(x, 0, z)}\n'
                        f'offset = Vector2(0, 23)\npixel_size = {fmt(HERO_PIXEL_SIZE)}\nbillboard = 2\nshaded = true\nalpha_cut = 1\n'
                        f'texture_filter = 0\nsprite_frames = ExtResource("{hero_frames}")\nanimation = &"idle_down"\n')
        label(sc, parent, "HeroeEscalaLabel", "Héroe 1.65 m", x, 0.02, z + 0.9, 18, "Color(0.7, 0.9, 1, 1)")

    def row(title, z, items, gap):
        node = pascal(title.split(" ")[0].lower())
        sc.nodes.append(f'[node name="{node}" type="Node3D" parent="."]\ntransform = {T(0, 0, z)}\n')
        total = sum(it[2] for it in items) + gap * (len(items) - 1) + 3.0
        x = -total / 2
        label(sc, node, "Titulo", title, x - 2.0, 2.5, 0, 64)
        hero_marker(node, x, 0.8)
        x += 3.0
        for i, it in enumerate(items):
            # (escena, etiqueta, ancho, props, fondo[, desplazamiento_pivote, extras])
            # Piezas modulares: pivote en un extremo -> desplazamiento -L/2; extras =
            # [(escena, x_local)] (p.ej. el pilar de cierre en x = L).
            scene_path, lbl, w, props, depth = it[:5]
            x_off = it[5] if len(it) > 5 else 0.0
            extras = it[6] if len(it) > 6 else []
            res = sc.res("PackedScene", scene_path)
            cx = x + w / 2
            sc.nodes.append(f'[node name="Item{i:02d}" parent="{node}" instance=ExtResource("{res}")]\ntransform = {T(cx + x_off, 0, 0)}\n{props}')
            for j, (ex_scene, ex_x) in enumerate(extras):
                ex_res = sc.res("PackedScene", ex_scene)
                sc.nodes.append(f'[node name="Item{i:02d}Extra{j}" parent="{node}" instance=ExtResource("{ex_res}")]\ntransform = {T(cx + x_off + ex_x, 0, 0)}\n')
            label(sc, node, f"Label{i:02d}", lbl, cx, 0.02, depth / 2 + 0.6, 16)
            x += w + gap

    def spr(n):
        # Hueco mínimo de 1.6 m para que las etiquetas no se pisen.
        return ("res://scenes/props/pueblo/sprites/%s.tscn" % n, n, max(sprites[n]["width_m"], 1.6), "", 0.6)

    b = [("res://scenes/props/pueblo/%s.tscn" % n, n, models[n]["width_m"], "", models[n]["depth_m"])
         for n in ["iglesia", "castillo_con_torre", "casa_entramado_3_pisos", "casa_entramado_grande", "casa_piedra_techo_azul", "tienda_con_toldo"]]
    b += [("res://scenes/props/casa_comun.tscn", "casa_comun", 10.5, "", 12.2),
          ("res://scenes/props/casa_carreta.tscn", "casa_carreta", 7.9, "", 4.7)]
    row("Edificios 3D", -18, b, 4.0)
    p = [("res://scenes/props/pueblo/%s.tscn" % n, n, models[n]["width_m"], "", models[n]["depth_m"])
         for n in ["pozo_piedra", "carreta", "puesto_mercado_azul"]]
    p += [spr("puesto_mercado_rojo")[:2] + (2.6, "", 1.2)]
    p += [("res://scenes/props/arbol_otono.tscn", "arbol_otono (3D)", 4.4, "", 4.0)]
    row("Objetos 3D", 6, p, 3.0)
    names = sorted(sprites)
    veg = [n for n in names if n.startswith(("arbol_", "arbusto", "flores_", "macetero_flores_"))]
    row("Vegetación (sprites)", 20, [spr(n) for n in veg], 0.3)
    mer = [n for n in names if n.startswith(("vasija_", "cesta_", "taburete_", "silla_", "estanteria_", "tablon_"))]
    row("Mercado y muebles (sprites)", 32, [spr(n) for n in mer], 0.3)
    dec = [n for n in names if n.startswith(("farol_", "linterna_", "estandarte_", "estatua_", "pilar_", "poste_"))]
    row("Luces y decoración (sprites)", 44, [spr(n) for n in dec], 0.4)
    hit = [("res://scenes/props/arbusto.tscn", "arbusto var %d" % i, 1.2, "visual_variant = %d\n" % i, 1.0) for i in range(5)]
    hit += [("res://scenes/props/vasija.tscn", "vasija var %d" % i, 0.9, "visual_variant = %d\n" % i, 1.0) for i in (0, 3, 6, 9, 12)]
    hit += [("res://scenes/props/caja.tscn", "caja", 1.0, "", 1.0), ("res://scenes/props/muneco_entrenamiento.tscn", "muñeco", 1.2, "", 1.0)]
    row("Golpeables (Fase 5)", 56, hit, 0.8)

    # Piezas modulares (tools/build_modular_pieces.py): cada tramo con su pilar de cierre.
    pack = load_modular_pieces()
    if pack:
        closer = {"piedra": "pilar_muro_01", "piedra_baja": "pilar_muro_02", "reja": "pilar_muro_03",
                  "porton": "pilar_muro_01", "barrera": "pilar_muro_01", "tierra": "pilar_muro_01"}
        mod = []
        for n, info in pack.items():
            if info["kind"] not in ("tramo", "pilar", "esquina"):
                continue  # piezas de terreno: fila propia más abajo
            L = info["length_m"]
            scene = "res://scenes/props/pueblo/%s.tscn" % n
            if info["kind"] == "pilar":
                mod.append((scene, n, max(info["thickness_m"], 1.2), "", 1.0))
                continue
            extras = []
            if info["kind"] == "tramo" and info["type"] in closer:
                extras = [("res://scenes/props/pueblo/%s.tscn" % closer[info["type"]], L)]
            mod.append((scene, n, L + 0.8, "", 1.0, -L / 2, extras))
        row("Muros y vallas modulares (cada tramo + pilar de cierre)", 78, mod, 1.2)
        # Tiradas encadenadas: tramos en x = 0, L, 2L... + un pilar al final.
        runs = [("muro_piedra_musgo_01", 3, "pilar_muro_01"), ("muro_piedra", 2, "pilar_muro_02"),
                ("valla_estacas_larga", 3, None), ("valla_madera_baja", 3, None), ("pared_tierra_02", 2, "pilar_muro_01")]
        chain = []
        for n, count, end in runs:
            L = pack[n]["length_m"]
            extras = [("res://scenes/props/pueblo/%s.tscn" % n, k * L) for k in range(1, count)]
            if end:
                extras.append(("res://scenes/props/pueblo/%s.tscn" % end, count * L))
            chain.append(("res://scenes/props/pueblo/%s.tscn" % n, "%s x%d" % (n, count), L * count + 0.8, "", 1.0, -L * count / 2, extras))
        # Reja + portón + reja, todos de 4 m, cerrado con pilar.
        chain.append(("res://scenes/props/pueblo/reja_hierro_larga.tscn", "reja + portón + reja", 12.8, "", 1.0, -6.0,
                      [("res://scenes/props/pueblo/porton_hierro.tscn", 4.0), ("res://scenes/props/pueblo/reja_hierro_larga.tscn", 8.0),
                       ("res://scenes/props/pueblo/pilar_muro_03.tscn", 12.0)]))
        row("Tiradas encadenadas (modularidad)", 90, chain, 3.0)

    # Piezas de terreno (tools/build_terrain_pieces.py). bbox = [x0, x1, y0, y1, z0, z1].
    terr = {n: i for n, i in pack.items() if i["kind"] in ("escalera", "terreno", "puente")} if pack else {}
    if terr:
        items = []
        for n, info in terr.items():
            x0, x1, _, _, z0, z1 = info["bbox"]
            w = x1 - x0
            # Centrar la caja de la pieza en su hueco (cada tipo tiene su pivote).
            items.append(("res://scenes/props/pueblo/%s.tscn" % n, n, w, "", abs(z1 - z0) + 0.5, -(x0 + x1) / 2))
        row("Terreno y estructuras caminables", 104, items, 2.0)
        build_terrain_example(sc, terr, ox=-20.0, oz=124.0)

    # Mobiliario (tools/build_furniture_pieces.py): pivote en la base al centro.
    furn = {n: i for n, i in pack.items() if i["kind"] == "mueble"} if pack else {}
    if furn:
        items = []
        for n, info in furn.items():
            x0, x1, _, _, z0, z1 = info["bbox"]
            items.append(("res://scenes/props/pueblo/%s.tscn" % n, n, max(x1 - x0, 1.4), "", abs(z1 - z0) + 0.5, -(x0 + x1) / 2))
        row("Mobiliario (bancas y mesas)", 142, items, 1.2)

    # Muestras de suelo.
    node = "Suelos"
    sc.nodes.append(f'[node name="{node}" type="Node3D" parent="."]\ntransform = {T(0, 0, 66)}\n')
    keys = list(floors)
    x0 = -(len(keys) * 4.6) / 2
    label(sc, node, "Titulo", "Suelos (texturas repetibles)", x0 - 2.0, 2.5, 0, 64)
    for i, k in enumerate(keys):
        mat = sc.res("Material", "res://assets/textures/suelos/%s.tres" % k)
        x = x0 + i * 4.6 + 2.3
        sc.nodes.append(f'[node name="Muestra{i:02d}" type="MeshInstance3D" parent="{node}"]\ntransform = {T(x, 0.02, 0)}\n'
                        f'mesh = SubResource("Swatch")\nmaterial_override = ExtResource("{mat}")\n')
        label(sc, node, f"Label{i:02d}", k, x, 0.04, 2.6, 16)

    sc.nodes.append(f'[node name="Player" parent="." instance=ExtResource("{player}")]\ntransform = {T(0, 0, 150)}\n')
    sc.nodes.append(f'[node name="OctopathCamera" parent="." node_paths=PackedStringArray("target") instance=ExtResource("{cam}")]\ntarget = NodePath("../Player")\n')
    sc.nodes.append(f'[node name="Vignette" parent="." instance=ExtResource("{vig}")]\n')
    out = os.path.join(ROOT, "scenes", "catalogo_assets.tscn")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(sc.text())
    print("catálogo: %s" % rel(out))


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "all"
    sprites = models = floors = None
    if what in ("all", "sprites", "catalog"):
        sprites = build_sprites() if what != "catalog" else json.load(open(os.path.join(SPRITE_SCENES, "_sprites.json"), encoding="utf-8"))
    if what in ("all", "models"):
        print("modelos 3D:")
        models = build_models()
    elif what == "catalog":
        models = {}
        for n in MODELS_3D:
            rep = json.load(open(os.path.join(MODELS_DIR, n + ".report.json"), encoding="utf-8"))
            w, h, d = rep["size_godot_m"]
            models[n] = {"width_m": w, "height_m": h, "depth_m": d}
    if what in ("all", "floors"):
        print("suelos:")
        floors = build_floors()
    elif what == "catalog":
        floors = {n: None for n in FLOORS}  # el catálogo solo necesita los nombres; no reescribir assets
    if what in ("all", "catalog"):
        build_catalog(sprites, models, floors)


if __name__ == "__main__":
    main()
