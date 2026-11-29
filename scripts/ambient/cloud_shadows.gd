@tool
class_name CloudShadows
extends Decal
## Sombras de nubes que pasan despacio sobre el nivel: un Decal enorme, proyectado
## hacia abajo, con una textura de manchas de ruido repetible (generada por
## código) que oscurece el albedo de todo lo que toca (suelo, edificios, sprites).
## Se mueve en `wind` m/s y salta un periodo de textura para repetirse sin corte.
## La intensidad la pone TimeOfDay (`cloud_shadow_strength`; de noche casi nada).

## Lado en metros de un periodo de la textura (el decal mide 2 periodos).
@export var period_m: float = 200.0:
	set(v):
		period_m = v
		_rebuild()
## Centro del área cubierta (XZ).
@export var center: Vector2 = Vector2(6.0, -12.0)
## Velocidad y dirección del viento (m/s, XZ).
@export var wind: Vector2 = Vector2(1.1, 0.45)
## Fracción del cielo con nube (0..1).
@export_range(0.0, 1.0, 0.01) var coverage: float = 0.42:
	set(v):
		coverage = v
		_rebuild()
## Escala de las nubes: más = nubes más pequeñas.
@export var noise_frequency: float = 4.0:
	set(v):
		noise_frequency = v
		_rebuild()
@export_range(0.0, 1.0, 0.01) var strength: float = 0.3:
	set(v):
		strength = v
		albedo_mix = strength
@export var shadow_color: Color = Color(0.1, 0.12, 0.2)
@export var texture_px: int = 256

var _offset: Vector2 = Vector2.ZERO
var _tod: Node


func _ready() -> void:
	size = Vector3(period_m * 2.0, 90.0, period_m * 2.0)
	upper_fade = 0.0
	lower_fade = 0.0
	normal_fade = 0.0
	cull_mask = 0xFFFFF
	_rebuild()
	_connect_tod.call_deferred()


func _connect_tod() -> void:
	if not is_inside_tree():
		return
	_tod = get_tree().get_first_node_in_group(&"time_of_day")
	if _tod and not _tod.changed.is_connected(_on_tod_changed):
		_tod.changed.connect(_on_tod_changed)
	_on_tod_changed()


func _on_tod_changed() -> void:
	if _tod and _tod.current:
		strength = _tod.current.cloud_shadow_strength
	else:
		albedo_mix = strength


func _process(delta: float) -> void:
	if Engine.is_editor_hint():
		return
	_offset = (_offset + wind * delta)
	_offset = Vector2(fposmod(_offset.x, period_m), fposmod(_offset.y, period_m))
	global_position = Vector3(center.x + _offset.x - period_m * 0.5, 15.0, center.y + _offset.y - period_m * 0.5)


func _rebuild() -> void:
	if not is_node_ready():
		return
	size = Vector3(period_m * 2.0, 90.0, period_m * 2.0)
	var n := FastNoiseLite.new()
	n.seed = 21
	n.noise_type = FastNoiseLite.TYPE_PERLIN
	n.frequency = noise_frequency / float(texture_px)
	n.fractal_octaves = 4
	var tile := n.get_seamless_image(texture_px, texture_px, false, false, 0.1)
	tile.convert(Image.FORMAT_L8)
	# Umbral suave: manchas de nube con borde difuso; color fijo, alfa = sombra.
	var img := Image.create(texture_px * 2, texture_px * 2, false, Image.FORMAT_RGBA8)
	var lo := 1.0 - coverage
	var c := shadow_color
	for y in texture_px:
		for x in texture_px:
			var v := tile.get_pixel(x, y).r
			var a := clampf((v - lo) / 0.16, 0.0, 1.0)
			a = a * a * (3.0 - 2.0 * a)
			var px := Color(c.r, c.g, c.b, a)
			img.set_pixel(x, y, px)
			img.set_pixel(x + texture_px, y, px)
			img.set_pixel(x, y + texture_px, px)
			img.set_pixel(x + texture_px, y + texture_px, px)
	texture_albedo = ImageTexture.create_from_image(img)
	modulate = Color.WHITE
	albedo_mix = strength
