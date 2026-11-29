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
    "TerrazaIglesia": (-10.6, 2.0, -32.0),
    "HuertoOeste": (-20.0, 0.0, 19.5),
    "HuertoEste": (47.0, 0.0, 5.0),
    "Mercado": (-3.5, 0.0, -7.5),
    "CalleMayor": (-22.0, 0.0, -2.5),
    "Taberna": (-11.0, 0.0, 7.6),
    "IglesiaPlaza": (0.0, 0.0, -11.0),
    "Arroyo": (36.8, 0.0, -6.5),
    "CalleMayorEste": (25.0, 0.0, -7.0),
    "RinconPatio": (24.5, 0.0, 5.0),
    "RinconIglesia": (10.0, 2.0, -38.5),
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
    ("Faroles", "PlazaSO", "s:farol_02", -4.6, 0, 9.6, 0),
    ("Faroles", "PlazaSE", "s:farol_02", 4.6, 0, 9.6, 0),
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

# ----------------------------------------------------------------------------------
# Vegetación y rincones (paso 4)
# ----------------------------------------------------------------------------------
# Todo sprite del pack (árbol principal = arbol_01/02, para que combine con el resto).
# Los nodos van al grupo `viento`: SpriteWind (scripts/levels/sprite_wind.gd) les
# pone el shader de viento. Árboles: tronco con colisión + CameraOccluder (se
# desvanecen si tapan). Arbustos/flores/cultivos decorativos: sin colisión.
VEG_SEED = 11
TREES = ["arbol_01", "arbol_02"]
BUSHES = ["arbusto", "arbusto_alto", "arbusto_bajo", "arbusto_pequeno", "arbusto_seco"]
FLOWERS = ["flores_azules", "flores_blancas_01", "flores_blancas_02", "flores_blancas_y_moradas", "flores_moradas_01",
           "flores_moradas_02", "flores_rosas", "flores_pequenas_01", "flores_pequenas_02", "flores_pequenas_04",
           "flores_pequenas_05"]

# Bosque fuera de la muralla: dardos con distancia mínima; denso junto al muro y más
# ralo al alejarse. Zona: FOREST_RECT menos el pueblo, la terraza y el arroyo. Al sur
# solo desde z = FOREST_SOUTH_Z: más cerca quedaría entre la cámara y el camino sur.
FOREST_RECT = (-78.0, 90.0, -72.0, 48.0)
FOREST_SOUTH_Z = 33.0
FOREST_MIN_DIST = 3.6
FOREST_MAX = 230

# Árboles dentro del pueblo (siempre al NORTE de las calles: no tapan al héroe).
# (x, z, sprite, escala)
INNER_TREES = [
    (-46.0, -8.0, "arbol_02", 0.9),    # plaza de la puerta, junto al muro y el castillo
    (-31.0, -8.4, "arbol_01", 0.85),   # plaza de la puerta, lado este del castillo
    (-27.3, -18.0, "arbol_02", 0.85),  # patio de la casa de 3 pisos
    (26.0, -13.6, "arbol_01", 0.8),    # patio de la casa grande, junto al arroyo
    (36.8, -18.5, "arbol_01", 1.0),    # orilla este, norte
    (37.4, -10.8, "arbol_02", 0.9),    # orilla este, frente al banco
    (49.9, -16.5, "arbol_02", 0.8),    # entre la casa común y la casa carreta
    (59.0, -16.5, "arbol_01", 0.85),   # esquina noreste
]
# Acento: árbol de otoño 3D (arbol_otono). Probado en el patio de la casa grande:
# no combina con los sprites (copa rojiza-violeta, modelado liso junto al pixel art),
# así que no se usa. (x, z, escala, hue_variation, canopy_saturation)
AUTUMN_TREES = []

# Arbustos decorativos a mano: (x, y, z, sprite | None = al azar)
BUSH_SPOTS = [
    # Lados de las casas y esquinas de fachadas (sin tapar puertas).
    (-26.0, 0, -13.6, None), (-25.9, 0, -15.8, None), (-15.9, 0, -14.0, None), (-15.8, 0, -16.6, None),
    (14.25, 0, -13.5, "arbusto_alto"), (24.9, 0, -12.2, None), (38.2, 0, -9.2, None), (38.3, 0, -12.6, "arbusto_alto"),
    (58.9, 0, -10.4, None), (-43.6, 0, -7.4, None), (-32.4, 0, -7.6, "arbusto_pequeno"),
    (-19.0, 0, 0.9, "arbusto_pequeno"), (21.6, 0, 0.9, "arbusto_pequeno"),
    # Alrededor de la iglesia (terraza, +2 m): pegados a los muros laterales y a las esquinas.
    (-7.85, 2, -29.5, None), (-7.85, 2, -33.5, "arbusto_alto"), (-7.85, 2, -38.0, None), (-7.85, 2, -41.0, None),
    (7.85, 2, -29.0, None), (7.85, 2, -32.8, None), (7.85, 2, -37.5, "arbusto_alto"),
    (-12.9, 2, -24.6, None), (-12.9, 2, -31.0, None), (-12.9, 2, -36.5, None), (12.9, 2, -25.0, None),
    (12.9, 2, -30.6, None), (12.9, 2, -35.8, None), (-8.6, 2, -22.0, "arbusto_pequeno"), (8.6, 2, -22.0, "arbusto_pequeno"),
    # Mirador: nivel alto.
    (-25.9, 2, 4.4, "arbusto_pequeno"),
]
# Grupitos de flores a mano: (x, y, z, cantidad)
FLOWER_SPOTS = [
    # Junto a las bancas.
    (-7.2, 2, -21.0, 4), (7.2, 2, -21.0, 4), (4.5, 0, -7.6, 3), (-4.5, 0, -7.6, 3), (35.5, 0, -15.6, 4), (28.7, 0, 16.4, 4),
    # Junto a los maceteros de las casas.
    (-24.1, 0, -11.0, 3), (-17.9, 0, -11.0, 3), (16.3, 0, -10.1, 3), (22.7, 0, -10.1, 3), (40.1, 0, -7.3, 3),
    (47.9, 0, -7.3, 3), (16.2, 0, 1.6, 3), (-14.8, 0, 6.9, 3),
    # Jardín cerrado de la iglesia (alrededor del ángel).
    (-2.6, 2, -46.0, 5), (2.6, 2, -45.8, 5), (-6.5, 2, -46.3, 4), (6.8, 2, -45.6, 4), (-10.6, 2, -45.8, 4), (10.4, 2, -46.2, 4),
    (-1.2, 2, -45.1, 3), (1.3, 2, -46.7, 3),
    # Terraza de la iglesia: esquinas del atrio y a los pies de los muros.
    (-9.6, 2, -26.4, 4), (9.6, 2, -26.4, 4), (-12.8, 2, -28.0, 3), (12.8, 2, -33.0, 3),
    # Mirador (nivel alto, junto a la estatua) y patio de la casa de piedra.
    (-25.9, 2, 5.4, 4), (-26.2, 2, 2.95, 3), (25.6, 0, 2.2, 4), (27.0, 0, 6.8, 3),
    # Patio de la tienda y de la casa de 3 pisos, orillas.
    (-22.0, 0, 3.4, 4), (-27.8, 0, -13.0, 3), (36.0, 0, -9.0, 3), (28.6, 0, -9.0, 3),
]

# Huertos: filas de cultivos (arbusto_bajo / arbusto_pequeno / flores_pequenas_*).
# (nombre, x0, x1, z de cada fila, hueco del pasillo (x0, x1), cultivo por fila, cestas)
HUERTOS_VEG = [
    ("HuertoOeste", -25.3, -14.7, [17.3, 18.5, 19.7, 20.9], (-20.75, -19.25),
     ["arbusto_pequeno", "flores_pequenas_01", "arbusto_bajo", "flores_pequenas_04"], [(-15.1, 16.9), (-25.1, 21.3)]),
    ("HuertoEste", 42.7, 53.3, [3.3, 4.5, 5.7, 6.9], (46.25, 47.75),
     ["arbusto_bajo", "flores_pequenas_05", "arbusto_pequeno", "flores_pequenas_02"], [(53.1, 2.8), (43.0, 7.3)]),
]
CROP_SPACING = {"arbusto_bajo": 1.25, "arbusto_pequeno": 0.8}  # flores_pequenas_*: 0.5

# Rincones para explorar: arbustos golpeables, vasijas y cajas con botín.
# (rincón, tipo, x, y, z). Los arbustos de rincón sueltan monedas/corazones (40 %).
RINCONES = [
    # 1) Detrás de la iglesia, esquina noreste de la terraza.
    ("RinconIglesia", "arbusto", 12.6, 2, -41.4), ("RinconIglesia", "arbusto", 12.5, 2, -40.2),
    ("RinconIglesia", "arbusto", 11.6, 2, -40.9), ("RinconIglesia", "vasija", 12.7, 2, -39.0),
    # 2) Patio trasero de la casa de piedra (entrada por el hueco del camino sur).
    ("RinconPatio", "arbusto", 28.5, 0, 2.5), ("RinconPatio", "arbusto", 28.6, 0, 3.7), ("RinconPatio", "arbusto", 27.4, 0, 2.4),
    ("RinconPatio", "vasija", 22.4, 0, 2.5), ("RinconPatio", "caja", 22.5, 0, 3.9),
    # 3) Mirador: franja oeste del nivel bajo.
    ("RinconMirador", "arbusto", -30.1, 1, 4.6), ("RinconMirador", "arbusto", -30.1, 1, 5.7),
    # 4) Orilla del arroyo, esquina suroeste (junto al muro sur).
    ("RinconArroyo", "arbusto", 24.8, 0, 22.6), ("RinconArroyo", "arbusto", 25.9, 0, 23.0), ("RinconArroyo", "arbusto", 27.0, 0, 22.6),
    ("RinconArroyo", "vasija", 23.8, 0, 23.0),
    # Grupos en caminos laterales (sin botín extra: solo hojas, reaparecen).
    ("CaminoHuertoOeste", "arbusto", -28.0, 0, 17.0), ("CaminoHuertoOeste", "arbusto", -28.6, 0, 18.1),
    ("CaminoHuertoOeste", "arbusto", -27.6, 0, 19.2), ("OrillaEsteSur", "arbusto", 36.0, 0, 19.5),
    ("OrillaEsteSur", "arbusto", 36.9, 0, 20.4), ("OrillaEsteSur", "arbusto", 35.8, 0, 21.3),
]
LOOT_RINCONES = ("RinconIglesia", "RinconPatio", "RinconMirador", "RinconArroyo")
GOLPEABLE_RADIUS = {"arbusto": 0.45, "vasija": 0.35, "caja": 0.45}

# Calles principales que los árboles no deben tapar (un árbol al sur de una calle,
# a menos de 13 m, queda entre la cámara y el héroe).
TREE_STREETS = ("Plaza", "Calle Mayor", "Plaza de la puerta", "Camino sur", "Calle este",
                "Calle del arroyo (orilla este)", "Enlace plaza-camino sur")


def tree_blocks_street(x, z):
    for name, x0, x1, z0, z1 in DIRT + STONE:
        if name in TREE_STREETS and x0 - 2.5 <= x <= x1 + 2.5 and z > z0 and z - 13.0 < z1:
            return name
    return None


def veg_obstacles(y):
    """Rectángulos que la vegetación (a la altura y) no debe pisar."""
    rects = []
    if y == 0:
        rects += [(r, n) for n, r in ((n, rotated_rect(n)) for n, *_ in BUILDINGS)]
        rects += [((x0, x1, z0, z1), n) for n, x0, x1, z0, z1 in DIRT + STONE if not n.startswith("Huerto")]
        rects.append(((STREAM["x0"] - 0.4, STREAM["x1"] + 0.4, -200, 200), "arroyo"))
        rects.append(((TERRACE["x0"], TERRACE["x1"], TERRACE["z0"], TERRACE["z1"]), "terraza"))
        rects.append(((MIRADOR["x"], MIRADOR["x"] + 6, MIRADOR["z"] - 6, MIRADOR["z"]), "mirador"))
        rects += [((r[0], r[1], r[2], r[3]), "cerca " + r[4]) for r in fence_rects()]
    rects += [(tuple(zr), "libre: " + zn) for zn, zy, *zr in DECOR_CLEAR if zy == y]
    rects += [(decor_rect(it), "decor " + it[1]) for it in DECOR if it[4] == y]
    return rects


def circle_hits(x, z, r, rects):
    for rr, name in rects:
        if rr[0] - r < x < rr[1] + r and rr[2] - r < z < rr[3] + r:
            return name
    return None


def build_vegetation():
    """Lista de [(grupo, nodo, escena, x, y, z, escala, extra)] y avisos."""
    rng = random.Random(VEG_SEED)
    out, problems = [], []
    obst = {y: veg_obstacles(y) for y in (0, 1, 2)}
    spr = "res://scenes/props/pueblo/sprites/%s.tscn"

    # --- Bosque fuera de la muralla ---
    fx0, fx1, fz0, fz1 = FOREST_RECT
    inner = (WALL_LINE["x0"] - 1.5, WALL_LINE["x1"] + 1.5, WALL_LINE["z_north"] - 1.5, WALL_LINE["z_south"] + 1.5)
    terrace = (TERRACE["x0"] - 1.5, TERRACE["x1"] + 1.5, TERRACE["z0"] - 1.5, TERRACE["z1"])
    trees = []
    tries = 0
    while len(trees) < FOREST_MAX and tries < 40000:
        tries += 1
        x, z = rng.uniform(fx0, fx1), rng.uniform(fz0, fz1)
        if circle_hits(x, z, 0, [(inner, "pueblo"), (terrace, "terraza"),
                                 ((STREAM["x0"] - 2, STREAM["x1"] + 2, -200, 200), "arroyo")]):
            continue
        if WALL_LINE["z_south"] < z < FOREST_SOUTH_Z:
            continue
        d = max(inner[0] - x, x - inner[1], inner[2] - z, z - inner[3], 0)
        if rng.random() > max(0.12, 1.0 - max(d - 10.0, 0) / 22.0):
            continue
        if any((x - a) ** 2 + (z - b) ** 2 < FOREST_MIN_DIST ** 2 for a, b, *_ in trees):
            continue
        trees.append((x, z, rng.choice(TREES), rng.uniform(0.85, 1.2)))
    for i, (x, z, t, s) in enumerate(trees):
        out.append(("Bosque", "Arbol%03d" % i, spr % t, x, 0, z, s, ""))
    # --- Árboles dentro del pueblo ---
    for i, (x, z, t, s) in enumerate(INNER_TREES):
        hit = circle_hits(x, z, 0.35 * s, obst[0])
        if hit:
            problems.append("árbol interior %d pisa %s" % (i, hit))
        if tree_blocks_street(x, z):
            problems.append("árbol interior %d tapa %s" % (i, tree_blocks_street(x, z)))
        out.append(("ArbolesPueblo", "Arbol%02d" % i, spr % t, x, 0, z, s, ""))

    # --- Arbustos decorativos: a mano + al pie de los muros y en las orillas ---
    bushes = list(BUSH_SPOTS)
    flower_spots = list(FLOWER_SPOTS)
    for name, kind, y, pts, _ in FENCES:
        if kind != "piedra":
            continue
        for x0, z0, x1, z1, _sp in fence_segments(pts):
            L = math.hypot(x1 - x0, z1 - z0)
            dx, dz = (x1 - x0) / L, (z1 - z0) / L
            for side in (1, -1):  # el lado de dentro del pueblo
                nx, nz = -dz * side, dx * side
                mx, mz = (x0 + x1) / 2 + nx * 0.8, (z0 + z1) / 2 + nz * 0.8
                if inner[0] + 1.5 < mx < inner[1] - 1.5 and inner[2] + 1.5 < mz < inner[3] - 1.5:
                    break
            t = rng.uniform(1.0, 4.0)
            while t < L - 0.5:
                px, pz = x0 + dx * t + nx * 0.75, z0 + dz * t + nz * 0.75
                for k in range(rng.choice((1, 1, 2, 3))):
                    bushes.append((px + dx * k * 0.7 + rng.uniform(-0.1, 0.1), 0, pz + rng.uniform(-0.15, 0.15), None))
                t += rng.uniform(3.0, 7.0)
    for bank_x in (STREAM["x0"] - 0.7, STREAM["x1"] + 0.7):
        z = WALL_LINE["z_north"] + 1.0
        while z < WALL_LINE["z_south"] - 1.0:
            bushes.append((bank_x + rng.uniform(-0.15, 0.15), 0, z, rng.choice(["arbusto", "arbusto_alto", "arbusto_bajo"])))
            z += rng.uniform(2.2, 4.5)
    n_b = 0
    for x, y, z, t in bushes:
        if circle_hits(x, z, 0.2, obst[y]):
            continue
        out.append(("Arbustos", "Arbusto%03d" % n_b, spr % (t or rng.choice(BUSHES)), x, y, z, rng.uniform(0.85, 1.15), ""))
        n_b += 1
        # Flores al pie de algunos arbustos de los muros.
        if t is None and rng.random() < 0.35:
            flower_spots.append((x + rng.uniform(-0.6, 0.6), y, z + rng.uniform(0.3, 0.6), rng.randint(2, 3)))

    # --- Flores en grupitos (2 colores por grupo, posiciones al azar en ~0.5 m) ---
    n_f = 0
    for x, y, z, n in flower_spots:
        kinds = rng.sample(FLOWERS, 2)
        for k in range(n):
            a, r = rng.uniform(0, math.tau), rng.uniform(0.0, 0.5)
            px, pz = x + math.cos(a) * r, z + math.sin(a) * r * 0.7
            if circle_hits(px, pz, 0.1, obst[y]):
                continue
            out.append(("Flores", "Flor%03d" % n_f, spr % rng.choice(kinds), px, y, pz, rng.uniform(0.85, 1.15), ""))
            n_f += 1

    # --- Huertos: filas de cultivos + cestas ---
    for name, x0, x1, rows, gap, crops, baskets in HUERTOS_VEG:
        for ri, (z, crop) in enumerate(zip(rows, crops)):
            step = CROP_SPACING.get(crop, 0.5)
            x = x0 + rng.uniform(0, 0.2)
            k = 0
            while x <= x1:
                if not (gap[0] - 0.25 < x < gap[1] + 0.25):
                    t = crop if not crop.startswith("flores_pequenas") else rng.choice([crop, crop, "flores_pequenas_02", "flores_pequenas_05"])
                    out.append(("Huertos", "%sF%dP%02d" % (name, ri, k), spr % t, x + rng.uniform(-0.06, 0.06), 0,
                                z + rng.uniform(-0.06, 0.06), rng.uniform(0.9, 1.1), ""))
                    k += 1
                x += step
        for bi, (bx, bz) in enumerate(baskets):
            out.append(("Huertos", "%sCesta%d" % (name, bi), spr % ("cesta_con_verduras_0%d" % (bi + 1)), bx, 0, bz, 1.0, ""))

    # --- Rincones: golpeables (comprobados contra calles y zonas libres) ---
    for i, (corner, kind, x, y, z) in enumerate(RINCONES):
        hit = circle_hits(x, z, GOLPEABLE_RADIUS[kind], obst[y])
        if hit:
            problems.append("rincón %s (%s %d) pisa %s" % (corner, kind, i, hit))
        out.append(("Rincones/" + corner, "%s%02d" % (kind.capitalize(), i), "res://scenes/props/%s.tscn" % kind,
                    x, y, z, 1.0, "loot" if (kind == "arbusto" and corner in LOOT_RINCONES) else ""))
    return out, problems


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
    problems += build_vegetation()[1]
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


# ----------------------------------------------------------------------------------
# Ambiente (Fase 4): hora del día, fondo, sombras de nubes, partículas y sonido.
# Todo son nodos reutilizables de scripts/ambient/; aquí solo se colocan.
# ----------------------------------------------------------------------------------
TIME_PRESETS = ["manana", "mediodia", "atardecer", "noche"]
DEFAULT_PRESET = "atardecer"
AMBIENT_CENTER = (6.0, -12.0)  # centro del pueblo + bosque (XZ)
HILLS = {"inner_radii": (92.0, 64.0), "depth": 60.0, "height_range": (14.0, 30.0)}
TREE_ROOTS = ["Vegetacion/Bosque", "Vegetacion/ArbolesPueblo"]
# DOF del pueblo (overrides de octopath_camera.tscn): un poco más de zona nítida
# que el default (la plaza y el mercado enteros) y desenfoque algo más suave.
CAMERA_DOF = ("dof_far_margin = 6.5\ndof_far_transition = 16.0\ndof_near_margin = 3.0\n"
              "dof_near_transition = 3.5\ndof_blur_amount = 0.085\n")


def build_ambient(sc):
    tod_script = sc.res("Script", "res://scripts/ambient/time_of_day.gd")
    preset_script = sc.res("Script", "res://scripts/ambient/time_of_day_preset.gd")
    presets = [sc.res("Resource", "res://resources/hora_del_dia/%s.tres" % n) for n in TIME_PRESETS]
    hills_script = sc.res("Script", "res://scripts/ambient/backdrop_hills.gd")
    clouds_script = sc.res("Script", "res://scripts/ambient/cloud_shadows.gd")
    parts_script = sc.res("Script", "res://scripts/ambient/ambient_particles.gd")
    sound_script = sc.res("Script", "res://scripts/ambient/ambient_sound.gd")

    def v2(a):
        return "Vector2(%s, %s)" % (fmt(a[0]), fmt(a[1]))

    roots = "Array[NodePath]([%s])" % ", ".join('NodePath("../../%s")' % r for r in TREE_ROOTS)
    sc.nodes.append('[node name="Ambiente" type="Node3D" parent="."]\n')
    sc.nodes.append('[node name="HoraDelDia" type="Node" parent="Ambiente" node_paths=PackedStringArray('
                    '"lighting", "world_environment", "vignette", "lamps_root")]\n'
                    f'script = ExtResource("{tod_script}")\n'
                    'presets = Array[ExtResource("%s")]([%s])\n' % (preset_script, ", ".join('ExtResource("%s")' % p for p in presets)) +
                    f'preset_index = {TIME_PRESETS.index(DEFAULT_PRESET)}\n'
                    'lighting = NodePath("../../Lighting")\nworld_environment = NodePath("../../WorldEnvironment")\n'
                    'vignette = NodePath("../../Vignette/Overlay")\nlamps_root = NodePath("../../Decoracion/Faroles")\n')
    sc.nodes.append(f'[node name="Colinas" type="MeshInstance3D" parent="Ambiente"]\nscript = ExtResource("{hills_script}")\n'
                    f'center = {v2(AMBIENT_CENTER)}\ninner_radii = {v2(HILLS["inner_radii"])}\n'
                    f'depth = {fmt(HILLS["depth"])}\nheight_range = {v2(HILLS["height_range"])}\n')
    sc.nodes.append(f'[node name="SombrasNubes" type="Decal" parent="Ambiente"]\nscript = ExtResource("{clouds_script}")\n'
                    f'center = {v2(AMBIENT_CENTER)}\n')
    sc.nodes.append(f'[node name="Particulas" type="Node3D" parent="Ambiente" node_paths=PackedStringArray("follow")]\n'
                    f'script = ExtResource("{parts_script}")\nfollow = NodePath("../../Player")\ntree_roots = {roots}\n')
    sc.nodes.append(f'[node name="Sonido" type="Node3D" parent="Ambiente" node_paths=PackedStringArray("follow")]\n'
                    f'script = ExtResource("{sound_script}")\nfollow = NodePath("../../Player")\n'
                    f'stream_x = {fmt((STREAM["x0"] + STREAM["x1"]) / 2)}\n'
                    f'stream_z_range = {v2((BOUNDS["z_north"], BOUNDS["z_south"]))}\nstream_y = {fmt(STREAM["water_y"])}\n'
                    f'tree_roots = {roots}\n')


def build_scene():
    sc = Scene()
    env = sc.res("Environment", "res://resources/pueblo_environment.tres")
    light_script = sc.res("Script", "res://scripts/levels/hd2d_lighting.gd")
    player = sc.res("PackedScene", "res://scenes/player/player.tscn")
    cam = sc.res("PackedScene", "res://scenes/camera/octopath_camera.tscn")
    vig = sc.res("PackedScene", "res://scenes/ui/vignette.tscn")
    hud = sc.res("PackedScene", "res://scenes/ui/hud.tscn")
    shader = sc.res("Shader", "res://shaders/ground_splat_hd2d.gdshader")
    splat = sc.res("Texture2D", "res://assets/textures/niveles/pueblo_principal_splat.png")
    water_shader = sc.res("Shader", "res://shaders/water_hd2d.gdshader")
    water_tex = sc.res("Texture2D", FLOOR_DIR + "agua.png")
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
    # Agua animada (shaders/water_hd2d.gdshader): orillas y puentes para la espuma.
    bz = [z for *_, z in BRIDGES] + [1e6] * (4 - len(BRIDGES))
    w, h = floor_size("agua")
    sc.sub.append('[sub_resource type="ShaderMaterial" id="WaterMat"]\nrender_priority = 0\n'
                  f'shader = ExtResource("{water_shader}")\nshader_parameter/albedo_texture = ExtResource("{water_tex}")\n'
                  f'shader_parameter/texture_size_m = Vector2({fmt(w)}, {fmt(h)})\n'
                  f'shader_parameter/bank_x = Vector2({fmt(STREAM["x0"])}, {fmt(STREAM["x1"])})\n'
                  'shader_parameter/bridge_z = Vector4(%s)\n' % ", ".join(fmt(z) for z in bz) +
                  f'shader_parameter/bridge_half_width = {fmt(BRIDGE_HALF_W)}\n')
    sc.sub.append('[sub_resource type="BoxMesh" id="BankMesh"]\nsize = Vector3(0.4, %s, 320)\n' % fmt(-STREAM["bed_y"]))
    sc.nodes.append(f'[node name="Agua" type="MeshInstance3D" parent="{a}"]\ntransform = {R(cx, STREAM["water_y"], 0)}\n'
                    f'mesh = SubResource("WaterMesh")\nmaterial_override = SubResource("WaterMat")\n')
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

    # --- Vegetación y rincones (paso 4) ---
    veg, _ = build_vegetation()
    coin = sc.res("PackedScene", "res://scenes/props/pickup_moneda.tscn")
    heart = sc.res("PackedScene", "res://scenes/props/pickup_corazon.tscn")
    loot = ('drop_chance = 0.4\ndrop_scenes = Array[PackedScene]([ExtResource("%s"), ExtResource("%s")])\n'
            'drop_weights = PackedFloat32Array(0.7, 0.3)\n' % (coin, heart))
    sc.nodes.append('[node name="Vegetacion" type="Node3D" parent="."]\n')
    made = set()
    counts = {}
    for group, name, scene, x, y, z, scale, extra in veg:
        path = "Vegetacion"
        for part in group.split("/"):
            if path + "/" + part not in made:
                sc.nodes.append(f'[node name="{part}" type="Node3D" parent="{path}"]\n')
                made.add(path + "/" + part)
            path += "/" + part
        res = sc.res("PackedScene", scene)
        wind = "cesta_con_verduras" not in scene and not scene.endswith(("vasija.tscn", "caja.tscn"))
        g = ' groups=["viento"]' if wind else ""
        sc.nodes.append(f'[node name="{name}" parent="{path}"{g} instance=ExtResource("{res}")]\n'
                        f'transform = {X(x, y, z, 0, scale, scale, scale)}\n{loot if extra == "loot" else ""}')
        counts[group.split("/")[0]] = counts.get(group.split("/")[0], 0) + 1
    autumn = sc.res("PackedScene", "res://scenes/props/arbol_otono.tscn")
    for i, (x, z, s, hue, sat) in enumerate(AUTUMN_TREES):
        sc.nodes.append(f'[node name="ArbolOtono{i}" parent="Vegetacion/ArbolesPueblo" instance=ExtResource("{autumn}")]\n'
                        f'transform = {X(x, 0, z, 35, s, s, s)}\ninstance_params = {{\n"canopy_saturation": {sat},\n"hue_variation": {hue}\n}}\n')
    print("vegetación:", ", ".join("%s %d" % kv for kv in counts.items()), "+ %d árbol(es) de otoño" % len(AUTUMN_TREES))
    wind_script = sc.res("Script", "res://scripts/levels/sprite_wind.gd")
    sc.nodes.append(f'[node name="Viento" type="Node" parent="."]\nscript = ExtResource("{wind_script}")\n')
    # Tono de la piedra (grupo tono_piedra): más gris bajo el sol cálido; no toca edificios.
    tone_script = sc.res("Script", "res://scripts/levels/piece_tone.gd")
    sc.nodes.append(f'[node name="TonoPiedra" type="Node" parent="."]\nscript = ExtResource("{tone_script}")\n')

    build_ambient(sc)

    # --- Puntos de vista (los usan tools/capture_pueblo.gd y tests/test_pueblo.gd) ---
    sc.nodes.append('[node name="PuntosDeVista" type="Node3D" parent="."]\n')
    for name, (x, y, z) in VIEWPOINTS.items():
        sc.nodes.append(f'[node name="{name}" type="Marker3D" parent="PuntosDeVista"]\ntransform = {R(x, y, z)}\n')

    # --- Jugador, cámara, overlays ---
    sc.nodes.append(f'[node name="Player" parent="." instance=ExtResource("{player}")]\ntransform = {R(*SPAWN)}\n')
    sc.nodes.append(f'[node name="OctopathCamera" parent="." node_paths=PackedStringArray("target") instance=ExtResource("{cam}")]\n'
                    f'target = NodePath("../Player")\n' + CAMERA_DOF)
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
        for ax, az, bx, bz, special in fence_segments(pts):
            d.line([P(ax, az), P(bx, bz)], fill=(255, 200, 0) if special else colors[kind], width=7 if special else 4)
    # Vegetación (paso 4): árboles (círculo verde oscuro), arbustos, flores, cultivos, golpeables.
    veg_colors = {"Bosque": (30, 80, 30), "ArbolesPueblo": (20, 110, 20), "Arbustos": (60, 140, 50), "Flores": (240, 120, 200),
                  "Huertos": (150, 200, 80), "Rincones": (255, 140, 0)}
    for group, _n, _sc, x, _y, z, sc_, _e in build_vegetation()[0]:
        g = group.split("/")[0]
        r = {"Bosque": 1.6, "ArbolesPueblo": 1.6, "Arbustos": 0.45, "Flores": 0.22, "Huertos": 0.25}.get(g, 0.45) * sc_
        (cx, cz) = P(x, z)
        d.ellipse([cx - r * S, cz - r * S, cx + r * S, cz + r * S], fill=veg_colors[g], outline=(0, 0, 0) if g == "Rincones" else None)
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
    for txt, (x, z) in {"TERRAZA +2 m": (-24, -44), "PLAZA": (-8, 3.5), "Calle Mayor": (-22, -2.5), "Calle este": (52, -2.5),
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
