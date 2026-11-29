# Pueblo principal — diseño (Fase 3B, paso 1: estructura)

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

Esquema a escala (1 cuadro = 10 m; amarillo = frente/puerta):

![Plano esquemático](capturas/pueblo_plano_esquema.png)

Ejes: X = este, Z = sur, Y = arriba, 1 u = 1 m. Límite caminable a nivel del suelo:
x −48…60, z −21…24 (≈ 108 × 45 m) + terraza de la iglesia (28 × 28 m a +2 m).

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
| Mirador | x −31…−25, z 2.5…8.5 | césped | Plataforma de dos niveles (+1 m / +2 m) con escaleras desde el camino sur: rincón con vista sobre la Calle Mayor. |
| Bordes | resto | césped | Margen para vegetación y muros (pasos siguientes). |

Desniveles: suelo 0 m · mirador 1 m y 2 m · terraza de la iglesia 2 m (acantilado
`borde_cesped_acantilado` en sus cuatro lados, 28 tramos de 4 m).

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

## Colisiones y límites

- Suelo: dos cajas a cada lado del arroyo; lecho del cauce a −0.7 m.
- `Terreno/Arroyo/BloqueoAgua`: cajas invisibles sobre el agua con huecos solo bajo
  los puentes (los puentes traen sus paredes laterales).
- `Limites`: muros invisibles en el perímetro y en los bordes de la terraza (salvo la
  escalinata) y del mirador (salvo sus escaleras): no hay caídas.
- Suelo, límites y piezas de terreno (puentes, escaleras, acantilado, plataforma) están
  en el grupo `no_camera_fade`: si no, el fader de cámara desvanecía el puente con el
  héroe encima (sus paredes invisibles cortan los rayos).

## Verificación

`tests/test_pueblo.gd` (headless, input simulado): vuelta completa por 33 waypoints
(puerta, plaza, subir a la iglesia y rodearla, bajar, puente de piedra pasando por
encima del arco, casas del este, puente de madera, tienda, casa de piedra, los dos
niveles del mirador y vuelta a la puerta) sin atascarse ni bajar de y = 0; y 11
comprobaciones de bloqueo (agua desde ambas orillas, bordes de terraza y mirador,
límites N/S/E/O). Resultado: `RESULTADO: OK (0 fallos)`.

## Capturas (cámara del juego)

| | |
|---|---|
| Entrada (castillo) ![](capturas/pueblo_entrada.png) | Plaza ![](capturas/pueblo_plaza.png) |
| Subida a la iglesia ![](capturas/pueblo_subida_iglesia.png) | Atrio de la iglesia ![](capturas/pueblo_atrio_iglesia.png) |
| Puente de piedra ![](capturas/pueblo_puente_piedra.png) | Puente de madera ![](capturas/pueblo_puente_madera.png) |
| Mirador ![](capturas/pueblo_mirador.png) | Vista general (cámara alejada: distance 42, pitch 28) ![](capturas/pueblo_general.png) |

## Pasos siguientes (no incluidos aquí)

1. Muros y vallas: cerco del pueblo, pretil en el borde de la terraza (reemplaza al
   muro invisible), reja + portón en el atrio.
2. Mercado en la mitad sur de la plaza (puestos, mesas, carreta).
3. Vegetación: árboles en los bordes y detrás de la fila norte, arbustos junto al arroyo.
4. Decoración y luces: faroles en la Calle Mayor y la escalinata, bancas en el mirador.
