@tool
class_name BackdropHills
extends MeshInstance3D
## Fondo lejano: anillo de colinas (o montañas) alrededor del nivel, generado por
## código. Por dentro sube desde el suelo (bajo el plano del suelo, sin costura)
## hasta una cresta con altura variable, así la parte alta de la pantalla
## muestra laderas cubiertas de bosque en vez de césped vacío. El color lo pone
## shaders/backdrop_hd2d.gdshader (copas por ruido, perspectiva aérea hacia
## `haze_color`, que toma de TimeOfDay). No proyecta sombras ni tiene colisión;
## el DOF de la cámara lo desenfoca.

const SHADER := preload("res://shaders/backdrop_hd2d.gdshader")

## Centro del anillo (XZ) y semiejes de la elipse interior (donde empieza a subir).
@export var center: Vector2 = Vector2(6.0, -12.0):
	set(v):
		center = v
		_rebuild()
@export var inner_radii: Vector2 = Vector2(92.0, 64.0):
	set(v):
		inner_radii = v
		_rebuild()
## Ancho del anillo (de la base a la cresta).
@export var depth: float = 60.0:
	set(v):
		depth = v
		_rebuild()
## Altura de la cresta: mínima y máxima (varía con el ángulo por ruido).
@export var height_range: Vector2 = Vector2(14.0, 30.0):
	set(v):
		height_range = v
		_rebuild()
## Altura de la base interior (por debajo del suelo para que no se vea el borde).
@export var base_y: float = -0.6
@export var segments: int = 240
@export var rings: int = 10
@export var noise_seed: int = 7:
	set(v):
		noise_seed = v
		_rebuild()
## Escala angular del ruido (más = crestas más cortas).
@export var noise_frequency: float = 6.0

@export_group("Color")
@export var color_low: Color = Color(0.17, 0.27, 0.12)
@export var color_high: Color = Color(0.3, 0.4, 0.18)
## Cuánto tiende al color de la bruma (0 = nada, 1 = todo a la distancia `haze_far`).
@export_range(0.0, 1.0, 0.01) var haze_amount: float = 0.55
@export var haze_near: float = 60.0
@export var haze_far: float = 220.0
## Escala del patrón de copas (m). 0 = color liso (montañas lejanas).
@export var canopy_size: float = 2.2

var _material: ShaderMaterial
var _tod: Node


func _ready() -> void:
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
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
	if _material and _tod and _tod.current:
		_material.set_shader_parameter(&"haze_color", _tod.current.haze_color)


func _height(angle: float, noise: FastNoiseLite) -> float:
	# Ruido periódico en el ángulo: muestrear un círculo del plano de ruido.
	var r := noise_frequency
	var n := noise.get_noise_2d(cos(angle) * r * 10.0, sin(angle) * r * 10.0) * 0.5 + 0.5
	return lerpf(height_range.x, height_range.y, clampf(n, 0.0, 1.0))


func _rebuild() -> void:
	if not is_node_ready():
		return
	var noise := FastNoiseLite.new()
	noise.seed = noise_seed
	noise.frequency = 0.02
	noise.fractal_octaves = 3
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var cols := segments + 1
	for s in cols:
		var a := TAU * float(s) / segments
		var dir := Vector2(cos(a), sin(a))
		var crest := _height(a, noise)
		for r in rings + 1:
			var f := float(r) / rings
			var rad := Vector2(inner_radii.x + depth * f, inner_radii.y + depth * f)
			var p := center + dir * rad
			# Perfil: sube rápido y se aplana en la cresta (1 - (1-f)^2), con un
			# pequeño ruido para que las laderas no sean lisas.
			var prof := 1.0 - (1.0 - f) * (1.0 - f)
			var bump := noise.get_noise_2d(p.x * 2.0, p.y * 2.0) * 2.0 * f
			var y := lerpf(base_y, crest, prof) + bump
			st.set_uv(Vector2(float(s) / segments, f))
			st.add_vertex(Vector3(p.x, y, p.y))
	for s in segments:
		for r in rings:
			var i0 := s * (rings + 1) + r
			var i1 := i0 + 1
			var j0 := (s + 1) * (rings + 1) + r
			var j1 := j0 + 1
			# Caras hacia el centro (las ve la cámara desde dentro del anillo).
			st.add_index(i0)
			st.add_index(i1)
			st.add_index(j0)
			st.add_index(i1)
			st.add_index(j1)
			st.add_index(j0)
	st.generate_normals()
	mesh = st.commit()
	if _material == null:
		_material = ShaderMaterial.new()
		_material.shader = SHADER
	_material.set_shader_parameter(&"color_low", color_low)
	_material.set_shader_parameter(&"color_high", color_high)
	_material.set_shader_parameter(&"haze_amount", haze_amount)
	_material.set_shader_parameter(&"haze_near", haze_near)
	_material.set_shader_parameter(&"haze_far", haze_far)
	_material.set_shader_parameter(&"canopy_size", canopy_size)
	_material.set_shader_parameter(&"height_max", height_range.y)
	material_override = _material
	_on_tod_changed()
