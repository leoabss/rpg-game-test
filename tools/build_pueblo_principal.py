"""Genera el pueblo principal (Fase 3B, paso 1: solo ESTRUCTURA).

    python tools/build_pueblo_principal.py
    "<godot>_console.exe" --headless --path . --import
    # capturas (con ventana) y plano cenital rotulado:
    "<godot>_console.exe" --path . -s res://tools/capture_pueblo.gd
    python tools/build_pueblo_principal.py annotate

Salidas:
  - scenes/pueblo_principal.tscn                      escena jugable (F5)
  - assets/textures/niveles/pueblo_principal_splat.png mapa de zonas del suelo
  - docs/capturas/pueblo_plano_esquema.png             plano esquemático (cenital, a escala)

El plano (zonas, calles, desniveles, edificios) está en las tablas de abajo y
documentado en docs/diseno_pueblo.md. Ejes: X = este, Z = sur (hacia la cámara),
Y = arriba; 1 unidad = 1 m. La cámara del juego mira hacia el norte (−Z), así que
los edificios altos van al norte y todos miran al sur (+Z) o a la plaza.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_town_pack import Scene, fmt, rel  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_SCENE = os.path.join(ROOT, "scenes", "pueblo_principal.tscn")
SPLAT_DIR = os.path.join(ROOT, "assets", "textures", "niveles")
SPLAT_PNG = os.path.join(SPLAT_DIR, "pueblo_principal_splat.png")
PLAN_PNG = os.path.join(ROOT, "docs", "capturas", "pueblo_plano_esquema.png")
FLOOR_DIR = "res://assets/textures/suelos/"

# ----------------------------------------------------------------------------------
# Plano
# ----------------------------------------------------------------------------------
# Límites caminables a nivel del suelo (muros invisibles).
BOUNDS = {"x0": -48.0, "x1": 60.0, "z_north": -21.0, "z_south": 24.0}

# Terraza de la iglesia: 2 m de alto, acantilado alrededor (tramos de 4 m).
TERRACE = {"x0": -14.0, "x1": 14.0, "z0": -48.0, "z1": -20.0, "h": 2.0}
STAIRS_X = (-1.5, 1.5)  # dos escaleras largas (3 m c/u) = escalinata de 6 m

# Arroyo: cauce hundido N-S, 4 m de ancho, atraviesa el pueblo por el este.
STREAM = {"x0": 30.0, "x1": 34.0, "water_y": -0.3, "bed_y": -0.7}
BRIDGES = [  # (nodo, escena, z del eje); cruzan +X: pivote en x0 - 1 (rampa de acceso de 1 m)
    ("PuentePiedra", "puente_piedra", -2.5),
    ("PuenteMadera", "puente_madera", 12.0),
]
BRIDGE_HALF_W = 1.3  # hueco en el bloqueo del agua (tablero 2.5 m)

# Mirador: plataforma de dos niveles (1 m y 2 m) al suroeste, con escaleras al camino sur.
MIRADOR = {"x": -31.0, "z": 8.5}  # pivote: esquina delantera-izquierda-inferior

# Edificios: (nodo, escena, x, y, z, rot_y°). rot_y = 90 -> el frente (+Z) mira a +X.
BUILDINGS = [
    ("Castillo", "res://scenes/props/pueblo/castillo_con_torre.tscn", -38.0, 0.0, -10.0, 0),
    ("Iglesia", "res://scenes/props/pueblo/iglesia.tscn", 0.0, 2.0, -34.0, 0),
    ("CasaEntramado3Pisos", "res://scenes/props/pueblo/casa_entramado_3_pisos.tscn", -21.0, 0.0, -16.0, 0),
    ("CasaEntramadoGrande", "res://scenes/props/pueblo/casa_entramado_grande.tscn", 19.5, 0.0, -15.0, 0),
    ("TiendaConToldo", "res://scenes/props/pueblo/tienda_con_toldo.tscn", -17.0, 0.0, 3.5, 90),
    ("CasaPiedraTechoAzul", "res://scenes/props/pueblo/casa_piedra_techo_azul.tscn", 19.0, 0.0, 5.0, -90),
    ("CasaComun", "res://scenes/props/casa_comun.tscn", 44.0, 0.0, -14.0, 0),
    ("CasaCarreta", "res://scenes/props/casa_carreta.tscn", 54.5, 0.0, -12.0, 0),
    ("Pozo", "res://scenes/props/pueblo/pozo_piedra.tscn", 0.0, 0.0, -6.0, 0),
]
# Huella (ancho X, fondo Z) sin rotar, de los .report.json; solo para el esquema y las comprobaciones.
FOOTPRINT = {
    "Castillo": (10.37, 6.10, 16.0), "Iglesia": (15.18, 16.49, 16.6), "CasaEntramado3Pisos": (9.19, 8.80, 9.9),
    "CasaEntramadoGrande": (9.88, 8.61, 8.5), "TiendaConToldo": (4.70, 4.73, 4.9), "CasaPiedraTechoAzul": (7.54, 4.47, 6.3),
    "CasaComun": (10.54, 12.19, 7.0), "CasaCarreta": (7.87, 4.73, 7.3), "Pozo": (2.51, 2.30, 2.6),
}

# Zonas del suelo (rectángulos x0, x1, z0, z1). Se pintan en orden: césped de fondo,
# luego tierra, luego adoquín. El cauce se marca como hueco.
DIRT = [
    ("Camino sur", -34, 60, 10, 14),
    ("Enlace plaza-camino sur", -4, 4, 6, 10),
    ("Calle del arroyo (orilla este)", 35, 39, -5, 14),
    ("Calle este", 34, 60, -5, 0),
    ("Frente casa común", 38.5, 49.5, -8.5, -5),
    ("Frente casa carreta", 50.5, 58.5, -10, -5),
    ("Bajada del mirador", -30.5, -27.5, 8.5, 10),
]
STONE = [
    ("Plaza", -13, 13, -17, 6),
    ("Calle Mayor", -28, 28, -5, 0),
    ("Plaza de la puerta", -46, -28, -7, 2),
    ("Frente casa 3 pisos", -25.6, -16.4, -11.6, -5),
    ("Frente casa grande", 14.6, 24.4, -10.7, -5),
    ("Frente casa de piedra", 13, 16.8, 1.0, 9.0),
    ("Atrio de la iglesia", -9, 9, -27, -20),
]

# Puntos de vista (capturas y test): nombre -> (x, y, z).
VIEWPOINTS = {
    "Entrada": (-38.0, 0.0, -3.5),
    "Plaza": (-3.0, 0.0, 0.5),
    "SubidaIglesia": (0.0, 0.0, -14.5),
    "AtrioIglesia": (0.0, 2.0, -23.5),
    "PuentePiedra": (32.0, 1.3, -2.5),
    "PuenteMadera": (32.0, 0.35, 12.0),
    "Mirador": (-27.5, 2.0, 4.2),
    "General": (6.0, 0.0, -2.0),
}
SPAWN = (-38.0, 0.0, -4.0)

# Área que cubre el splat map (fuera se repite el borde: césped / cauce).
SPLAT = {"x0": -64.0, "z0": -64.0, "w": 136.0, "h": 104.0, "px_per_m": 4}

# Variantes de suelo por tipo (la 1.ª domina; la 2.ª ~50 %, la 3.ª ~25 %).
FLOOR_VARIANTS = {
    "stone": ["suelo_adoquin_01", "suelo_adoquin_02", "suelo_adoquin_03"],
    "dirt": ["suelo_tierra_02", "suelo_tierra_01", "suelo_tierra_borde_piedra"],
    "grass": ["suelo_cesped_02", "suelo_cesped_01", "suelo_cesped_03"],
}
FLOOR_M_PER_PX = 0.03


# ----------------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------------
def R(x=0.0, y=0.0, z=0.0, rot_y=0.0):
    """Transform3D con rotación Y estándar de Godot: rot_y = 90 lleva el frente (+Z) a +X."""
    a = math.radians(rot_y)
    c, s = round(math.cos(a), 6), round(math.sin(a), 6)
    # Filas de la base (el formato de texto de Godot guarda la base por filas).
    return "Transform3D(%s, 0, %s, 0, 1, 0, %s, 0, %s, %s, %s, %s)" % (fmt(c), fmt(s), fmt(-s), fmt(c), fmt(x), fmt(y), fmt(z))


def rotated_rect(name):
    """Rectángulo (x0, x1, z0, z1) de la huella de un edificio, ya rotado."""
    for n, _, x, _, z, rot in BUILDINGS:
        if n == name:
            w, d, _ = FOOTPRINT[n]
            if rot % 180 != 0:
                w, d = d, w
            return (x - w / 2, x + w / 2, z - d / 2, z + d / 2)
    raise KeyError(name)


def overlap(a, b, margin=0.0):
    return a[0] < b[1] - margin and b[0] < a[1] - margin and a[2] < b[3] - margin and b[2] < a[3] - margin


def check_layout():
    """Comprobaciones del plano: edificios sin solaparse entre sí ni con calles/arroyo."""
    problems = []
    rects = {n: rotated_rect(n) for n, *_ in BUILDINGS}
    names = list(rects)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if overlap(rects[a], rects[b]):
                problems.append("solapan: %s / %s" % (a, b))
    streets = [s for s in DIRT + STONE if not s[0].startswith(("Frente", "Atrio", "Plaza", "Bajada"))]
    for n, r in rects.items():
        if n == "Pozo":
            continue
        for s in streets:
            if overlap(r, s[1:], margin=0.05):
                problems.append("%s invade %s" % (n, s[0]))
        if overlap(r, (STREAM["x0"] - 1, STREAM["x1"] + 1, -100, 100)):
            problems.append("%s invade el arroyo" % n)
    return problems


# ----------------------------------------------------------------------------------
# Splat map
# ----------------------------------------------------------------------------------
def build_splat():
    ppm = SPLAT["px_per_m"]
    W, H = int(SPLAT["w"] * ppm), int(SPLAT["h"] * ppm)
    cls = np.zeros((H, W), np.uint8)  # 0 césped, 1 tierra, 2 adoquín

    def paint(rects, value):
        for _, x0, x1, z0, z1 in rects:
            c0 = int(round((x0 - SPLAT["x0"]) * ppm))
            c1 = int(round((x1 - SPLAT["x0"]) * ppm))
            r0 = int(round((z0 - SPLAT["z0"]) * ppm))
            r1 = int(round((z1 - SPLAT["z0"]) * ppm))
            cls[max(r0, 0):r1, max(c0, 0):c1] = value

    paint(DIRT, 1)
    paint(STONE, 2)
    rgb = np.zeros((H, W, 3), np.float32)
    rgb[..., 0] = cls == 2
    rgb[..., 1] = cls == 1
    rgb[..., 2] = cls == 0
    # Bordes suaves (~0.5 m); el shader añade el ruido y los endurece.
    img = Image.fromarray((rgb * 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(ppm * 0.5))
    alpha = np.full((H, W), 255, np.uint8)
    c0 = int(round((STREAM["x0"] - SPLAT["x0"]) * ppm))
    c1 = int(round((STREAM["x1"] - SPLAT["x0"]) * ppm))
    alpha[:, c0:c1] = 0  # cauce: el suelo se descarta y se ve el agua hundida
    out = np.dstack([np.array(img), alpha])
    os.makedirs(SPLAT_DIR, exist_ok=True)
    Image.fromarray(out, "RGBA").save(SPLAT_PNG)
    print("splat: %s (%dx%d, %d px/m)" % (rel(SPLAT_PNG), W, H, ppm))


# ----------------------------------------------------------------------------------
# Escena
# ----------------------------------------------------------------------------------
def floor_size(name):
    im = Image.open(os.path.join(ROOT, "assets", "textures", "suelos", name + ".png"))
    return im.width * FLOOR_M_PER_PX, im.height * FLOOR_M_PER_PX


def build_scene():
    sc = Scene()
    env = sc.res("Environment", "res://resources/hd2d_environment.tres")
    light_script = sc.res("Script", "res://scripts/levels/hd2d_lighting.gd")
    player = sc.res("PackedScene", "res://scenes/player/player.tscn")
    cam = sc.res("PackedScene", "res://scenes/camera/octopath_camera.tscn")
    vig = sc.res("PackedScene", "res://scenes/ui/vignette.tscn")
    hud = sc.res("PackedScene", "res://scenes/ui/hud.tscn")
    shader = sc.res("Shader", "res://shaders/ground_splat_hd2d.gdshader")
    splat = sc.res("Texture2D", "res://assets/textures/niveles/pueblo_principal_splat.png")
    water = sc.res("Material", FLOOR_DIR + "agua.tres")
    bank = sc.res("Material", FLOOR_DIR + "suelo_adoquin_03.tres")
    bed = sc.res("Material", FLOOR_DIR + "suelo_tierra_01.tres")

    # --- Material del suelo ---
    params = ["shader = ExtResource(\"%s\")" % shader, "shader_parameter/splat_map = ExtResource(\"%s\")" % splat,
              "shader_parameter/splat_rect = Vector4(%s, %s, %s, %s)" % (fmt(SPLAT["x0"]), fmt(SPLAT["z0"]), fmt(SPLAT["w"]), fmt(SPLAT["h"]))]
    for kind, names in FLOOR_VARIANTS.items():
        for letter, n in zip("abc", names):
            tex = sc.res("Texture2D", FLOOR_DIR + n + ".png")
            w, h = floor_size(n)
            params.append("shader_parameter/%s_%s = ExtResource(\"%s\")" % (kind, letter, tex))
            params.append("shader_parameter/%s_%s_size = Vector2(%s, %s)" % (kind, letter, fmt(w), fmt(h)))
    # Proporción de variantes por tipo (adoquín, tierra, césped): el césped 01/03 tiene
    # manchas que, repetidas cada 3 m, forman una cuadrícula -> menos cobertura.
    params.append("shader_parameter/variant_b_threshold = Vector3(0.5, 0.5, 0.6)")
    params.append("shader_parameter/variant_c_threshold = Vector3(0.64, 0.64, 0.74)")
    sc.sub.append('[sub_resource type="ShaderMaterial" id="GroundMat"]\nrender_priority = 0\n' + "\n".join(params) + "\n")
    sc.sub.append('[sub_resource type="PlaneMesh" id="GroundMesh"]\nmaterial = SubResource("GroundMat")\nsize = Vector2(320, 320)\n')

    boxes = {}

    def box(sx, sy, sz):
        key = (round(sx, 3), round(sy, 3), round(sz, 3))
        if key not in boxes:
            boxes[key] = "Box%d" % (len(boxes) + 1)
            sc.sub.append('[sub_resource type="BoxShape3D" id="%s"]\nsize = Vector3(%s, %s, %s)\n' % (boxes[key], fmt(sx), fmt(sy), fmt(sz)))
        return boxes[key]

    def coll(parent, name, x0, x1, y0, y1, z0, z1):
        shape = box(x1 - x0, y1 - y0, z1 - z0)
        sc.nodes.append(f'[node name="{name}" type="CollisionShape3D" parent="{parent}"]\n'
                        f'transform = {R((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)}\nshape = SubResource("{shape}")\n')

    def inst(parent, name, scene_path, x, y, z, rot=0.0, extra="", no_fade=False):
        # no_fade: piezas de terreno (puentes, escaleras, acantilado) que no deben
        # desvanecerse con el héroe encima (sus paredes invisibles cortan los rayos del fader).
        res = sc.res("PackedScene", scene_path)
        g = ' groups=["no_camera_fade"]' if no_fade else ""
        sc.nodes.append(f'[node name="{name}" parent="{parent}"{g} instance=ExtResource("{res}")]\ntransform = {R(x, y, z, rot)}\n{extra}')

    # --- Raíz, luz, entorno (mismos valores que pueblo_test) ---
    sc.nodes.append('[node name="PuebloPrincipal" type="Node3D"]\n')
    sc.nodes.append(f'[node name="WorldEnvironment" type="WorldEnvironment" parent="."]\nenvironment = ExtResource("{env}")\n')
    sc.nodes.append('[node name="Sun" type="DirectionalLight3D" parent="."]\n'
                    'transform = Transform3D(0.5, 0.406575, -0.764655, 0, 0.882948, 0.469471, 0.866025, -0.234736, 0.441474, 0, 20, 0)\n'
                    'light_color = Color(1, 0.82, 0.6, 1)\nlight_energy = 2.2\nlight_volumetric_fog_energy = 0.4\nlight_angular_distance = 1.5\n'
                    'shadow_enabled = true\nshadow_bias = 0.05\ndirectional_shadow_mode = 1\ndirectional_shadow_split_1 = 0.15\n'
                    'directional_shadow_max_distance = 60.0\n')
    sc.nodes.append(f'[node name="Lighting" type="Node" parent="." node_paths=PackedStringArray("sun", "world_environment")]\n'
                    f'script = ExtResource("{light_script}")\nsun = NodePath("../Sun")\nworld_environment = NodePath("../WorldEnvironment")\n')

    # --- Terreno ---
    sc.nodes.append('[node name="Terreno" type="Node3D" parent="."]\n')
    # Suelo: una malla grande con el shader de zonas (descarta el cauce); colisión
    # en dos cajas a cada lado del arroyo.
    sc.nodes.append('[node name="Suelo" type="StaticBody3D" parent="Terreno" groups=["no_camera_fade"]]\n')
    sc.nodes.append('[node name="Malla" type="MeshInstance3D" parent="Terreno/Suelo"]\nmesh = SubResource("GroundMesh")\n')
    coll("Terreno/Suelo", "ColisionOeste", -160, STREAM["x0"], -1, 0, -160, 160)
    coll("Terreno/Suelo", "ColisionEste", STREAM["x1"], 160, -1, 0, -160, 160)

    # Arroyo: agua hundida 0.3 m, orillas de piedra, lecho y bloqueo invisible.
    a = "Terreno/Arroyo"
    sc.nodes.append('[node name="Arroyo" type="Node3D" parent="Terreno"]\n')
    sw = STREAM["x1"] - STREAM["x0"]
    cx = (STREAM["x0"] + STREAM["x1"]) / 2
    sc.sub.append('[sub_resource type="PlaneMesh" id="WaterMesh"]\nsize = Vector2(%s, 320)\n' % fmt(sw))
    sc.sub.append('[sub_resource type="BoxMesh" id="BankMesh"]\nsize = Vector3(0.4, %s, 320)\n' % fmt(-STREAM["bed_y"]))
    sc.nodes.append(f'[node name="Agua" type="MeshInstance3D" parent="{a}"]\ntransform = {R(cx, STREAM["water_y"], 0)}\n'
                    f'mesh = SubResource("WaterMesh")\nmaterial_override = ExtResource("{water}")\n')
    sc.nodes.append(f'[node name="Lecho" type="MeshInstance3D" parent="{a}"]\ntransform = {R(cx, STREAM["bed_y"], 0)}\n'
                    f'mesh = SubResource("WaterMesh")\nmaterial_override = ExtResource("{bed}")\n')
    for name, x in (("OrillaOeste", STREAM["x0"] - 0.2), ("OrillaEste", STREAM["x1"] + 0.2)):
        sc.nodes.append(f'[node name="{name}" type="MeshInstance3D" parent="{a}"]\n'
                        f'transform = {R(x, STREAM["bed_y"] / 2 - 0.005, 0)}\nmesh = SubResource("BankMesh")\n'
                        f'material_override = ExtResource("{bank}")\n')
    sc.nodes.append(f'[node name="LechoColision" type="StaticBody3D" parent="{a}" groups=["no_camera_fade"]]\n')
    coll(a + "/LechoColision", "Forma", STREAM["x0"], STREAM["x1"], STREAM["bed_y"] - 1, STREAM["bed_y"], -160, 160)
    # Bloqueo del agua: muro invisible sobre el cauce, con huecos solo bajo los puentes
    # (los puentes tienen sus propias paredes laterales invisibles).
    sc.nodes.append(f'[node name="BloqueoAgua" type="StaticBody3D" parent="{a}" groups=["no_camera_fade"]]\n')
    cuts = sorted(z for *_, z in BRIDGES)
    z_edges = [BOUNDS["z_north"] - 2]
    for z in cuts:
        z_edges += [z - BRIDGE_HALF_W, z + BRIDGE_HALF_W]
    z_edges.append(BOUNDS["z_south"] + 2)
    for i in range(0, len(z_edges), 2):
        coll(a + "/BloqueoAgua", "Tramo%d" % (i // 2), STREAM["x0"], STREAM["x1"], -1, 4, z_edges[i], z_edges[i + 1])
    for name, scene, z in BRIDGES:
        inst("Terreno", name, "res://scenes/props/pueblo/%s.tscn" % scene, STREAM["x0"] - 1.0, 0, z, no_fade=True)

    # Terraza de la iglesia (2 m): relleno + acantilado alrededor + escalinata.
    t = TERRACE
    tn = "Terreno/TerrazaIglesia"
    sc.nodes.append('[node name="TerrazaIglesia" type="Node3D" parent="Terreno"]\n')
    sc.nodes.append(f'[node name="Relleno" type="StaticBody3D" parent="{tn}" groups=["no_camera_fade"]]\n')
    ix0, ix1, iz0, iz1 = t["x0"] + 2, t["x1"] - 2, t["z0"] + 2, t["z1"] - 2
    coll(tn + "/Relleno", "Forma", ix0, ix1, 0, t["h"], iz0, iz1)
    sc.sub.append('[sub_resource type="PlaneMesh" id="TerraceTop"]\nmaterial = SubResource("GroundMat")\nsize = Vector2(%s, %s)\n'
                  % (fmt(ix1 - ix0), fmt(iz1 - iz0)))
    sc.nodes.append(f'[node name="Superficie" type="MeshInstance3D" parent="{tn}/Relleno"]\n'
                    f'transform = {R((ix0 + ix1) / 2, t["h"], (iz0 + iz1) / 2)}\nmesh = SubResource("TerraceTop")\n')
    cliff = "res://scenes/props/pueblo/borde_cesped_acantilado.tscn"
    k = 0
    x = t["x0"]
    while x < t["x1"] - 0.01:  # frente (mira al sur)
        inst(tn, "AcantiladoFrente%d" % k, cliff, x, 0, t["z1"], 0, no_fade=True)
        inst(tn, "AcantiladoFondo%d" % k, cliff, x + 4, 0, t["z0"], 180, no_fade=True)
        x += 4
        k += 1
    k = 0
    z = iz1
    while z > iz0 + 0.01:  # lados: este (mira a +X) y oeste (mira a −X)
        inst(tn, "AcantiladoEste%d" % k, cliff, t["x1"], 0, z, 90, no_fade=True)
        inst(tn, "AcantiladoOeste%d" % k, cliff, t["x0"], 0, z - 4, -90, no_fade=True)
        z -= 4
        k += 1
    for i, sx in enumerate(STAIRS_X):
        inst(tn, "Escalinata%d" % (i + 1), "res://scenes/props/pueblo/escalera_piedra_larga_0%d.tscn" % (i + 1), sx, 0, t["z1"] + 3.0, no_fade=True)

    # Mirador: plataforma de dos niveles con escaleras (como el ejemplo del catálogo).
    m = MIRADOR
    sc.nodes.append(f'[node name="Mirador" type="Node3D" parent="Terreno"]\ntransform = {R(m["x"], 0, m["z"])}\n')
    inst("Terreno/Mirador", "Plataforma", "res://scenes/props/pueblo/plataforma_cesped_dos_niveles.tscn", 0, 0, 0, no_fade=True)
    inst("Terreno/Mirador", "EscaleraNivel1", "res://scenes/props/pueblo/escalera_piedra_01.tscn", 2.0, 0, 1.5, no_fade=True)
    inst("Terreno/Mirador", "EscaleraNivel2", "res://scenes/props/pueblo/escalera_piedra_02.tscn", 3.5, 1.0, -1.0, no_fade=True)

    # --- Edificios ---
    sc.nodes.append('[node name="Edificios" type="Node3D" parent="."]\n')
    for name, scene, x, y, z, rot in BUILDINGS:
        inst("Edificios", name, scene, x, y, z, rot)

    # --- Límites invisibles ---
    b = BOUNDS
    lim = "Limites"
    sc.nodes.append(f'[node name="{lim}" type="StaticBody3D" parent="." groups=["no_camera_fade"]]\n')
    coll(lim, "Oeste", b["x0"] - 1, b["x0"], -1, 8, b["z_north"] - 1, b["z_south"] + 1)
    coll(lim, "Este", b["x1"], b["x1"] + 1, -1, 8, b["z_north"] - 1, b["z_south"] + 1)
    coll(lim, "Sur", b["x0"] - 1, b["x1"] + 1, -1, 8, b["z_south"], b["z_south"] + 1)
    coll(lim, "NorteOeste", b["x0"] - 1, t["x0"], -1, 8, b["z_north"] - 1, b["z_north"])
    coll(lim, "NorteEste", t["x1"], b["x1"] + 1, -1, 8, b["z_north"] - 1, b["z_north"])
    # Terraza: no caerse por los bordes (lados, fondo y frente salvo la escalinata).
    h = t["h"]
    coll(lim, "TerrazaOeste", t["x0"] - 0.5, t["x0"], h, h + 4, t["z0"], t["z1"])
    coll(lim, "TerrazaEste", t["x1"], t["x1"] + 0.5, h, h + 4, t["z0"], t["z1"])
    coll(lim, "TerrazaFondo", t["x0"], t["x1"], h, h + 4, t["z0"] - 0.5, t["z0"])
    sx0, sx1 = STAIRS_X[0] - 1.5, STAIRS_X[-1] + 1.5
    coll(lim, "TerrazaFrenteOeste", t["x0"], sx0, h, h + 4, t["z1"] - 0.3, t["z1"])
    coll(lim, "TerrazaFrenteEste", sx1, t["x1"], h, h + 4, t["z1"] - 0.3, t["z1"])
    # Mirador: bordes del nivel 1 y 2 hacia afuera (frente al camino solo por las escaleras).
    mx, mz = m["x"], m["z"]
    coll(lim, "MiradorOeste", mx - 0.3, mx, 0.9, 5, mz - 6, mz)
    coll(lim, "MiradorNorte", mx, mx + 6, 0.9, 5, mz - 6.3, mz - 6)
    coll(lim, "MiradorEste", mx + 6, mx + 6.3, 0.9, 5, mz - 6, mz)
    coll(lim, "MiradorFrenteOeste", mx, mx + 1.0, 0.9, 5, mz, mz + 0.3)
    coll(lim, "MiradorFrenteEste", mx + 3.0, mx + 6, 0.9, 5, mz, mz + 0.3)

    # --- Puntos de vista (los usan tools/capture_pueblo.gd y tests/test_pueblo.gd) ---
    sc.nodes.append('[node name="PuntosDeVista" type="Node3D" parent="."]\n')
    for name, (x, y, z) in VIEWPOINTS.items():
        sc.nodes.append(f'[node name="{name}" type="Marker3D" parent="PuntosDeVista"]\ntransform = {R(x, y, z)}\n')

    # --- Jugador, cámara, overlays ---
    sc.nodes.append(f'[node name="Player" parent="." instance=ExtResource("{player}")]\ntransform = {R(*SPAWN)}\n')
    sc.nodes.append(f'[node name="OctopathCamera" parent="." node_paths=PackedStringArray("target") instance=ExtResource("{cam}")]\n'
                    f'target = NodePath("../Player")\n')
    sc.nodes.append(f'[node name="Vignette" parent="." instance=ExtResource("{vig}")]\n')
    sc.nodes.append(f'[node name="HUD" parent="." instance=ExtResource("{hud}")]\n')

    with open(OUT_SCENE, "w", encoding="utf-8", newline="\n") as f:
        f.write(sc.text())
    print("escena: %s" % rel(OUT_SCENE))


# ----------------------------------------------------------------------------------
# Plano esquemático (para docs/diseno_pueblo.md)
# ----------------------------------------------------------------------------------
def build_plan_image():
    S = 10  # px por metro
    x0, x1, z0, z1 = -52, 64, -52, 28
    W, H = (x1 - x0) * S, (z1 - z0) * S
    img = Image.new("RGB", (W, H), (104, 140, 70))
    d = ImageDraw.Draw(img)

    def P(x, z):
        return ((x - x0) * S, (z - z0) * S)

    def rect(r, fill, outline=None, width=1):
        d.rectangle([P(r[0], r[2]), P(r[1], r[3])], fill=fill, outline=outline, width=width)

    try:
        font = ImageFont.truetype("arial.ttf", 18)
        small = ImageFont.truetype("arial.ttf", 14)
    except OSError:
        font = small = ImageFont.load_default()
    t = TERRACE
    rect((t["x0"], t["x1"], t["z0"], t["z1"]), (128, 160, 88), (70, 60, 50), 4)
    for _, *r in DIRT:
        rect(r, (178, 150, 104))
    for _, *r in STONE:
        rect(r, (170, 166, 150))
    rect((STREAM["x0"], STREAM["x1"], z0, z1), (60, 120, 150))
    for name, scene, z in BRIDGES:
        rect((STREAM["x0"] - 1, STREAM["x1"] + 1, z - 1.25, z + 1.25), (150, 110, 70) if "Madera" in name else (150, 145, 135), (40, 30, 20), 2)
    m = MIRADOR
    rect((m["x"], m["x"] + 6, m["z"] - 6, m["z"]), (128, 160, 88), (70, 60, 50), 3)
    for sx in STAIRS_X:
        rect((sx - 1.5, sx + 1.5, t["z1"], t["z1"] + 3), (120, 110, 100), (60, 50, 40), 2)
    for name, *_ in BUILDINGS:
        r = rotated_rect(name)
        rect(r, (150, 80, 60) if name != "Pozo" else (90, 90, 100), (40, 20, 10), 2)
    # Frentes (puertas): flecha corta en la dirección del frente.
    for name, _, x, y, z, rot in BUILDINGS:
        if name == "Pozo":
            continue
        w, dd, _ = FOOTPRINT[name]
        dx, dz = math.sin(math.radians(rot)), math.cos(math.radians(rot))
        half = dd / 2  # el frente es la cara +Z local (fondo / 2 desde el centro)
        fx, fz = x + dx * half, z + dz * half
        d.line([P(fx, fz), P(fx + dx * 2.5, fz + dz * 2.5)], fill=(255, 240, 120), width=4)
    b = BOUNDS
    d.rectangle([P(b["x0"], b["z_north"]), P(b["x1"], b["z_south"])], outline=(255, 255, 255), width=2)
    # Etiquetas.
    labels = {n: rotated_rect(n) for n, *_ in BUILDINGS}
    for n, r in labels.items():
        cx, cz = (r[0] + r[1]) / 2, (r[2] + r[3]) / 2
        d.text(P(cx, cz), n, fill=(255, 255, 255), font=small, anchor="mm", stroke_width=2, stroke_fill=(0, 0, 0))
    for txt, (x, z) in {"TERRAZA +2 m": (10.5, -45), "PLAZA": (-8, 3.5), "Calle Mayor": (-22, -2.5), "Calle este": (52, -2.5),
                        "Camino sur": (-12, 12), "Plaza de la puerta": (-38, -4.5), "ARROYO": (32, 22), "Mirador": (-28, 5.5),
                        "Escalinata": (0, -18.5), "Calle del arroyo": (37, 4)}.items():
        d.text(P(x, z), txt, fill=(255, 250, 220), font=font, anchor="mm", stroke_width=3, stroke_fill=(30, 20, 10))
    d.text(P(-50, z1 - 2), "N ↑ (cámara mira al norte)   1 cuadro = 10 m   línea blanca = límite caminable   amarillo = frente/puerta",
           fill=(255, 255, 255), font=small, anchor="lm", stroke_width=2, stroke_fill=(0, 0, 0))
    for gx in range(-50, 61, 10):
        d.line([P(gx, z0), P(gx, z0 + 1)], fill=(255, 255, 255), width=1)
        d.text(P(gx, z0 + 1.6), str(gx), fill=(255, 255, 255), font=small, anchor="mt")
    for gz in range(-50, 21, 10):
        d.line([P(x0, gz), P(x0 + 1, gz)], fill=(255, 255, 255), width=1)
        d.text(P(x0 + 1.4, gz), str(gz), fill=(255, 255, 255), font=small, anchor="lm")
    os.makedirs(os.path.dirname(PLAN_PNG), exist_ok=True)
    img.save(PLAN_PNG)
    print("plano: %s" % rel(PLAN_PNG))


def annotate_top_capture():
    """Rotula la captura cenital (tools/capture_pueblo.gd) con zonas y edificios."""
    src = os.path.join(ROOT, "docs", "capturas", "pueblo_cenital.png")
    img = Image.open(src).convert("RGB")
    # Debe coincidir con TOP_CENTER / TOP_HEIGHT_M de tools/capture_pueblo.gd.
    cx, cz, height_m = 6.0, -12.0, 78.0
    ppm = img.height / height_m

    def P(x, z):
        return (img.width / 2 + (x - cx) * ppm, img.height / 2 + (z - cz) * ppm)

    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arialbd.ttf", 20)
        small = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        font = small = ImageFont.load_default()
    names = {"Castillo": "Castillo (entrada)", "Iglesia": "Iglesia", "CasaEntramado3Pisos": "Casa entramado 3 pisos",
             "CasaEntramadoGrande": "Casa entramado grande", "TiendaConToldo": "Tienda", "CasaPiedraTechoAzul": "Casa piedra",
             "CasaComun": "Casa común", "CasaCarreta": "Casa carreta", "Pozo": "Pozo"}
    for n, label in names.items():
        r = rotated_rect(n)
        x, z = (r[0] + r[1]) / 2, r[3] + 1.2
        d.text(P(x, z), label, fill=(255, 255, 255), font=small, anchor="mt", stroke_width=3, stroke_fill=(0, 0, 0))
    zones = {"PLAZA": (-7, 1.5), "Calle Mayor": (-21, -2.5), "Plaza de la puerta": (-40, -1.0), "Camino sur": (-14, 12),
             "Calle este": (52, -2.5), "Terraza de la iglesia (+2 m)": (0, -46.5), "Escalinata": (7.5, -18.5),
             "Puente de piedra": (32, -5.6), "Puente de madera": (32, 15.2), "Arroyo (cauce hundido)": (32, 21.5),
             "Mirador (+1/+2 m)": (-25, 1.8)}
    for txt, (x, z) in zones.items():
        d.text(P(x, z), txt, fill=(255, 245, 200), font=font, anchor="mm", stroke_width=3, stroke_fill=(40, 25, 10))
    b = BOUNDS
    d.rectangle([P(b["x0"], b["z_north"]), P(b["x1"], b["z_south"])], outline=(255, 255, 255), width=2)
    d.text((14, img.height - 14), "N arriba · cuadro blanco = límite caminable a nivel del suelo · %.0f x %.0f m visibles"
           % (img.width / ppm, height_m), fill=(255, 255, 255), font=small, anchor="ld", stroke_width=3, stroke_fill=(0, 0, 0))
    out = os.path.join(ROOT, "docs", "capturas", "pueblo_cenital_plano.png")
    img.save(out)
    print("plano cenital rotulado: %s" % rel(out))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "annotate":
        annotate_top_capture()
        return 0
    problems = check_layout()
    for p in problems:
        print("AVISO plano:", p)
    build_splat()
    build_scene()
    build_plan_image()
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
