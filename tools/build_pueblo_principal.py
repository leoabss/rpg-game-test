"""Genera el pueblo principal (Fase 3B: paso 1 estructura, paso 2 muros/vallas/rejas).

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
import random
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_town_pack import Scene, fmt, load_modular_pieces, rel  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_SCENE = os.path.join(ROOT, "scenes", "pueblo_principal.tscn")
SPLAT_DIR = os.path.join(ROOT, "assets", "textures", "niveles")
SPLAT_PNG = os.path.join(SPLAT_DIR, "pueblo_principal_splat.png")
PLAN_PNG = os.path.join(ROOT, "docs", "capturas", "pueblo_plano_esquema.png")
FLOOR_DIR = "res://assets/textures/suelos/"

# ----------------------------------------------------------------------------------
# Plano
# ----------------------------------------------------------------------------------
# Límites caminables a nivel del suelo: muros invisibles de respaldo, justo por
# fuera del muro de piedra del pueblo (WALL_LINE = eje del muro).
BOUNDS = {"x0": -47.5, "x1": 60.5, "z_north": -21.0, "z_south": 24.5}
WALL_LINE = {"x0": -47.0, "x1": 60.0, "z_north": -21.0, "z_south": 24.0}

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
    ("Camino sur", -34, 59.7, 10, 14),
    ("Enlace plaza-camino sur", -4, 4, 6, 10),
    ("Calle del arroyo (orilla este)", 35, 39, -5, 14),
    ("Calle este", 34, 59.7, -5, 0),
    ("Frente casa común", 38.5, 49.5, -8.5, -5),
    ("Frente casa carreta", 50.5, 58.5, -10, -5),
    ("Bajada del mirador", -30.5, -27.5, 8.5, 10),
    ("Huerto oeste", -25.8, -14.2, 16.2, 21.8),
    ("Huerto este", 42.2, 53.8, 2.2, 7.8),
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
    "TerrazaIglesia": (-9.0, 2.0, -29.0),
    "HuertoOeste": (-20.0, 0.0, 19.5),
    "HuertoEste": (47.0, 0.0, 5.0),
    "Mercado": (-3.5, 0.0, -7.5),
    "CalleMayor": (-22.0, 0.0, -2.5),
    "Taberna": (-11.0, 0.0, 7.6),
    "IglesiaPlaza": (0.0, 0.0, -11.0),
    "General": (6.0, 0.0, -2.0),
}
SPAWN = (-38.0, 0.0, -4.0)

# ----------------------------------------------------------------------------------
# Muros, vallas, rejas y portones (paso 2)
# ----------------------------------------------------------------------------------
# Piezas modulares (tools/build_modular_pieces.py): tramo de L m en +X con el poste
# inicial en el pivote y SIN poste final; se encadenan en x = 0, L, 2L... Por tipo:
#   long/short: piezas por largo (m) -> variantes; se alternan sin repetir seguidas.
#   pilar: pilar de piedra en extremos, esquinas (corner_pilar) y cada `pilar_every` m
#          (0 = no). `pilar_scale` > 1 para envolver el poste del tramo que cae en la
#          misma unión (si no, caras coincidentes = z-fighting).
#   tone: grupo `tono_piedra` (PieceTone: piedra más gris bajo el sol cálido).
# No se usan (salieron peor): valla_madera_esquina, columna_piedra.
WALL_KINDS = {
    "piedra": {"long": {4: ["muro_piedra", "muro_piedra_musgo_01", "muro_piedra_musgo_02", "muro_piedra_musgo_03"]},
               "short": {2: ["muro_piedra_corto"], 1: ["segmento_muro_piedra_01", "segmento_muro_piedra_02"]},
               "pilar": ["pilar_muro_01", "pilar_muro_02"], "pilar_every": 8.0, "pilar_scale": 1.12,
               "corner_pilar": True, "tone": True},
    "reja": {"long": {4: ["reja_hierro_larga", "reja_hierro_con_pilares"]}, "short": {1: ["reja_hierro_corta"]},
             "pilar": ["pilar_muro_03"], "pilar_every": 8.0, "pilar_scale": 1.12, "corner_pilar": True, "tone": True},
    "bajo": {"long": {1: ["muro_piedra_bajo"]}, "short": {},
             "pilar": ["pilar_muro_02"], "pilar_every": 0.0, "pilar_scale": 1.0, "corner_pilar": True, "tone": True},
    # Madera: sin pilares salvo en las entradas (jambas de piedra: cierran el extremo
    # sin poste de la tirada).
    "estacas": {"long": {2: ["valla_estacas_larga"]}, "short": {1: ["valla_estacas_corta", "valla_estacas_media"]},
                "pilar": ["pilar_muro_01"], "pilar_every": 0.0, "pilar_scale": 1.0, "corner_pilar": False, "tone": False},
    "tablas": {"long": {2: ["valla_madera_baja", "valla_madera_con_enredadera"]}, "short": {},
               "pilar": ["pilar_muro_01"], "pilar_every": 0.0, "pilar_scale": 1.0, "corner_pilar": False, "tone": False},
}
SPECIAL_PIECES = {"porton_hierro": {"tone": True}, "porton_madera_barrera": {"tone": False}}  # un tramo cada uno
TONE_GROUP = "tono_piedra"

# Tiradas: (nodo, tipo, y base, puntos, opciones). Punto = (x, z) o (x, z, pieza):
# el tramo que llega a ese punto es esa pieza especial (portón). Una tirada empieza
# con poste y termina sin él; `start_pilar` / `end_pilar` ponen pilar en los
# extremos (por defecto: sí en piedra/rejas/bajo, no en madera). Extremos metidos
# en un edificio o contra otro muro: sin pilar. Pilares repetidos en un punto se omiten.
W = WALL_LINE
FENCES = [
    # Muro del pueblo (piedra, con musgo). El castillo es la puerta: el muro entra en
    # sus dos costados. El arroyo pasa por huecos en el muro norte y en el sur.
    ("MuroOeste", "piedra", 0.0, [(-43, -10), (W["x0"], -10), (W["x0"], W["z_south"]), (29, W["z_south"])],
     {"start_pilar": False}),
    ("MuroSurEste", "piedra", 0.0, [(35, W["z_south"]), (W["x1"], W["z_south"])], {}),
    ("MuroEste", "piedra", 0.0, [(35, W["z_north"]), (W["x1"], W["z_north"]), (W["x1"], W["z_south"])], {}),
    ("MuroNorteCentro", "piedra", 0.0, [(14, W["z_north"]), (29, W["z_north"])], {}),
    ("MuroNorteOeste", "piedra", 0.0, [(-33, -10), (-29, -10), (-29, W["z_north"]), (-14, W["z_north"])],
     {"start_pilar": False}),
    # Terraza de la iglesia: verja de hierro en todo el borde (hueco en la escalinata)
    # y verja con portón de hierro que cierra el jardín de detrás de la iglesia.
    ("PretilIglesia", "reja", 2.0, [(-3, -20.25), (-13.5, -20.25), (-13.5, -44.25), (-13.5, -47.25), (13.5, -47.25),
                                    (13.5, -44.25), (13.5, -20.25), (3, -20.25)], {}),
    ("VerjaJardinIglesia", "reja", 2.0, [(-13.5, -44.25), (-2, -44.25), (2, -44.25, "porton_hierro"), (13.5, -44.25)], {}),
    # Mirador: pretil de piedra bajo en los bordes exteriores de cada nivel.
    ("PretilMiradorOeste", "bajo", 1.0, [(-30.2, 8.25), (-30.75, 8.25), (-30.75, 2.75), (-29.6, 2.75)], {}),
    ("PretilMiradorNorte", "bajo", 2.0, [(-29.25, 2.75), (-25.75, 2.75)], {}),
    ("PretilMiradorEste", "bajo", 1.0, [(-27.8, 8.25), (-25.25, 8.25), (-25.25, 2.75)], {}),
    # Patios traseros (cerrados; el de la casa de piedra con entrada desde el camino sur).
    ("PatioCasaPiedraA", "tablas", 0.0, [(23.5, 7.5), (21.5, 7.5)], {"start_pilar": True}),
    ("PatioCasaPiedraB", "tablas", 0.0, [(25.5, 7.5), (29.5, 7.5), (29.5, 1.5), (21.5, 1.5)], {"start_pilar": True}),
    ("PatioTienda", "estacas", 0.0, [(-19.7, 1.6), (-24.5, 1.6), (-24.5, 5.4), (-19.7, 5.4)], {}),
    ("PatioCasaGrande", "estacas", 0.0, [(25, -11), (29, -11), (29, W["z_north"] + 0.25)], {}),
    ("PatioCasa3Pisos", "estacas", 0.0, [(-26.1, -11), (-29, -11)], {}),
    # Huertos (vacíos, suelo de tierra). Entrada = hueco con jambas de piedra; el
    # oeste tiene además un portón de madera (cerrado) para carros.
    ("HuertoOeste", "estacas", 0.0, [(-19, 16), (-14, 16), (-14, 22), (-26, 22), (-26, 21),
                                     (-26, 17, "porton_madera_barrera"), (-26, 16), (-21, 16)],
     {"start_pilar": True, "end_pilar": True}),
    ("HuertoEste", "tablas", 0.0, [(48, 2), (54, 2), (54, 8), (42, 8), (42, 2), (46, 2)],
     {"start_pilar": True, "end_pilar": True}),
]

# ----------------------------------------------------------------------------------
# Mercado, muebles y decoración (paso 3)
# ----------------------------------------------------------------------------------
# Escena: "s:<sprite>" (scenes/props/pueblo/sprites, billboard: la rotación no
# importa), "m:<modelo>" (scenes/props/pueblo: 3D y mobiliario, frente +Z) o
# "g:<golpeable>" (scenes/props: vasija/caja de la Fase 5).
# (grupo, nodo, escena, x, y, z, rot_y[, propiedades extra .tscn])
DECOR = [
    # --- Mercado: mitad norte de la plaza, a los dos lados del eje escalinata-pozo.
    # Fila A (z ≈ −14, mirando al sur) y fila B (z ≈ −9); entre ambas, un pasillo de
    # 2.5 m (z −12.3…−9.8). El anillo del pozo y el eje x −3.5…3.5 quedan libres.
    ("Mercado", "PuestoAzul", "m:puesto_mercado_azul", -9.5, 0, -14.2, 0),
    ("Mercado", "MesaMercancia", "m:mesa_mercado_con_mercancia", -6.3, 0, -13.8, 0),
    ("Mercado", "EstanteriaOeste", "s:estanteria_mercancia_01", -12.2, 0, -14.8, 0),
    ("Mercado", "CestaO1", "s:cesta_con_verduras_01", -7.6, 0, -12.6, 0),
    ("Mercado", "CestaO2", "s:cesta_con_verduras_02", -5.2, 0, -12.65, 0),
    ("Mercado", "VasijaO1", "s:vasija_03", -11.3, 0, -13.0, 0),
    ("Mercado", "VasijaO2", "s:vasija_08", -12.0, 0, -12.65, 0),
    ("Mercado", "TabureteVendedor", "s:taburete_01", -8.7, 0, -12.65, 0),
    ("Mercado", "PuestoRojoOeste", "s:puesto_mercado_rojo", -9.5, 0, -9.2, 0),
    ("Mercado", "CestaO3", "s:cesta_con_verduras_02", -7.4, 0, -9.0, 0),
    ("Mercado", "VasijaO3", "s:vasija_11", -11.6, 0, -9.1, 0),
    ("Mercado", "MesaPescaderia", "m:mesa_pescaderia", 6.8, 0, -13.8, 0),
    ("Mercado", "PuestoRojoEste", "s:puesto_mercado_rojo", 10.0, 0, -14.2, 0),
    ("Mercado", "EstanteriaEste", "s:estanteria_mercancia_02", 12.3, 0, -15.1, 0),
    ("Mercado", "CestaE1", "s:cesta_con_verduras_02", 8.5, 0, -12.65, 0),
    ("Mercado", "VasijaE1", "s:vasija_01", 5.3, 0, -12.65, 0),
    ("Mercado", "VasijaE2", "s:vasija_06", 11.9, 0, -12.65, 0),
    ("Mercado", "MesaMercanciaEste", "m:mesa_mercado_con_mercancia", 9.0, 0, -9.4, 0),
    ("Mercado", "CestaE2", "s:cesta_con_verduras_01", 7.2, 0, -9.3, 0),
    ("Mercado", "VasijaE3", "s:vasija_09", 10.9, 0, -9.2, 0),
    ("Mercado", "Tablon", "s:tablon_anuncios", -11.6, 0, -6.6, 0),
    # --- Muebles ---
    ("Muebles", "BancoAtrioOeste", "m:banco_con_respaldo_01", -5.5, 2, -21.3, 0),
    ("Muebles", "BancoAtrioEste", "m:banco_con_respaldo_01", 5.5, 2, -21.3, 0),
    ("Muebles", "BancoPozoOeste", "m:banco_01", -4.3, 0, -6.0, 90),
    ("Muebles", "BancoPozoEste", "m:banco_02", 4.3, 0, -6.0, -90),
    ("Muebles", "BancoArroyoSur", "m:banco_largo", 28.4, 0, 18.0, 90),
    ("Muebles", "BancoArroyoNorte", "m:banco_con_respaldo_02", 35.7, 0, -14.0, -90),
    # Terraza de taberna frente a la tienda (plaza, esquina suroeste); deja libre
    # una franja de 2 m delante del mostrador de la tienda.
    ("Taberna", "MesaTaburetes", "m:mesa_con_taburetes", -9.3, 0, 2.4, 0),
    ("Taberna", "MesaRedonda1", "m:mesa_redonda_01", -6.4, 0, 4.4, 0),
    ("Taberna", "MesaRedonda2", "m:mesa_redonda_03", -10.2, 0, 4.8, 0),
    ("Taberna", "Silla1", "s:silla_madera", -11.3, 0, 5.0, 0),
    ("Taberna", "Silla2", "s:silla_madera", -9.1, 0, 5.05, 0),
    ("Taberna", "Taburete1", "s:taburete_01", -6.4, 0, 3.3, 0),
    ("Taberna", "Taburete2", "s:taburete_02", -5.3, 0, 4.6, 0),
    ("Taberna", "Taburete3", "s:taburete_01", -7.5, 0, 4.7, 0),
    ("Taberna", "Vasija", "s:vasija_05", -12.0, 0, 5.6, 0),
    # --- Faroles (OmniLight cálida sin sombras, rango 7 m). Van en el lado NORTE de
    # las calles E-O: la cámara mira al norte y un farol al sur quedaría entre la
    # cámara y el héroe.
    ("Faroles", "EscalinataPieO", "s:farol_01", -3.8, 0, -17.3, 0),
    ("Faroles", "EscalinataPieE", "s:farol_01", 3.8, 0, -17.3, 0),
    ("Faroles", "EscalinataArribaO", "s:farol_02", -3.6, 2, -21.0, 0),
    ("Faroles", "EscalinataArribaE", "s:farol_02", 3.6, 2, -21.0, 0),
    ("Faroles", "CastilloO", "s:farol_03", -41.3, 0, -6.4, 0),
    ("Faroles", "CastilloE", "s:farol_03", -34.7, 0, -6.4, 0),
    ("Faroles", "CalleMayor1", "s:farol_04", -26.8, 0, -5.6, 0),
    ("Faroles", "CalleMayor2", "s:farol_04", -17.0, 0, -5.6, 0),
    ("Faroles", "PlazaNO", "s:farol_01", -12.8, 0, -5.6, 0),
    ("Faroles", "PlazaNE", "s:farol_01", 12.8, 0, -5.6, 0),
    ("Faroles", "PlazaSO", "s:farol_02", -4.6, 0, 5.6, 0),
    ("Faroles", "PlazaSE", "s:farol_02", 4.6, 0, 5.6, 0),
    ("Faroles", "CalleMayor3", "s:farol_04", 25.2, 0, -5.6, 0),
    ("Faroles", "PuentePiedraO", "s:farol_03", 27.5, 0, -5.4, 0),
    ("Faroles", "PuentePiedraE", "s:farol_03", 39.6, 0, -5.4, 0),
    ("Faroles", "PuenteMaderaO", "s:farol_03", 27.5, 0, 9.6, 0),
    ("Faroles", "PuenteMaderaE", "s:farol_03", 39.6, 0, 9.6, 0),
    ("Faroles", "CalleEste1", "s:farol_04", 45.5, 0, 0.6, 0),
    ("Faroles", "CalleEste2", "s:farol_04", 55.5, 0, 0.6, 0),
    ("Faroles", "CaminoSur1", "s:farol_02", -8.0, 0, 9.6, 0),
    ("Faroles", "CaminoSur2", "s:farol_02", 14.0, 0, 9.6, 0),
    # --- Estandartes (rojo / azul / crema) ---
    ("Estandartes", "CastilloO", "s:estandarte_rojo", -44.2, 0, -6.2, 0),
    ("Estandartes", "CastilloE", "s:estandarte_azul_01", -31.8, 0, -6.2, 0),
    ("Estandartes", "PlazaPuerta", "s:estandarte_crema", -29.8, 0, -6.6, 0),
    ("Estandartes", "PlazaO", "s:estandarte_azul_02", -12.9, 0, -16.8, 0),
    ("Estandartes", "PlazaE", "s:estandarte_rojo", 12.9, 0, -16.8, 0),
    ("Estandartes", "Taberna", "s:estandarte_rojo_azul_pequeno", -13.4, 0, 6.4, 0),
    ("Estandartes", "IglesiaO", "s:estandarte_crema", -8.4, 2, -25.9, 0),
    ("Estandartes", "IglesiaE", "s:estandarte_blanco", 8.4, 2, -25.9, 0),
    # --- Estatuas y linternas ---
    ("Estatuas", "AngelJardin", "s:estatua_angel", 0.0, 2, -46.0, 0),
    ("Estatuas", "EncapuchadaMirador", "s:estatua_encapuchada", -26.3, 2, 3.5, 0),
    ("Estatuas", "CaballeroPuerta", "s:estatua_caballero_pequena", -45.5, 0, -4.0, 0),
    ("Estatuas", "LinternaTerrazaO", "s:linterna_piedra_01", -12.6, 2, -21.4, 0),
    ("Estatuas", "LinternaTerrazaE", "s:linterna_piedra_02", 12.6, 2, -21.4, 0),
    ("Estatuas", "LinternaMirador", "s:linterna_piedra_01", -30.1, 1, 3.5, 0),
    ("Estatuas", "LinternaArroyo", "s:linterna_piedra_02", 28.4, 0, 20.0, 0),
    # --- Detalles ---
    ("Detalles", "SenalArroyo", "s:poste_madera_cruz", 26.3, 0, 0.7, 0),
    ("Detalles", "Carreta", "m:carreta", 57.8, 0, 4.5, 90),
    ("Detalles", "MaceteroCasa3PisosO", "s:macetero_flores_01", -23.4, 0, -11.1, 0),
    ("Detalles", "MaceteroCasa3PisosE", "s:macetero_flores_02", -18.6, 0, -11.1, 0),
    ("Detalles", "MaceteroCasaGrandeO", "s:macetero_flores_02", 17.0, 0, -10.2, 0),
    ("Detalles", "MaceteroCasaGrandeE", "s:macetero_flores_01", 22.0, 0, -10.2, 0),
    ("Detalles", "MaceteroCasaComunO", "s:macetero_flores_01", 39.4, 0, -7.4, 0),
    ("Detalles", "MaceteroCasaComunE", "s:macetero_flores_02", 48.6, 0, -7.4, 0),
    ("Detalles", "MaceteroCasaCarretaO", "s:macetero_flores_02", 51.2, 0, -9.2, 0),
    ("Detalles", "MaceteroCasaCarretaE", "s:macetero_flores_01", 57.8, 0, -9.2, 0),
    ("Detalles", "MaceteroCasaPiedraN", "s:macetero_flores_01", 16.2, 0, 2.4, 0),
    ("Detalles", "MaceteroCasaPiedraS", "s:macetero_flores_02", 16.2, 0, 7.6, 0),
    ("Detalles", "MaceteroTienda", "s:macetero_flores_02", -14.1, 0, 6.3, 0),
    ("Detalles", "SillaCasaPiedra", "s:silla_madera", 15.2, 0, 8.6, 0),
    ("Detalles", "TabureteCasaComun", "s:taburete_02", 40.2, 0, -7.2, 0),
    ("Detalles", "TabureteCarreta", "s:taburete_01", 56.2, 0, 6.8, 0),
    # --- Golpeables (Fase 5): vasijas y cajas en rincones ---
    ("Golpeables", "VasijaPuerta", "g:vasija", -45.3, 0, 1.3, 0),
    ("Golpeables", "CajaPuerta", "g:caja", -44.6, 0, 0.2, 0),
    ("Golpeables", "CajaMercado", "g:caja", -5.0, 0, -16.3, 0),
    ("Golpeables", "VasijaMercado", "g:vasija", 5.0, 0, -16.3, 0),
    ("Golpeables", "VasijaHuerto", "g:vasija", -14.8, 0, 15.3, 0),
    ("Golpeables", "CajaCarreta", "g:caja", 55.6, 0, 7.6, 0),
    ("Golpeables", "VasijaIglesia", "g:vasija", -12.8, 2, -43.3, 0),
    ("Golpeables", "CajaPuenteMadera", "g:caja", 38.4, 0, 15.4, 0),
]

# Radio/semiancho de colisión (m) para las comprobaciones (sprites: cilindro del .tscn).
SPRITE_RADIUS = {"cesta_con_verduras": 0.25, "estandarte": 0.15, "estanteria_mercancia": 0.55, "estatua": 0.5,
                 "farol": 0.2, "linterna_piedra": 0.3, "macetero_flores": 0.3, "poste_madera": 0.12,
                 "silla_madera": 0.25, "tablon_anuncios": 0.5, "taburete": 0.22, "vasija": 0.3}
DECOR_HALF = {"puesto_mercado_rojo": (1.2, 0.6), "puesto_mercado_azul": (1.29, 0.86), "carreta": (1.58, 0.91),
              "vasija": (0.35, 0.35), "caja": (0.45, 0.45)}

# Zonas que el decorado debe dejar libres: (nombre, y, x0, x1, z0, z1).
DECOR_CLEAR = [
    ("Calle Mayor", 0, -28, 28, -5, 0),
    ("eje escalinata-pozo-camino sur", 0, -3.5, 3.5, -17, 10),
    ("anillo del pozo", 0, -3.9, 3.9, -9.9, -2.1),
    ("pasillo del mercado oeste", 0, -13, -4.5, -12.3, -9.85),
    ("pasillo del mercado este", 0, 4.5, 13, -12.3, -9.85),
    ("frente de la tienda", 0, -14.6, -12.6, 0, 5.85),
    ("pie de la escalinata", 0, -3, 3, -17, -15),
    ("plaza de la puerta (portón)", 0, -40.5, -35.5, -7, 2),
    ("camino sur", 0, -34, 59.7, 10, 14),
    ("enlace plaza-camino sur", 0, -4, 4, 6, 10),
    ("calle este", 0, 34, 59.7, -5, 0),
    ("calle del arroyo", 0, 35, 39, -5, 14),
    ("puente de piedra", 0, 27.8, 36.2, -3.9, -1.1),
    ("puente de madera", 0, 27.8, 36.2, 10.6, 13.4),
    ("entrada huerto oeste", 0, -20.75, -19.25, 14, 18),
    ("entrada huerto este", 0, 46.25, 47.75, 0, 4),
    ("entrada patio casa de piedra", 0, 23.75, 25.25, 6, 10),
    ("escalera del mirador", 0, -30, -28, 8.5, 11),
    ("puerta casa 3 pisos", 0, -22.3, -19.7, -11.6, -8.6),
    ("puerta casa grande", 0, 18.2, 20.8, -10.7, -7.7),
    ("puerta casa común", 0, 40.5, 47.5, -7.9, -4.9),
    ("puerta casa carreta", 0, 52.0, 57.0, -9.65, -6.65),
    ("puerta casa de piedra", 0, 13.7, 16.7, 3.7, 6.3),
    ("atrio (portal de la iglesia)", 2, -3, 3, -25.75, -20.25),
    ("pasillo detrás de la iglesia", 2, -12.4, 12.4, -44.0, -42.3),
    ("lados de la iglesia", 2, -11.0, -8.0, -42.3, -27.0),
    ("lados de la iglesia (E)", 2, 8.0, 11.0, -42.3, -27.0),
    ("mirador nivel 2", 2, -29.3, -26.9, 3.0, 6.0),
    ("mirador nivel 1", 1, -30.0, -25.5, 6.2, 8.2),
]


_PIECES = None


def decor_scene(spec):
    kind, name = spec.split(":")
    if kind == "s":
        return "res://scenes/props/pueblo/sprites/%s.tscn" % name
    if kind == "g":
        return "res://scenes/props/%s.tscn" % name
    if name in ("casa_comun", "casa_carreta"):
        return "res://scenes/props/%s.tscn" % name
    return "res://scenes/props/pueblo/%s.tscn" % name


def decor_half_extents(spec):
    name = spec.split(":")[1]
    if name in DECOR_HALF:
        return DECOR_HALF[name]
    for prefix, r in SPRITE_RADIUS.items():
        if name.startswith(prefix):
            return (r, r)
    global _PIECES
    if _PIECES is None:
        _PIECES = load_modular_pieces()
    info = _PIECES.get(name)
    if info and "bbox" in info:  # mobiliario: bbox [x0, x1, y0, y1, z0, z1]
        x0, x1, _, _, z0, z1 = info["bbox"]
        return (max(-x0, x1), max(-z0, z1))
    raise KeyError(spec)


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


def X(x=0.0, y=0.0, z=0.0, rot_y=0.0, sx=1.0, sy=1.0, sz=1.0):
    """Como R() pero con escala local: base = Rot(Y) * Escala(sx, sy, sz)."""
    a = math.radians(rot_y)
    c, s = round(math.cos(a), 6), round(math.sin(a), 6)
    rows = [c * sx, 0, s * sz, 0, sy, 0, -s * sx, 0, c * sz]
    return "Transform3D(%s, %s, %s, %s)" % (", ".join(fmt(v) for v in rows), fmt(x), fmt(y), fmt(z))


def fit_pieces(length, kind):
    """Largos nominales de las piezas que cubren `length` y su escala X común.
    Prefiere piezas largas estiradas/encogidas ±12 %; si no, completa con cortas."""
    k = WALL_KINDS[kind]
    unit = list(k["long"])[0]
    n = max(1, round(length / unit))
    if 0.88 <= length / (n * unit) <= 1.12 or not k["short"]:
        return [unit] * n, length / (n * unit)
    parts = [unit] * int(length // unit)
    rest = round(length - sum(parts))
    for sl in sorted(k["short"], reverse=True):
        while rest >= sl:
            parts.append(sl)
            rest -= sl
    if not parts:
        parts = [min(k["short"])]
    return parts, length / sum(parts)


def fence_segments(points):
    """[(x0, z0, x1, z1, pieza_especial | None)] de una tirada."""
    return [(a[0], a[1], b[0], b[1], b[2] if len(b) > 2 else None) for a, b in zip(points, points[1:])]


def fence_rects():
    """(x0, x1, z0, z1, nodo) de cada tramo de las tiradas a nivel del suelo (con su grosor)."""
    out = []
    for name, _kind, y, pts, _ in FENCES:
        if y > 0.0:
            continue
        for x0, z0, x1, z1, _sp in fence_segments(pts):
            out.append((min(x0, x1) - 0.3, max(x0, x1) + 0.3, min(z0, z1) - 0.3, max(z0, z1) + 0.3, name))
    return out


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
    # Muros y vallas a nivel del suelo: ni calles, ni frentes de puertas, ni puentes,
    # escaleras o agua (los pretiles de terraza/mirador van arriba, sobre su borde).
    clear = [s for s in DIRT + STONE if not s[0].startswith(("Huerto", "Bajada"))]
    for _, scene, z in BRIDGES:
        clear.append(("puente " + scene, STREAM["x0"] - 1.2, STREAM["x1"] + 1.2, z - 1.4, z + 1.4))
    clear.append(("arroyo", STREAM["x0"], STREAM["x1"], -100, 100))
    clear.append(("escalinata", STAIRS_X[0] - 1.5, STAIRS_X[-1] + 1.5, TERRACE["z1"], TERRACE["z1"] + 4))
    clear.append(("escalera del mirador", MIRADOR["x"] + 1, MIRADOR["x"] + 3, MIRADOR["z"], MIRADOR["z"] + 2.5))
    for n, _, x, y, z, rot in BUILDINGS:
        if n == "Pozo" or y > 0:
            continue
        # 3 m libres delante de la puerta, a todo el ancho de la fachada.
        x0, x1, z0, z1 = rotated_rect(n)
        dx, dz = round(math.sin(math.radians(rot))), round(math.cos(math.radians(rot)))
        if dz:
            fz = z1 if dz > 0 else z0
            clear.append(("puerta " + n, x0, x1, min(fz, fz + 3 * dz), max(fz, fz + 3 * dz)))
        else:
            fx = x1 if dx > 0 else x0
            clear.append(("puerta " + n, min(fx, fx + 3 * dx), max(fx, fx + 3 * dx), z0, z1))
    for r in fence_rects():
        for s in clear:
            if overlap(r[:4], s[1:5], margin=0.05):
                problems.append("cerca %s bloquea %s" % (r[4], s[0]))
    problems += check_decor()
    return problems


def decor_rect(item):
    """Huella (x0, x1, z0, z1) de un objeto de DECOR (su colisión, ya rotada)."""
    group, name, scene, x, y, z, rot = item[:7]
    hx, hz = decor_half_extents(scene)
    if round(rot) % 180 != 0:
        hx, hz = hz, hx
    return (x - hx, x + hx, z - hz, z + hz)


def check_decor():
    """Mercado, muebles y decoración: que nada pise calles, pasillos, puertas,
    puentes, escaleras ni huecos de entrada, ni se solape con otro objeto."""
    problems = []
    rects = [(decor_rect(it), it) for it in DECOR]
    for (r, it) in rects:
        y = it[4]
        for zname, zy, *zr in DECOR_CLEAR:
            if abs(zy - y) < 0.5 and overlap(r, zr, margin=0.02):
                problems.append("%s/%s bloquea %s" % (it[0], it[1], zname))
    for i, (a, ia) in enumerate(rects):
        for b, ib in rects[i + 1:]:
            if abs(ia[4] - ib[4]) < 0.5 and overlap(a, b, margin=0.02):
                problems.append("solapan: %s / %s" % (ia[1], ib[1]))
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

    def inst(parent, name, scene_path, x, y, z, rot=0.0, extra="", no_fade=False, tone=False, xform=None):
        # no_fade: piezas de terreno (puentes, escaleras, acantilado) que no deben
        # desvanecerse con el héroe encima (sus paredes invisibles cortan los rayos del fader).
        # tone: piedra con el tono corregido por el nodo TonoPiedra (PieceTone).
        res = sc.res("PackedScene", scene_path)
        groups = (["no_camera_fade"] if no_fade else []) + ([TONE_GROUP] if tone else [])
        g = " groups=[%s]" % ", ".join('"%s"' % x for x in groups) if groups else ""
        sc.nodes.append(f'[node name="{name}" parent="{parent}"{g} instance=ExtResource("{res}")]\n'
                        f'transform = {xform or R(x, y, z, rot)}\n{extra}')

    def piece_scene(n):
        return "res://scenes/props/pueblo/%s.tscn" % n

    def build_fences():
        """Coloca las tiradas de FENCES: piezas encadenadas (largo ajustado con escala X),
        pilares en extremos/esquinas/cada N m y variantes alternadas sin repetir."""
        rng = random.Random(7)
        sc.nodes.append('[node name="Cercas" type="Node3D" parent="."]\n')
        pilars_done = set()
        last = {}  # tipo -> última variante (no repetir seguidas, también entre tiradas)

        def pick(options, key):
            choices = [o for o in options if o != last.get(key)] or options
            v = rng.choice(choices)
            last[key] = v
            return v

        for name, kind, y, pts, opt in FENCES:
            k = WALL_KINDS[kind]
            stone_like = kind in ("piedra", "reja", "bajo")
            start_pilar = opt.get("start_pilar", stone_like)
            end_pilar = opt.get("end_pilar", stone_like)
            parent = "Cercas/" + name
            sc.nodes.append(f'[node name="{name}" type="Node3D" parent="Cercas"]\n')
            count = [0]

            def place(scene, x, z, rot, sx=1.0, tone=False):
                inst(parent, "P%03d" % count[0], piece_scene(scene), 0, 0, 0, tone=tone, xform=X(x, y, z, rot, sx))
                count[0] += 1

            def pilar(x, z):
                key = (round(x, 2), round(y, 2), round(z, 2))
                if key in pilars_done:
                    return
                pilars_done.add(key)
                s = k["pilar_scale"]
                p = pick(k["pilar"], "pilar_" + kind)
                inst(parent, "Pilar%03d" % count[0], piece_scene(p), 0, 0, 0, tone=True, xform=X(x, y, z, 0, s, s, s))
                count[0] += 1

            segs = fence_segments(pts)
            since = 0.0
            for si, (x0, z0, x1, z1, special) in enumerate(segs):
                L = math.hypot(x1 - x0, z1 - z0)
                dx, dz = (x1 - x0) / L, (z1 - z0) / L
                rot = math.degrees(math.atan2(-dz, dx))  # +X local -> dirección del tramo
                if si == 0 and start_pilar:
                    pilar(x0, z0)
                elif si > 0 and (k["corner_pilar"] or special or segs[si - 1][4]):
                    pilar(x0, z0)  # esquina, o junto a un portón
                    since = 0.0
                if special:
                    place(special, x0, z0, rot, L / piece_length(special), tone=SPECIAL_PIECES[special]["tone"])
                    since = 0.0
                    continue
                parts, scale = fit_pieces(L, kind)
                pos = 0.0
                for i, nominal in enumerate(parts):
                    if i > 0 and k["pilar_every"] > 0 and since >= k["pilar_every"] - 0.01:
                        pilar(x0 + dx * pos, z0 + dz * pos)
                        since = 0.0
                    group = k["long"] if nominal in k["long"] else k["short"]
                    place(pick(group[nominal], kind + str(nominal)), x0 + dx * pos, z0 + dz * pos, rot, scale, tone=k["tone"])
                    pos += nominal * scale
                    since += nominal * scale
            if end_pilar:
                pilar(segs[-1][2], segs[-1][3])

    PACK_CACHE = load_modular_pieces()

    def piece_length(n):
        return PACK_CACHE[n]["length_m"]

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
        inst("Terreno", name, "res://scenes/props/pueblo/%s.tscn" % scene, STREAM["x0"] - 1.0, 0, z, no_fade=True,
             tone=scene == "puente_piedra")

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
        inst(tn, "AcantiladoFrente%d" % k, cliff, x, 0, t["z1"], 0, no_fade=True, tone=True)
        inst(tn, "AcantiladoFondo%d" % k, cliff, x + 4, 0, t["z0"], 180, no_fade=True, tone=True)
        x += 4
        k += 1
    k = 0
    z = iz1
    while z > iz0 + 0.01:  # lados: este (mira a +X) y oeste (mira a −X)
        inst(tn, "AcantiladoEste%d" % k, cliff, t["x1"], 0, z, 90, no_fade=True, tone=True)
        inst(tn, "AcantiladoOeste%d" % k, cliff, t["x0"], 0, z - 4, -90, no_fade=True, tone=True)
        z -= 4
        k += 1
    for i, sx in enumerate(STAIRS_X):
        inst(tn, "Escalinata%d" % (i + 1), "res://scenes/props/pueblo/escalera_piedra_larga_0%d.tscn" % (i + 1), sx, 0, t["z1"] + 3.0, no_fade=True, tone=True)

    # Mirador: plataforma de dos niveles con escaleras (como el ejemplo del catálogo).
    m = MIRADOR
    sc.nodes.append(f'[node name="Mirador" type="Node3D" parent="Terreno"]\ntransform = {R(m["x"], 0, m["z"])}\n')
    inst("Terreno/Mirador", "Plataforma", "res://scenes/props/pueblo/plataforma_cesped_dos_niveles.tscn", 0, 0, 0, no_fade=True, tone=True)
    inst("Terreno/Mirador", "EscaleraNivel1", "res://scenes/props/pueblo/escalera_piedra_01.tscn", 2.0, 0, 1.5, no_fade=True, tone=True)
    inst("Terreno/Mirador", "EscaleraNivel2", "res://scenes/props/pueblo/escalera_piedra_02.tscn", 3.5, 1.0, -1.0, no_fade=True, tone=True)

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
    # Los bordes de la terraza y del mirador ya no tienen muros invisibles: los
    # cierran sus pretiles reales (verja de hierro / muro bajo) en FENCES.

    # --- Muros, vallas, rejas y portones ---
    build_fences()

    # --- Mercado, muebles y decoración (DECOR) ---
    sc.nodes.append('[node name="Decoracion" type="Node3D" parent="."]\n')
    groups_done = set()
    for group, name, spec, x, y, z, rot, *extra in DECOR:
        if group not in groups_done:
            sc.nodes.append(f'[node name="{group}" type="Node3D" parent="Decoracion"]\n')
            groups_done.add(group)
        inst("Decoracion/" + group, name, decor_scene(spec), x, y, z, rot, extra=extra[0] if extra else "")
    # Tono de la piedra (grupo tono_piedra): más gris bajo el sol cálido; no toca edificios.
    tone_script = sc.res("Script", "res://scripts/levels/piece_tone.gd")
    sc.nodes.append(f'[node name="TonoPiedra" type="Node" parent="."]\nscript = ExtResource("{tone_script}")\n')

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
    # Muros, vallas y rejas (piedra gris, reja negra, madera marrón, portones en amarillo).
    colors = {"piedra": (205, 205, 200), "reja": (30, 30, 35), "bajo": (160, 160, 150), "estacas": (110, 70, 30), "tablas": (140, 95, 45)}
    for _, kind, _y, pts, _ in FENCES:
        for x0, z0, x1, z1, special in fence_segments(pts):
            d.line([P(x0, z0), P(x1, z1)], fill=(255, 200, 0) if special else colors[kind], width=7 if special else 4)
    # Decoración (paso 3): huella de cada objeto, color por grupo; faroles en amarillo.
    deco_colors = {"Mercado": (230, 90, 70), "Muebles": (120, 70, 30), "Taberna": (160, 100, 40), "Faroles": (255, 230, 60),
                   "Estandartes": (60, 90, 220), "Estatuas": (235, 235, 235), "Detalles": (220, 120, 200), "Golpeables": (255, 140, 0)}
    for it in DECOR:
        r = decor_rect(it)
        d.rectangle([P(r[0], r[2]), P(r[1], r[3])], fill=deco_colors[it[0]], outline=(0, 0, 0))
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
                        "Escalinata": (0, -18.5), "Calle del arroyo": (37, 4), "Huerto": (-20, 19), "Huerto ": (48, 5),
                        "Jardín (portón)": (0, -46), "Patio": (25.5, 4.5)}.items():
        d.text(P(x, z), txt, fill=(255, 250, 220), font=font, anchor="mm", stroke_width=3, stroke_fill=(30, 20, 10))
    d.text(P(-50, z1 - 2), "N ↑ (cámara mira al norte) · 1 cuadro = 10 m · flecha amarilla = puerta · cuadros: rojo mercado, marrón muebles, "
           "amarillo farol, azul estandarte, blanco estatua/linterna, rosa detalles, naranja golpeable",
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
             "Calle este": (52, -2.5), "Terraza de la iglesia (+2 m)": (-27, -28), "Escalinata": (7.5, -18.5),
             "Puente de piedra": (32, -5.6), "Puente de madera": (32, 15.2), "Arroyo (cauce hundido)": (32, 21.5),
             "Mirador (+1/+2 m)": (-25, 1.8), "Huerto oeste": (-20, 19), "Huerto este": (48, 5),
             "Jardín cerrado (portón de hierro)": (0, -45.8), "Patio": (25.5, 4.5), "Muro del pueblo": (12, 25.8)}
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
