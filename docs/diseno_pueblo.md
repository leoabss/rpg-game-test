# Pueblo principal — diseño (Fase 3B: pasos 1 estructura, 2 muros y vallas, 3 mercado y decoración)

Escena: `scenes/pueblo_principal.tscn` (escena principal del proyecto: **F5** la abre).
Generada por `tools/build_pueblo_principal.py` a partir de las tablas de su cabecera
(no editar la `.tscn` a mano para cambios de plano: cambiar las tablas y regenerar).

```bash
python tools/build_pueblo_principal.py          # splat + escena + plano esquemático
"<godot>_console.exe" --headless --path . --import
"<godot>_console.exe" --headless --path . -s res://tests/test_pueblo.gd      # recorrido
"<godot>_console.exe" --path . -s res://tools/capture_pueblo.gd              # capturas (ventana)
python tools/build_pueblo_principal.py annotate # rotula la captura cenital
```

## Idea

Pueblo compacto de RPG HD-2D pensado para la cámara baja del juego (pitch 18°, mira
hacia el **norte**, −Z). Por eso:

- **Todo mira al sur** (+Z, hacia la cámara) o a la plaza: siempre se ven las fachadas.
- **Lo alto, al fondo (norte)**: iglesia en una terraza de +2 m al fondo, castillo y
  casas de entramado en la fila norte. Al sur de las calles solo hay edificios bajos
  (tienda 4.9 m, casa de piedra 6.3 m) y espacio abierto, así casi nunca tapan al héroe.
- **Calles E-O** (se recorren de lado, con las fachadas encuadradas) y **pasos N-S**
  cortos que suben/bajan de nivel (escalinata, mirador) y cruzan el arroyo.
- Un **circuito**: puerta → Calle Mayor → plaza → puente de piedra → orilla este →
  puente de madera → camino sur → plaza, con desvíos a la iglesia y al mirador.

## Plano

![Plano cenital (captura desde arriba, rotulada)](capturas/pueblo_cenital_plano.png)

Esquema a escala (1 cuadro = 10 m; flechas amarillas = frente/puerta; líneas: gris =
muro de piedra, negro = verja de hierro, marrón = vallas de madera, amarillo grueso = portón):

![Plano esquemático](capturas/pueblo_plano_esquema.png)

Ejes: X = este, Z = sur, Y = arriba, 1 u = 1 m. Muro del pueblo (eje): x −47…60,
z −21…24 (≈ 107 × 45 m) + terraza de la iglesia (28 × 28 m a +2 m).

## Zonas

| Zona | Dónde (x, z) | Suelo | Qué hay |
|---|---|---|---|
| Plaza de la puerta | x −46…−28, z −7…2 | adoquín | **Castillo con torre** (−38, −10) mirando al sur: es la puerta del pueblo. El héroe aparece frente al portón (−38, −4). |
| Calle Mayor | x −28…28, z −5…0 (5 m) | adoquín | Eje E-O que une puerta, plaza y puente de piedra. |
| Plaza central | x −13…13, z −17…6 | adoquín | **Pozo** (0, −6). Al norte la escalinata; alrededor casas y tienda. Espacio para el mercado (paso siguiente). |
| Fila norte | z −20…−11 | adoquín delante de las puertas | **Casa entramado 3 pisos** (−21, −16) y **casa entramado grande** (19.5, −15), con 6 m libres frente a la puerta. |
| Flancos de la plaza | | adoquín | **Tienda con toldo** (−17, 3.5) mirando al este (a la plaza); **casa de piedra techo azul** (19, 5) mirando al oeste (a la plaza). |
| Terraza de la iglesia | x −14…14, z −48…−20, **+2 m** | césped + atrio de adoquín | **Iglesia** (0, 2, −34). Atrio de ~6 m delante del portal; se puede rodear la iglesia por detrás (rincón). |
| Escalinata | x −3…3, z −20…−17 | piedra | Dos escaleras largas (2 m) juntas = 6 m de ancho, en el eje de la plaza. |
| Arroyo | x 30…34 (4 m), todo N-S | agua | Cauce **hundido** (agua a −0.3 m, orillas de piedra) + muro invisible encima: no se puede caminar. Solo se cruza por los puentes. |
| Puente de piedra | z −2.5 | — | Continúa la Calle Mayor hacia el barrio este (arco hasta 1.3 m). |
| Puente de madera | z 12 | — | Une el camino sur con la orilla este. |
| Barrio del arroyo (este) | x 35…60 | tierra | Calle este (z −5…0) y calle de la orilla (x 35…39). **Casa común** (44, −14) y **casa carreta** (54.5, −12), mirando al sur. |
| Camino sur | x −34…60, z 10…14 (4 m) | tierra | Afueras: une el mirador, la plaza (enlace de 8 m) y el puente de madera. |
| Mirador | x −31…−25, z 2.5…8.5 | césped | Plataforma de dos niveles (+1 m / +2 m) con escaleras desde el camino sur: rincón con vista sobre la Calle Mayor. Pretil de piedra bajo. |
| Huerto oeste | x −26…−14, z 16…22 | tierra | Valla de estacas; entrada por un hueco con jambas de piedra desde el camino sur y portón de madera (cerrado) al oeste. Vacío. |
| Huerto este | x 42…54, z 2…8 | tierra | Valla de tablas (con y sin enredadera); entrada por un hueco desde la calle este. Vacío. |
| Patios traseros | | césped | Casa de piedra (tablas, x 21.5…29.5, entrada desde el camino sur), tienda (estacas, detrás), casa entramado grande y casa 3 pisos (estacas, al costado, contra el muro). |
| Jardín de la iglesia | terraza, z −47…−44 | césped | Detrás de la iglesia, cerrado por una verja con **portón de hierro**: rincón cerrado para una misión futura. |
| Bordes | resto | césped | Margen para vegetación (paso siguiente). |

Desniveles: suelo 0 m · mirador 1 m y 2 m · terraza de la iglesia 2 m (acantilado
`borde_cesped_acantilado` en sus cuatro lados, 28 tramos de 4 m).

## Muros, vallas, rejas y portones (paso 2)

Todo está en la tabla `FENCES` de `tools/build_pueblo_principal.py` (256 piezas
generadas). Cada tirada es una polilínea con un tipo (`WALL_KINDS`):

| Tipo | Piezas | Dónde |
|---|---|---|
| `piedra` | `muro_piedra`, `muro_piedra_musgo_01/02/03` (4 m) + `pilar_muro_01/02` | **Muro del pueblo** en todo el perímetro. El **castillo es la puerta**: el muro entra en sus dos costados (a z −10) y su portón da a la plaza de la puerta. Huecos solo donde pasa el arroyo (norte y sur). |
| `reja` | `reja_hierro_larga`, `reja_hierro_con_pilares` (4 m), `reja_hierro_corta` (1 m) + `pilar_muro_03` | **Pretil de la terraza de la iglesia** (todo el borde, con hueco de 6 m en la escalinata) y verja del jardín de la iglesia con `porton_hierro` en el eje. |
| `bajo` | `muro_piedra_bajo` (1 m) + `pilar_muro_02` | **Pretil del mirador** en los bordes exteriores de cada nivel (hueco en la escalera). |
| `estacas` | `valla_estacas_larga` (2 m), `_corta`/`_media` (1 m) | Huerto oeste (+ `porton_madera_barrera`), patios de la tienda, la casa grande y la casa de 3 pisos. |
| `tablas` | `valla_madera_baja`, `valla_madera_con_enredadera` (2 m) | Huerto este y patio de la casa de piedra. |

Reglas del colocador (`build_fences`):

- **Uniones sin huecos ni postes dobles**: las piezas se encadenan (el poste inicial de
  cada tramo es el final del anterior). Si el largo no es múltiplo de la pieza, todas
  se estiran o encogen igual en X (±12 %); si no alcanza, se completa con piezas
  cortas. En las esquinas, el poste lo pone el tramo que sale.
- **Pilares** de piedra en los extremos, en las esquinas y cada 8 m en muros y verjas,
  escalados ×1.12 para envolver el poste del tramo que cae en esa unión (si no, caras
  coincidentes = z-fighting). Un pilar repetido en el mismo punto se omite. En las
  vallas de madera solo hay pilares en las entradas (jambas de piedra), que además
  cierran el extremo sin poste de la tirada.
- **Variedad**: las variantes se eligen al azar (semilla fija, determinista) sin
  repetir la misma pieza seguida.
- **No se usan** `valla_madera_esquina` ni `columna_piedra` (salieron peor).
- Los **portones tienen colisión** (son entradas cerradas); las entradas caminables
  son huecos.
- `check_layout()` avisa si un tramo a nivel del suelo pisa una calle, el frente (3 m)
  de una puerta, un puente, una escalera o el arroyo. Ahora no hay avisos.
- Se quitaron los muros invisibles de la terraza y del mirador: los reemplazan la verja
  y el muro bajo (con su colisión). Quedan los del perímetro, por fuera del muro de
  piedra, como respaldo.

### Tono de la piedra

Bajo el sol cálido (1, 0.82, 0.6) la piedra gris del pack se veía naranja. El nodo
`TonoPiedra` (`scripts/levels/piece_tone.gd`, `PieceTone`, @tool) cambia el material
de las piezas del grupo `tono_piedra` (muros, pilares, verjas, portón de hierro,
acantilado, escaleras, plataforma y puente de piedra) por `shaders/piece_hd2d.gdshader`
(textura nearest + alpha scissor + el ajuste de color de `prop_hd2d`): saturación 0.55
y tinte frío (0.94, 0.96, 1.0). Usa un material por textura. No toca las tapas de
césped, los edificios ni la madera.

![Tono de la piedra: antes (izq.) y después (der.)](capturas/pueblo_tono_piedra_antes_despues.png)

## Suelos sin repetición visible

Un solo plano de suelo con `shaders/ground_splat_hd2d.gdshader`:

- **Splat map** `assets/textures/niveles/pueblo_principal_splat.png` (4 px/m, generado
  de las tablas de zonas): R = adoquín, G = tierra, B = césped, A = hueco del cauce.
- Los bordes entre zonas se perturban con ruido y se endurecen (no son rectos ni
  borrosos).
- Cada tipo mezcla **3 variantes** del pack con manchas de ruido de ~8 m y UV
  desplazadas: adoquín 01/02/03, tierra 02/01/borde_piedra, césped 02/01/03. El
  césped 01/03 tiene manchas que forman cuadrícula al repetirse, por eso cubren menos
  (umbrales `variant_b/c_threshold` por tipo). Desde la cámara del juego no se nota;
  desde muy arriba aún se intuye la trama del césped (la vegetación del paso 3 la tapará).

## Mercado, muebles y decoración (paso 3)

Tabla `DECOR` de `tools/build_pueblo_principal.py` (96 objetos, nodo `Decoracion/<grupo>`).
Cada entrada es `(grupo, nodo, escena, x, y, z, rot)`; la escena es `s:<sprite>`
(billboard), `m:<modelo o mueble>` (3D, frente +Z) o `g:<golpeable>` (Fase 5).

| Grupo | Qué y dónde |
|---|---|
| Mercado (21) | Mitad norte de la plaza, a los dos lados del eje escalinata-pozo. **Oeste**: `puesto_mercado_azul`, `mesa_mercado_con_mercancia`, `estanteria_mercancia_01` y un `puesto_mercado_rojo` (sprite) en la segunda fila. **Este**: `mesa_pescaderia`, `puesto_mercado_rojo`, `estanteria_mercancia_02` y otra mesa de mercancía. Entre filas, un **pasillo de 2.5 m** por lado; alrededor, `cesta_con_verduras_*`, vasijas y un taburete de vendedor. `tablon_anuncios` en la esquina de la Calle Mayor. |
| Muebles (6) | Bancas con respaldo en el atrio de la iglesia (mirando a la plaza), dos bancas a los lados del pozo, una junto al arroyo en cada orilla (mirando al agua). |
| Taberna (9) | Terraza frente a la tienda (esquina suroeste de la plaza): `mesa_con_taburetes`, dos mesas redondas, sillas y taburetes; deja 2 m libres delante del mostrador. |
| Faroles (21) | Pie y cima de la escalinata, portón del castillo, Calle Mayor, esquinas de la plaza, los dos puentes, calle este y camino sur. Siempre en el **lado norte** de las calles E-O: al sur quedarían entre la cámara y el héroe. |
| Estandartes (8) | Rojo y azul a los lados del castillo y crema en la plaza de la puerta; azul y rojo en la cima de la plaza (junto a la escalinata); crema y blanco a los lados del portal de la iglesia; rojo-azul pequeño en la taberna. |
| Estatuas (7) | `estatua_angel` en el jardín cerrado de la iglesia (se ve tras el portón), `estatua_encapuchada` en el nivel alto del mirador, caballero pequeño en la plaza de la puerta; `linterna_piedra_*` en las esquinas de la terraza, el mirador y junto al arroyo. |
| Detalles (16) | `poste_madera_cruz` en el cruce hacia el puente de piedra, `carreta` aparcada junto al huerto este, `macetero_flores_*` a los lados de las puertas, sillas y taburetes sueltos. |
| Golpeables (8) | Vasijas y cajas de la Fase 5 en rincones: plaza de la puerta, esquinas del mercado junto a la escalinata, huerto oeste, carreta, detrás de la iglesia, puente de madera. |

Sin árboles ni arbustos (paso 4).

**Nada bloquea el paso**: `check_decor()` compara la huella de colisión de cada objeto
(cilindro del sprite, bbox del mueble o del modelo) con `DECOR_CLEAR`: calles, eje
escalinata-pozo-camino sur, anillo del pozo, pasillos del mercado, frente de la tienda,
puertas, puentes, escaleras, huecos de huertos y patio, atrio y pasillos de la terraza,
niveles del mirador. También avisa si dos objetos se solapan. Ahora no hay avisos.

**Rendimiento** (`tools/measure_fps.gd`, RTX 3060 Ti, 1600×900, vsync off): 21 luces
omni **sin sombras** (las de los faroles, rango 7 m). Las sombras de las omni son lo
caro; sin ellas, las luces cuestan ≤ 0.33 ms/frame:

| Vista | Con luces | Sin luces |
|---|---|---|
| Plaza | 262 FPS | 270 FPS |
| Mercado | 292 | 298 |
| Calle Mayor | 269 | 270 |
| Taberna | 282 | 292 |
| Puente de piedra | 281 | 288 |
| General (cámara alejada) | 220 | 237 |

## Colisiones y límites

- Suelo: dos cajas a cada lado del arroyo; lecho del cauce a −0.7 m.
- `Terreno/Arroyo/BloqueoAgua`: cajas invisibles sobre el agua con huecos solo bajo
  los puentes (los puentes traen sus paredes laterales).
- `Limites`: muros invisibles en el perímetro, por fuera del muro de piedra. Los bordes
  de la terraza y del mirador los cierran sus pretiles reales: no hay caídas.
- Suelo, límites y piezas de terreno (puentes, escaleras, acantilado, plataforma) están
  en el grupo `no_camera_fade`: si no, el fader de cámara desvanecía el puente con el
  héroe encima (sus paredes invisibles cortan los rayos).

## Verificación

`tests/test_pueblo.gd` (headless, input simulado): vuelta completa por 50 waypoints
(puerta, plaza, rodear el pozo entre el pozo y las bancas, recorrer los dos pasillos
del mercado, subir a la iglesia y rodearla por el pasillo entre la iglesia y la verja
del jardín, bajar, puente de piedra pasando por encima del arco, casas del este,
entrar y salir del huerto este por su hueco, puente de madera, entrar y salir del
huerto oeste, llegar al mostrador de la tienda junto a la terraza de la taberna, cruzar
la plaza, casa de piedra, los dos niveles del mirador y vuelta a la puerta) con todo el
decorado puesto, sin atascarse ni bajar de y = 0; y 25 comprobaciones de bloqueo: agua (3),
verja de la terraza (4), portón y verja del jardín (2), muro bajo del mirador (4),
vallas de huertos y patios + portón de madera (6), muro del pueblo a ambos costados
del castillo y en N/S/E/O (6). Resultado: `RESULTADO: OK (0 fallos)`.

## Capturas (cámara del juego)

| | |
|---|---|
| Entrada (castillo) ![](capturas/pueblo_entrada.png) | Plaza ![](capturas/pueblo_plaza.png) |
| Subida a la iglesia ![](capturas/pueblo_subida_iglesia.png) | Atrio de la iglesia ![](capturas/pueblo_atrio_iglesia.png) |
| Puente de piedra ![](capturas/pueblo_puente_piedra.png) | Puente de madera ![](capturas/pueblo_puente_madera.png) |
| Mirador (muro bajo) ![](capturas/pueblo_mirador.png) | Vista general (cámara alejada: distance 42, pitch 28) ![](capturas/pueblo_general.png) |
| Terraza de la iglesia (verja) ![](capturas/pueblo_terraza_iglesia.png) | Huerto oeste (estacas, jambas de piedra) ![](capturas/pueblo_huerto_oeste.png) |
| Huerto este (tablas) ![](capturas/pueblo_huerto_este.png) | Plaza / mercado ![](capturas/pueblo_mercado.png) |
| Calle Mayor ![](capturas/pueblo_calle_mayor.png) | Terraza de taberna ![](capturas/pueblo_taberna.png) |
| Iglesia desde la plaza ![](capturas/pueblo_iglesia_plaza.png) | |

## Pasos siguientes (no incluidos aquí)

1. ~~Muros y vallas~~ (paso 2).
2. ~~Mercado, muebles, faroles y decoración~~ (paso 3).
3. Vegetación: árboles en los bordes y detrás de la fila norte, arbustos junto al arroyo
   y en los patios, flores en los huertos (paso 4).
