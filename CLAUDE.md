# RPG HD-2D (Godot 4.7.2 · GDScript)

RPG 2.5D con estética HD-2D (sprites pixel art billboard en mundo 3D, bloom, DOF tilt-shift, niebla volumétrica). Renderer **Forward+** (obligatorio: la niebla volumétrica y SSAO no existen en Mobile/Compatibility).

## Cómo correr

Godot: `C:\Users\daniel\Downloads\GODOT\Godot_v4.7.2-stable_win64.exe` (usar `_console.exe` para ver logs en terminal).
Blender: `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` (usar en background: `-b --factory-startup --python <script> -- <args>`).

```bash
# Abrir el editor
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64.exe" -e --path .

# Jugar la escena principal (pueblo_principal; pueblo_test se abre con F6 en el editor)
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64.exe" --path .

# Verificación headless (importa recursos y corre ~120 frames; revisar SCRIPT ERROR / ERROR en la salida)
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --headless --path . --import
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --headless --path . --quit-after 120
```

Siempre correr la verificación headless después de cambiar scripts o escenas.

Tests (input simulado, headless): `tests/test_combat.gd`, `tests/test_terrain.gd` (escaleras, pendiente y puentes del ejemplo del catálogo) y `tests/test_pueblo.gd` (recorrido completo del pueblo principal + bloqueos) → deben imprimir `RESULTADO: OK (0 fallos)`.
```bash
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --headless --path . -s res://tests/test_combat.gd
```

## Estructura

```
project.godot            Config, Input Map, capas de física, calidad de sombras
scenes/
  pueblo_principal.tscn  Pueblo principal = escena principal (F5); generado por tools/build_pueblo_principal.py
  catalogo_assets.tscn   Catálogo de todos los assets del pueblo por categoría, con héroe de escala (generado)
  levels/                Niveles de prueba (pueblo_test.tscn)
  player/                player.tscn (CharacterBody3D)
  camera/                octopath_camera.tscn (Camera3D + CameraAttributesPractical)
  props/                 Props reutilizables: casa_comun, casa_carreta, arbol_otono (modelos 3D), golpeables, recogibles + placeholders
    pueblo/              Modelos 3D del pack (iglesia, castillo, casas, tienda, pozo, carreta, puesto azul; puesto rojo = sprite)
      sprites/           64 escenas Sprite3D del pack (generadas por build_town_pack.py)
  ui/                    Overlays (vignette.tscn, hud.tscn)
scripts/                 GDScript, espejando la estructura de scenes/ (player/, camera/, ...)
  combat/                Componentes de daño: hitbox, hurtbox, health, hit_info
  autoload/              GameFeel (hitstop, sacudida, sfx), PlayerStats (monedas, corazones)
  ambient/               Hora del día (TimeOfDay + presets), colinas de fondo, sombras de nubes, partículas, sonido ambiente
shaders/                 .gdshader (vignette, prop_hd2d, foliage_hd2d, ground_splat_hd2d, piece_hd2d[_double], sprite_wind_hd2d, water_hd2d, sky_hd2d, backdrop_hd2d, lamp_halo) + includes/ (hd2d_prop_common, hd2d_piece)
resources/               Recursos compartidos (.tres): hd2d_environment.tres, pueblo_environment.tres (cielo propio), hora_del_dia/ (presets), hero_frames.tres (generado)
tests/                   Tests con input simulado (correr con -s)
tools/                   Scripts de línea de comandos (build_pueblo_principal.py, capture_pueblo.gd, measure_fps.gd, build_sprite_frames.gd, optimize_model.py / build_modular_pieces.py / build_terrain_pieces.py / build_furniture_pieces.py para Blender, build_town_pack.py)
assets/sprites/<pj>/     Exports de PixelLab tal cual (metadata.json + PNGs) + sprite_import.json
assets/sprites/pueblo/   PNG del town_pack procesados (sin halo blanco) para los Sprite3D
assets/town_pack/        Pack original de PNG (fuente; tiene .gdignore). _indice.png + _lista.txt
assets/models/<grupo>/   Modelos optimizados (.glb + _albedo.png + .report.json), generados por optimize_model.py
assets/models/pueblo_pack/ Piezas modulares (muros, vallas, rejas, portones) generadas por build_modular_pieces.py: .glb + .json de medidas; texturas extraídas por Godot
assets/models/_source/   Originales (TRELLIS, etc.) tal cual; tiene .gdignore (Godot no los importa)
assets/textures/suelos/  Suelos repetibles (PNG + StandardMaterial3D .tres, UV triplanar en mundo)
assets/textures/niveles/ Splat maps de zonas de suelo por nivel (generados)
docs/                    diseno_pueblo.md (plano del pueblo) + capturas/
```

## Convenciones

- Archivos y carpetas en `snake_case`; nodos en `PascalCase`; `class_name` en PascalCase para scripts reutilizables.
- Identificadores de código en inglés, comentarios y docs en español.
- GDScript tipado estático (`var x: float`, `:=`), `@export` + `@export_group` para todo lo ajustable.
- Escala del mundo: **1 unidad = 1 metro**. Personaje ≈ 1.6 m.
- Movimiento en el plano XZ: input "arriba" = −Z (alejándose de la cámara), "abajo" = +Z.
- Las props van como escenas propias en `scenes/props/` e instanciadas en los niveles.
- Capas de física: 1 `world`, 2 `player`, 3 `enemies`, 4 `camera_occluder` (solo para los rayos del fader de cámara; nada choca con ella), 5 `hurtbox` (zonas que reciben golpes; el `Hitbox` del ataque la monitorea).
- Física 3D = **Jolt** (default en Godot 4.6+): las `Area3D` **no detectan `StaticBody3D`** por defecto. Por eso el daño es **Area-Area** (`Hitbox` ↔ `Hurtbox`), que sí funciona sobre cualquier tipo de cuerpo.
- Autoloads `GameFeel` y `PlayerStats`: los scripts del juego los usan como globales, pero un script de test cargado con `-s` se compila antes de registrarlos: en tests, acceder vía `root.get_node("GameFeel")` y no tipar variables con clases que los usen (`HittableProp`, `Pickup`).

## Input Map

| Acción | Teclas |
|---|---|
| `move_left/right/up/down` | WASD y flechas |
| `run` | Shift |
| `attack` | J y Espacio |
| (debug) siguiente hora del día | F1 (tecla directa en `TimeOfDay.debug_key`, no es acción del Input Map) |

## Player (`scripts/player/player.gd`)

- Velocidad `walk_speed`/`run_speed`, `acceleration`/`deceleration` exportados.
- `facing` (Vector2, espacio input) y `facing_3d` (Vector3) guardan la última dirección mirada; `get_facing_name()` devuelve una de 8: `right, down_right, down, down_left, left, up_left, up, up_right`.
- `get_anim_state()` → `idle | walk | run | attack`.
- `attack()`: bloquea movimiento y giro, reproduce `attack_<dir>` una vez y vuelve a idle/walk al terminar (`animation_finished`). Al empezar llama `AttackHitbox.begin_attack()` (nuevo `attack_id`); al llegar al frame de impacto **de esa dirección** llama `AttackHitbox.strike()`, que golpea a cada `Hurtbox` solapado (`hit_frames.attack.<dir>` del SpriteFrames; PixelLab no sincroniza el golpe entre direcciones). Sin animación de ataque usa `fallback_attack_duration`/`fallback_attack_hit_time`.
- Hitbox del ataque: esfera a `attack_reach` (0.55) del centro, a `attack_height` (0.9), radio `attack_radius` (0.35) → alcance 0.9 m, medido sobre el puño (0.72–0.86 m en los frames de impacto). Espada: subir reach/radius. `attack_damage`, `attack_knockback`; `show_hit_flash` muestra la esfera (debug).
- **Sprites**: nodo `Sprite` (AnimatedSprite3D) con billboard Y, filtro nearest, alpha cut Discard (proyecta sombra), `shaded`. `setup_sprite()` lee la metadata del SpriteFrames: `pixel_size = character_height / body_height_px` (héroe 1.65 m; puertas 1.7 m) y `offset.y = foot_offset_px` (pies en el origen = suelo). Sin SpriteFrames se muestra la cápsula placeholder.
- **Fallback de animaciones** (`_resolve_animation`, cacheado): misma dirección → vecinas de más cercana a más lejana (en diagonales primero la horizontal: `down_right → right → down`) → espejo `left↔right` con `flip_h` → estados alternativos (`run → walk → idle`, `attack → idle`, `idle →` frame 0 de walk en pausa). Funciona con 4 u 8 direcciones y con estados incompletos; al agregar animaciones no hay que tocar código.
- Velocidad de animación: FPS por estado en el SpriteFrames + multiplicadores `idle/walk/run_anim_speed`. Si `run` cae a `walk`, se acelera ×(run_speed/walk_speed).

## Combate (golpes, objetos reactivos, game feel)

- **Hacer golpeable cualquier cosa**: agregarle un `Health` (`scripts/combat/health.gd`: `max_hp`, `immortal`, señales `damaged`/`died`/`revived`) y un `Hurtbox` (`Area3D` con `hurtbox.gd`, capa 5, `monitorable`, con su forma; busca el `Health` hermano). Conectar a las señales para reaccionar.
- `Hitbox` (`hitbox.gd`, del atacante): monitorea la capa 5; `begin_attack()` por ataque y `strike(dir, source)` en el frame del golpe. Cada `Hurtbox` ignora un `attack_id` repetido → **un impacto por ataque**. Si acierta llama `GameFeel.impact()`.
- `HittableProp` (`scripts/props/hittable_prop.gd`): objeto reactivo configurable por exports (parpadeo blanco, retroceso/inclinación del nodo `Visual` en la dirección del golpe, número de daño, contador de golpes, rotura con `BreakParticles`, reaparición, botín con probabilidad y pesos). Estructura: `StaticBody3D` + `CollisionShape3D` + `Visual` (placeholder + `Sprite` Sprite3D oculto) + `Hurtbox` + `Health` (+ `BreakParticles`). Aspecto con sprites: `visual_variants` (escenas de sprite que se instancian en `Visual`, ocultando el placeholder y descartando sus colisiones) y `visual_variant` (-1 = por posición).
  - `arbusto.tscn` (1 golpe, hojas, reaparece a los 10 s, no reaparece encima del jugador), `muneco_entrenamiento.tscn` (inmortal, números y contador "Golpes: N", se inclina), `vasija.tscn` / `caja.tscn` (2 golpes, pedazos, 60% de soltar moneda 75% / corazón 25%).
- `Pickup` (`pickup.gd`, `pickup_moneda.tscn`, `pickup_corazon.tscn`): sale despedido (`pop_from`), gira y se recoge al tocarlo tras `pickup_delay`; suma en `PlayerStats` (monedas / curar corazón).
- `GameFeel` (autoload): `hitstop_seconds` 0.07 (`Engine.time_scale = 0` y restaura con un timer que ignora la escala; usa un token, **no** el reloj del sistema: comparar con el reloj dejaba el juego congelado), `shake_strength`/`shake_duration` (cámara: `h_offset`/`v_offset` en tiempo real), `sfx(nombre)` con sonidos placeholder generados por código (`hit`, `break`, `bush`, `coin`, `heart`, `swing`): para sonidos reales, reemplazar entradas de `GameFeel.sounds` por `AudioStream`. `mute` para tests.
- HUD (`scenes/ui/hud.tscn`): corazones y monedas desde `PlayerStats`.
- En `pueblo_test` → nodo `Breakables`: 8 arbustos en 3 grupos en los bordes, muñeco en la plaza (4.5, −2.8), 2 vasijas y 2 cajas junto a las casas (fuera de caminos, puertas y faroles).

## Pipeline de sprites (PixelLab → SpriteFrames)

1. Exportar el personaje de PixelLab y descomprimirlo tal cual en `assets/sprites/<pj>/` (con `metadata.json`).
2. Importar y generar:
   ```bash
   "/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --headless --path . --import
   "/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --headless --path . -s res://tools/build_sprite_frames.gd -- res://assets/sprites/hero res://resources/hero_frames.tres
   ```
3. Volver a correrlo cada vez que se regenere o agregue una animación. No editar `hero_frames.tres` a mano (se sobreescribe).

- Lee `states[].frames.rotations` (1 frame por dirección, prioridad baja) y `states[].frames.animations` (`{nombre: {direccion: [pngs]}}`). Sin metadata escanea `<anim>/<direccion>/*.png` y `<estado>/rotations/<direccion>.png`.
- Nombres de PixelLab → estado por palabra clave: idle/breath/stand → `idle`, walk → `walk`, run/sprint → `run`, attack/slash/swing/strike/punch/kick → `attack`. Direcciones `south/north-east/...` → `down/up_right/...`.
- `sprite_import.json` (opcional, en la carpeta del export): `aliases` (nombre exacto → estado; el héroe usa `"Cross_Punch": "attack"`), `fps`, `loop`, `hit_frame`.
- `hit_frame`: `"auto"` (default para attack) detecta por dirección el frame donde la silueta llega más lejos hacia donde mira; para `up`/`down` (golpe hacia/desde cámara, no medible en 2D) usa el promedio de las demás. Se puede forzar: `{"attack": 3}` o `{"attack": {"default": "auto", "up_left": 3}}`.
- **Lienzos mixtos**: PixelLab exporta algunos clips en otro tamaño (las `south` del héroe vienen en 68×68, el resto 48×48) y con los pies a distinta altura. El builder alinea cada clip por su línea de pies en un lienzo común con `AtlasTexture.margin` (héroe: 68×70, pies en fila 58).
- Guarda metadata en el SpriteFrames: `hit_frames` (`{estado: {dir: frame}}`), `foot_offset_px`, `body_height_px` (de la pose idle), `frame_height_px` (calculados con el bounding box opaco de los PNG).
- Import de PNG: `[importer_defaults]` en `project.godot` fuerza lossless, sin mipmaps y **`detect_3d` desactivado** (si no, Godot recomprime a VRAM S3TC + mipmaps al ver la textura en 3D y el pixel art se ensucia). El builder avisa si algún `.import` no cumple. El filtro nearest lo pone el nodo.

## Pipeline de modelos 3D (TRELLIS → Godot)

1. Guardar el original en `assets/models/_source/<grupo>/<nombre>.glb`.
2. Optimizar con Blender:
   ```bash
   "/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/optimize_model.py -- assets/models/_source/pueblo/casa_comun.glb assets/models/pueblo/casa_comun.glb --front +X --scale 12.3
   ```
   - Une mallas, rota el frente a **+Z** (`--front` = hacia dónde mira la puerta en el original, en ejes de Godot), escala (`--scale` o `--height`), pivote en el centro de la base, Decimate Collapse si pasa de `--max-faces` (20000), reduce texturas > `--max-tex` (2048), fuerza **metallic=0** (TRELLIS exporta metallic=1 → se ve casi negro).
   - `--fix-light-spots` (opt-in): rellena manchas pequeñas gris claro/blancas de la textura (artefactos de horneado de TRELLIS, p.ej. el "fondo" visto entre los rayos de una rueda) con el color vecino. Solo manchas < `--spot-max-area` px (600), así que paredes claras grandes no se tocan. Lo reduce pero no siempre lo elimina: si el entorno de la mancha también es claro, queda un tono apagado.
   - `--pivot trunk`: centra el pivote en el pie del tronco (vértices del 3% inferior) en vez del centro de la caja; para árboles con tronco inclinado.
   - Árbol otoño: `--height 6 --max-faces 6500 --pivot trunk --fix-light-spots` → 32.5k → 6.4k caras, 6.1 m, copa desde ~2.6 m.
   - `--remove-ground`: TRELLIS a veces genera un "suelo" (losas planas sueltas, a veces en cientos de fragmentos) bajo el modelo; sin quitarlo la huella es 1×1 y el modelo queda diminuto. Regla 1: partes planas en la base que cubren ≥85% de la huella; regla 2: partes enteras en el 10% inferior que se salen del núcleo (lo que está por encima del 12%).
   - `--auto-levels [--auto-levels-target 0.42]`: aclara texturas oscuras llevando el percentil 97 de luminancia al nivel de casa_comun/casa_carreta (0.36–0.44), así el mismo material da el mismo look. Solo aclara (máx. ×12; el pozo venía casi negro: ×6.4).
   - `--preview DIR`: 4 vistas con textura tras procesar + m/px, para elegir `--front` y medir la puerta.
   - **No usar `--fix-light-spots` en modelos con blancos reales** (rayas de toldo, piedra/revoque blanco): los borra. Solo para "fondos" horneados (ruedas de la carreta).
   - Pack del pueblo (todos con `--remove-ground --auto-levels`): iglesia `--front -Z --scale 16.5` (portal 3 m), casa_entramado_3_pisos `-Z ×23.8`, casa_entramado_grande `-Z ×9.85`, casa_piedra_techo_azul `+Z ×19.5`, castillo_con_torre `+Z ×20.3` (portón 2.5 m), tienda_con_toldo `+X ×19.2` (mostrador 1 m), carreta `+X ×10 --max-faces 10000 --fix-light-spots`, puesto_mercado_azul `+Z ×15.4 --max-faces 10000`, pozo_piedra `+Z ×3.4 --max-faces 10000`. **puesto_mercado_rojo.glb está roto** (TRELLIS solo generó el toldo): se usa el PNG como sprite.
   - Escenas de estos modelos: `python tools/build_town_pack.py models` (lee los `.report.json`; colisión de paredes ≤4 m o de la huella en objetos + `CameraOccluder`). Correcciones de color por modelo en `MATERIAL_OVERRIDES` (carreta: salió rojiza, tono 9° vs 30° del PNG → `hue_shift` 0.05, saturación 0.8, brillo 0.85).
   - Exporta el `.glb` **sin textura** + `<nombre>_albedo.png` aparte con un `.png.import` propio (VRAM + mipmaps: los `[importer_defaults]` del proyecto son para pixel art y harían titilar el modelo) + `<nombre>.report.json` (caras, tamaño, huella de paredes para la colisión).
   - Escala: medir la puerta en un render del original y apuntar a **puerta ≈ 1.8 m** (héroe 1.65 m). Casa común: ×12.3 → 10.5 × 7.0 × 12.2 m (`--front +X`). Casa carreta: ×7.9 → 7.9 × 7.3 × 4.7 m (`--front +Z --fix-light-spots`; la puerta está en una plataforma a ~1 m con escalones, ruedas en el suelo).
3. Escena en `scenes/props/<nombre>.tscn`: raíz `StaticBody3D` con `scripts/props/model_prop.gd` (`ModelProp`, `@tool`: aplica `material` como override a todas las mallas, e `instance_params` (Dictionary) como `instance uniform` por instancia), instancia del `.glb`, y colisión con cajas simples (paredes, sin aleros).
4. Material: `ShaderMaterial` con `shaders/prop_hd2d.gdshader` → `brightness`, `saturation`, `contrast`, `tint`, `hue_shift` (giro de tono en fracción de vuelta, + = rojo→amarillo; rotación YIQ), `roughness`, `specular` (ajustes en espacio perceptual). Casa común y casa carreta (mismos valores para que combinen): 1.12 / 1.2 / 1.06 / tinte (1, 0.96, 0.9) / 0.9 / 0.25. Más de ~1.25 de brillo con 1.3 de saturación quema los techos.
   - Vegetación: `shaders/foliage_hd2d.gdshader` (mismo ajuste de color y dither por el include común) + viento solo en la copa (vertex shader: `canopy_start/full`, `wind_strength` 0.03, `wind_speed`, `wind_direction` en ejes del MUNDO, `leaf_flutter`; fase distinta por árbol; también mueve la sombra) + tono por árbol con `instance_params`: `hue_variation` (-1 más rojo … +1 más naranja; **acerca** el tono a `hue_red`/`hue_orange` por el camino más corto, no lo rota: rotar volvía violetas los rosados) y `canopy_saturation`.
   - Colisión de árboles: solo un cilindro delgado en el tronco (el héroe pasa bajo la copa) + `CameraOccluder` cilíndrico en la copa.
6. **Varios árboles**: rotación Y aleatoria, escala 0.8–1.2 y `hue_variation`/`canopy_saturation` distintos por instancia, escritos en el `.tscn` (deterministas, editables). Rendimiento medido con 10 árboles (RTX 3060 Ti, 1600×900, vsync off): +0.4–0.5 ms/frame (254 → 231 FPS); cada árbol se dibuja también en las pasadas de sombra (4 cascadas del sol + omnis de faroles), por eso suben draw calls/triángulos más que las caras del modelo. No hace falta MultiMesh hasta decenas de árboles (y se perdería fader/colisión por árbol).
5. **Proxy de oclusión**: agregar un hijo `CameraOccluder` (StaticBody3D, grupo `camera_occluder_proxy`, `collision_layer = 8`, `collision_mask = 0`) con una caja que cubra todo el volumen visible (techo incluido). Sin él, solo la colisión de paredes dispara el desvanecido y un techo alto puede tapar al héroe sin detectarse.

## Pack del pueblo (assets/town_pack → sprites, suelos, catálogo)

```bash
python tools/build_town_pack.py            # sprites + escenas de modelos + suelos + catálogo (o: sprites|models|floors|catalog)
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --headless --path . --import
```
- **Escala de sprites por categoría, no única**: el pack dibuja los objetos pequeños enormes respecto a los edificios (con la escala de las puertas, ~0.033 m/px, una vasija mediría 2 m). Cada categoría tiene un sprite de referencia y una altura real (`SPRITE_CATEGORIES`: árbol 5.5 m, arbusto 0.9, flores 0.45, vasija 0.75, silla 1.0, estantería 2.0, farol 3.2, estandarte 3.0, estatua encapuchada 3.4, linterna 1.5…); toda la categoría comparte ese m/px y conserva su tamaño relativo.
- Sprite3D: billboard Y, nearest, alpha cut (proyecta sombra), shaded, pivote en la base (offset desde el bbox opaco), colisión de cilindro opcional (`Collision`), `CameraOccluder` en árboles, `OmniLight3D` cálida sin sombras en faroles (el sprite está en el plano de la luz). Fondo blanco: ninguno traía fondo; solo se quitan píxeles blanquecinos sueltos conectados al borde/transparencia (halo del recorte).
- Golpeables: `arbusto.tscn` y `vasija.tscn` usan `HittableProp.visual_variants` (arbusto_* / vasija_01..13); `visual_variant = -1` elige por posición, o fijar un índice.
- Suelos (`assets/textures/suelos/`): se recorta la cara superior del tile (sin bordes redondeados ni cara lateral) y se hace repetible mezclando una copia desplazada media vuelta solo en una franja junto a los bordes. 1 repetición = ancho_px × 0.03 m (~3 m). `agua` (X e Y) y `orilla_agua` (franja césped→piedras→agua, solo X) salen de `orilla_agua.png`. Los tiles son chicos: en áreas grandes se nota la repetición.
- `scenes/catalogo_assets.tscn` (generado, jugable con WASD): edificios 3D, objetos 3D, vegetación, mercado, luces/decoración, golpeables (variantes) y muestras de suelo, con un héroe de escala por fila y etiquetas.

## Piezas modulares (muros, vallas, rejas, portones)

```bash
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/build_modular_pieces.py -- [--only muro_piedra,porton_hierro] [--preview DIR]
python tools/build_town_pack.py catalog     # añade/actualiza sus filas en el catálogo (no reescribe assets)
```
- Modeladas por código en Blender a partir de los PNG de `assets/town_pack/` (referencia y textura; los PNG no se tocan, se embeben en el GLB). Low-poly: 1–20 caras por pieza.
- **Convención**: tramo de L m (1, 2, 4 o 6) en +X, **pivote en el centro de su poste inicial**, en el suelo, centrado en z=0. Incluye el poste inicial y los intermedios (en múltiplos de 0.5 m), **no el final**: se encadenan en x = 0, L, 2L… sin huecos ni postes dobles, y la tirada se cierra con un pilar suelto (`pilar_muro_*`, pivote centrado) en x = n·L. `valla_madera_esquina`: poste en el origen + lados hacia +X y hacia −Z.
- Alturas/grosores **estándar por tipo** (`TYPES`: piedra 1.0 m con pilares 1.4 × 0.5, tierra 1.8, estacas 1.2, tablas 0.9, reja 1.45/1.7, portón 2.2/2.4, barrera 1.25/1.6), no por PNG (el pack no tiene escala única): piezas del mismo tipo empalman a la misma altura; la textura se estira.
- Relleno `solid` (caja: muros de piedra/tierra) o `panel` (plano con alpha recortado, double-sided: rejas, portones, vallas de tablas/estacas, muro bajo de celosía). Postes = cajas. Cada cara usa su recorte del PNG; la franja superior del recorte (profundidad × 0.5, porque el pack está en 3/4 a ~30°) va a la **tapa** y el resto al frente (si no, la tapa se ve dos veces).
- Postes por pieza en `PIECES` (rangos de píxeles; la detección automática por alpha confunde trozos de piedra y el arco del portón con postes). Postes intermedios con ancho/alto proporcionales al PNG (remates finos).
- Material importado: alpha scissor 0.5, filtro nearest, cull back (macizo) / disabled (panel). Escena: `StaticBody3D` + GLB + caja de colisión (L × H × grosor); 26/26 frenan al héroe.
- Catálogo: fila de piezas (cada tramo + su pilar de cierre) y fila de tiradas encadenadas.

## Terreno caminable (escaleras, puentes, plataforma, pendiente, acantilado)

```bash
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/build_terrain_pieces.py -- [--only a,b] [--preview DIR]
python tools/build_town_pack.py catalog
```
- `tools/build_terrain_pieces.py` (reutiliza `build_modular_pieces.py`): misma salida (`assets/models/pueblo_pack/`, `scenes/props/pueblo/`), mismo estilo (PNG del pack como textura, low-poly). Colisiones por pieza en el `.json`/escena: `box`, `convex` (rampas) o `concave` (tablero del puente de piedra + pretiles).
- **Desniveles estándar de 1 m y 2 m**: escaleras cortas (`escalera_piedra_01/02/03`) 1 m, largas (`_larga_01/02`, 3 m de ancho) 2 m; plataforma de dos niveles 1 m y 2 m; acantilado 2 m; pendiente 1 m. Pendientes de las rampas: escaleras 33.7°, pendiente 14° (< 45°, el máximo del CharacterBody3D).
- **Pivotes**: terreno (plataforma 6×6, acantilado en tramos de 4×2, pendiente 4×3) en la esquina delantera-izquierda-inferior, ocupa +X y −Z; escaleras en el pie (borde delantero, centradas en X), suben hacia −Z — para apoyarla contra una cara en z = zf, ponerla en z = zf + `run_m`; puentes en el centro del extremo inicial, cruzan 6 m hacia +X con rampas de acceso de 1 m y paredes laterales invisibles (madera: tablero a 0.35 m; piedra: arco de 0.3 a 1.3 m).
- Escaleras: la colisión es una **rampa invisible** (prisma convexo), los peldaños son solo visuales.
- Tapas de césped con `assets/textures/suelos/suelo_cesped_02.png` repetido cada 3 m en coordenadas del mundo (los recortes de césped del PNG eran de 40–100 px y estirados se veían borrosos); las caras de roca usan su recorte del PNG. **Los recortes del PNG deben quedar dentro de la zona opaca** (los bordes del arte son irregulares y con alpha; con material opaco salen huecos/artefactos).
- Catálogo: fila "Terreno y estructuras caminables" + nodo `EjemploTerreno` (acantilado de 12 m + escalera larga, plataforma con escaleras a cada nivel, pendiente, arroyo de 4 m con los dos puentes). `tests/test_terrain.gd` lo recorre.

## Mobiliario (bancas y mesas)

```bash
"/c/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b --factory-startup --python tools/build_furniture_pieces.py -- [--only a,b] [--preview DIR]
python tools/build_town_pack.py catalog
```
- `tools/build_furniture_pieces.py` (reutiliza los dos anteriores): bancas (`banco_*`), mesas redondas (`mesa_redonda_*`), `mesa_con_taburetes`, `mesa_mercado_con_mercancia`, `mesa_pescaderia`. Misma salida y estilo.
- **Pivote en la base, al centro de la huella**; frente hacia +Z. Medidas reales: asiento 0.45 m (bancas 0.42 de fondo, 1.0–2.0 m de largo, respaldo hasta 1.0 m), mesas 0.75 m (pequeña 0.6), mesas de mercado/pescadería 0.8 m. Grosores generosos (tabla de asiento 0.12, tapas 0.10, patas 0.14–0.15) porque el pack dibuja muebles robustos.
- Tapas redondas: n-gono elíptico proyectado sobre la elipse de la tapa del PNG. Taburetes macizos (tocones).
- **Mercancía en expositor inclinado** (`DISPLAY_RISE` 0.7 m, ~42°) hacia el frente: con la cámara del juego (18°) una tapa horizontal se ve de canto; inclinada, la mercancía del PNG ocupa pantalla y se lee.
- Colisión: caja con la huella y la altura (12/12 frenan al héroe). Catálogo: fila "Mobiliario (bancas y mesas)".

## Pueblo principal (`scenes/pueblo_principal.tscn`)

Diseño completo, plano y capturas en `docs/diseno_pueblo.md`. Paso 1 (estructura): terreno, suelos, desniveles, arroyo, puentes y edificios. Paso 2: muros, vallas, rejas y portones. Paso 3: mercado, muebles, faroles y decoración. Paso 4: vegetación (bosque alrededor, árboles, arbustos, flores, cultivos) y rincones con golpeables. Fase 4: luces y ambiente (ver la sección "Ambiente y hora del día").

```bash
python tools/build_pueblo_principal.py      # splat map + escena + plano esquemático (docs/capturas/pueblo_plano_esquema.png)
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --headless --path . --import
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --headless --path . -s res://tests/test_pueblo.gd
"/c/Users/daniel/Downloads/GODOT/Godot_v4.7.2-stable_win64_console.exe" --path . -s res://tools/capture_pueblo.gd   # capturas con ventana -> docs/capturas/pueblo_*.png
python tools/build_pueblo_principal.py annotate   # rotula la captura cenital
```
- **Generado**: el plano vive en las tablas de `tools/build_pueblo_principal.py` (`BUILDINGS`, `STONE`/`DIRT`, `TERRACE`, `STREAM`, `BRIDGES`, `MIRADOR`, `BOUNDS`, `VIEWPOINTS`). Regenerar sobreescribe la `.tscn`: los pasos siguientes (muros, mercado, vegetación…) deben ir también al generador o en una escena aparte instanciada, no a mano en la escena generada. `check_layout()` avisa si un edificio pisa una calle o el arroyo.
- Orientación: cámara mira al norte (−Z) → edificios altos al norte, todos mirando al sur (+Z) o a la plaza; al sur de las calles solo lo bajo.
- **Suelo**: un plano de 320 m con `shaders/ground_splat_hd2d.gdshader`: splat map (R adoquín, G tierra, B césped, A<0.5 = hueco del cauce, se descarta) + bordes con ruido + 3 variantes por tipo mezcladas con manchas de ruido (`variant_scale`, umbrales por tipo `variant_b/c_threshold`). UV en coordenadas del mundo (tamaño de repetición = px × 0.03 m).
- **Arroyo**: cauce hundido (agua −0.3, lecho −0.7, orillas de piedra) + `BloqueoAgua` (cajas invisibles con huecos solo bajo los puentes). Puentes: pivote en x0 − 1.
- **Terraza de la iglesia** (+2 m): relleno (caja + plano con el mismo material) y `borde_cesped_acantilado` en los 4 lados (rot 0/90/−90/180); escalinata = `escalera_piedra_larga_01` + `_02` juntas (6 m).
- `Limites`: muros invisibles de respaldo solo en el perímetro (por fuera del muro de piedra); terraza y mirador los cierran sus pretiles reales. Suelo, límites y piezas de terreno en grupo `no_camera_fade` (si no, el fader desvanecía el puente con el héroe encima por sus paredes invisibles).
- **Muros/vallas** (`FENCES` + `WALL_KINDS`, colocados por `build_fences`): cada tirada es una polilínea de `(x, z)` (o `(x, z, "porton_hierro")` = ese tramo es un portón) con tipo `piedra`/`reja`/`bajo`/`estacas`/`tablas` y altura base. Encadena piezas (escala X común ±12 % para cuadrar el largo; si no, piezas cortas), pilares en extremos, esquinas y cada 8 m escalados ×1.12 (envuelven el poste del tramo en esa unión: sin z-fighting), variantes sin repetir seguidas (semilla fija). Una tirada empieza con poste y termina sin él: el extremo libre lo cierra un pilar (`start_pilar`/`end_pilar`; en madera = jambas de piedra de las entradas). Los portones tienen colisión (entradas **cerradas**); las caminables son huecos. No usar `valla_madera_esquina` ni `columna_piedra`. `check_layout()` avisa si un tramo a nivel del suelo pisa calles, frentes de puertas (3 m), puentes, escaleras o el arroyo.
- **Tono de la piedra**: nodo `TonoPiedra` (`scripts/levels/piece_tone.gd`, `PieceTone`, @tool) cambia en runtime/editor el material importado de las piezas del grupo `tono_piedra` por `shaders/piece_hd2d.gdshader` / `piece_hd2d_double` (cull según el original; textura nearest + alpha scissor + ajuste de color de `hd2d_prop_common` con `#define HD2D_PIXEL_ART`): saturación 0.55, tinte frío. Salta texturas con `suelo_` (tapas de césped); edificios y madera no están en el grupo. `capture_pueblo.gd -- <dir> sin_tono,<vistas>` captura sin el ajuste.
- **Decoración** (`DECOR`, nodo `Decoracion/<grupo>`): `(grupo, nodo, escena, x, y, z, rot)` con escena `s:<sprite>` / `m:<modelo o mueble>` / `g:<golpeable>`. `check_decor()` (dentro de `check_layout()`) compara la huella de colisión de cada objeto (`SPRITE_RADIUS`, `DECOR_HALF`, bbox de los muebles) con `DECOR_CLEAR` (calles, eje escalinata-pozo, anillo del pozo, pasillos del mercado, frente de la tienda, puertas, puentes, escaleras, huecos de huertos, atrio/pasillos de la terraza, mirador) y entre sí. Faroles siempre en el lado **norte** de las calles E-O (al sur tapan al héroe: la cámara mira al norte). Faroles = OmniLight sin sombras, rango 7: 20 luces ≤ 0.33 ms/frame (`tools/measure_fps.gd`, con ventana, mide FPS por punto de vista: todo / sin luces / sin vegetación).
- **Vegetación** (`build_vegetation()`, semilla fija; nodo `Vegetacion/<grupo>`): solo sprites del pack (`arbol_01/02`, `arbusto_*`, `flores_*`). Bosque procedural fuera de la muralla (`FOREST_*`: dardos con distancia mínima, más ralo al alejarse; al sur solo desde z 33). Árboles del pueblo (`INNER_TREES`) siempre al norte de las calles: `tree_blocks_street()` rechaza un árbol < 13 m al sur de una calle principal. Arbustos (`BUSH_SPOTS` + generados al pie de los muros y en las orillas), flores en grupitos (`FLOWER_SPOTS`, 2 colores al azar), cultivos en filas (`HUERTOS_VEG`) y golpeables en `RINCONES` (los de `LOOT_RINCONES` sueltan moneda/corazón al 40 %). Decorativos sin colisión; árboles y golpeables se comprueban contra edificios/calles/cercas/decor/`DECOR_CLEAR`. `arbol_otono` no combina con los sprites: `AUTUMN_TREES` vacío. ~612 sprites ≤ 0.16 ms/frame: sin MultiMesh.
- **Viento**: nodo `Viento` (`scripts/levels/sprite_wind.gd`, `SpriteWind`, @tool) pone `shaders/sprite_wind_hd2d.gdshader` (un material por textura) en los `Sprite3D` del grupo `viento`: billboard Y propio (mismo código que BILLBOARD_FIXED_Y), nearest + alpha scissor, dither de oclusión, balanceo cuadrático con la altura y fase por posición (árboles 0.025, arbustos 0.05, flores 0.08). Sprites < 0.6 m sin sombra. Para un sprite nuevo con viento basta meterlo en el grupo `viento`.
- `PuntosDeVista` (Marker3D): posiciones de las capturas; `capture_pueblo.gd` las recorre (+ "cenital" ortográfica sin niebla).

## Ambiente y hora del día (Fase 4, `scripts/ambient/`)

Nodos reutilizables; en el pueblo los coloca `build_ambient()` del generador bajo `Ambiente` (detalle, tablas y FPS en `docs/diseno_pueblo.md`).
- `TimeOfDay` (`HoraDelDia`, @tool, grupo `time_of_day`): aplica un `TimeOfDayPreset` (`resources/hora_del_dia/{manana,mediodia,atardecer,noche}.tres`) al nodo `Lighting` (sol/ambiente/niebla), al Environment (exposición, bloom, saturación/contraste, niebla emisiva, parámetros del cielo), a la viñeta (`Vignette/Overlay`) y a las OmniLight bajo `lamps_root` (multiplica la energía/alcance base guardados en metadata; agrega un `Halo` aditivo, `shaders/lamp_halo.gdshader`, porque la luz no ilumina su propio sprite). **F1** = siguiente horario con transición (`lerp_presets` interpola todos los float/Color: un campo nuevo del preset no necesita código). Por defecto atardecer (`DEFAULT_PRESET`). Los demás nodos leen `current` y escuchan `changed`.
- `BackdropHills` (`Colinas`, MeshInstance3D @tool): anillo de colinas generado por código (elipse interior, ancho, altura de cresta por ruido) con `shaders/backdrop_hd2d.gdshader` (copas por ruido + perspectiva aérea hacia `haze_color` del preset). Tapa el césped vacío que se veía arriba de la pantalla más allá del bosque; el DOF lo desenfoca.
- `CloudShadows` (`SombrasNubes`, Decal): textura de nubes repetible generada al cargar, se desplaza con `wind`; fuerza = `cloud_shadow_strength` del preset.
- `AmbientParticles`: polvo alrededor de `follow`, hojas desde las copas de los Sprite3D de `tree_roots` (emisión por puntos), luciérnagas de noche; cantidades por preset vía `amount_ratio`.
- `AmbientSound`: viento, pájaros (3D, desde árboles cercanos), agua (3D, punto del arroyo más cercano), grillos; generados por código a 16 kHz, volumen por preset, respeta `GameFeel.mute`.
- Cielo: `shaders/sky_hd2d.gdshader` en `resources/pueblo_environment.tres` (entorno propio del pueblo; `pueblo_test` sigue con `hd2d_environment.tres`). Sin `TIME` a propósito (re-renderizaría la radiancia cada frame).
- Agua: `shaders/water_hd2d.gdshader` (material del nodo `Terreno/Arroyo/Agua`, parámetros desde el generador: orillas y z de los puentes para la espuma). Cuadrícula de 6 cm, dos capas de `agua.png` fluyendo, ondas escalonadas, 80 % opaca, `light()` propia con destellos donde llega luz.
- Capturas por horario: `capture_pueblo.gd -- <dir> plaza,hora=noche` (sufijo `_noche`); FPS: `measure_fps.gd -- [vistas] [horario]` (columna "sin ambiente").
- En tests: la transición de F1 depende del delta; esperar con `is_transitioning()`, no con un número fijo de frames (headless corre a miles de FPS).

## Desvanecido de oclusión (cámara)

- `OctopathCamera/OcclusionFader` (`scripts/camera/camera_occlusion_fader.gd`): cada frame lanza rayos cámara → jugador (pies, pecho, cabeza y costados) contra capas 1 + 4. Lo que golpea se desvanece (`fade_speed`, ~0.25 s) y vuelve al dejar de tapar. Un `CameraOccluder` desvanece a su padre (el prop entero). Grupo `no_camera_fade` para excluir algo.
- Materiales con `instance uniform float occlusion_fade` (`prop_hd2d`, `foliage_hd2d`; el fader también detecta el include `hd2d_prop_common.gdshaderinc`): **dither** opaco (patrón Bayer 4×4, `occlusion_max` = 0.75), sin problemas de orden y **la sombra se mantiene** (no descarta en `IN_SHADOW_PASS`). Por instancia: no duplica materiales.
- Otros materiales (placeholders): fallback `GeometryInstance3D.transparency` (`fallback_transparency`).

## Look HD-2D — dónde ajustar

- **`resources/hd2d_environment.tres`**: tonemap Filmic, glow/bloom, SSAO, niebla volumétrica, saturación/contraste, cielo y luz ambiente. En el pueblo principal (`pueblo_environment.tres`) sol, ambiente, niebla, bloom, exposición y viñeta los pone el preset de `TimeOfDay`: ajustar en `resources/hora_del_dia/*.tres`, no en el nodo `Lighting`.
- **Cámara** (`octopath_camera.gd`, `@tool`, exports en el nodo `OctopathCamera`): `pitch_degrees` (18), `distance` (14), `field_of_view` (28), `focus_offset`, `follow_smoothing`, y DOF relativo a la distancia (`dof_far_margin`, `dof_near_margin`, transiciones, `dof_blur_amount`). Los cambios se ven en vivo en el editor; el DOF del sub-recurso de la escena se sobreescribe desde el script.
  - Cámara baja = personajes vistos casi de lado → generar sprites en PixelLab con vista "side" / "low top-down".
- **Iluminación** (nodo `Lighting` del nivel, `scripts/levels/hd2d_lighting.gd`, `@tool`): color/intensidad del sol, `sun_elevation_degrees` (bajo = sombras largas), `sun_azimuth_degrees`, `shadow_softness`, `ambient_color` (azulado = sombras frías), `ambient_energy`, niebla. Es la fuente de verdad: sobreescribe el `Sun` y el Environment compartido. **No poner transforms escritas a mano en luces**: si la base no es exactamente ortonormal, Godot ve "escala" y muestra ⚠ en el nodo.
- **Faroles**: `scenes/props/lamp_placeholder.tscn` + `scripts/props/street_lamp.gd` (exports por instancia: color, energía, alcance, halo en niebla). La luz cuelga de un brazo, separada del poste: si una OmniLight queda justo encima de un poste con sombras, el poste tapa un cono hacia abajo y aparece un círculo oscuro en el suelo.
- **Viñeta**: `scenes/ui/vignette.tscn` → parámetros del shader (`intensity`, `radius`, `softness`, `vignette_color`).
- Calidad de sombras en `project.godot` (`[rendering]`).
