@tool
class_name SpriteWind
extends Node
## Viento en los sprites de vegetación de un nivel (árboles, arbustos, flores,
## cultivos y las variantes de los arbustos golpeables). Cambia el material
## interno de cada Sprite3D de los nodos del grupo `group` por un ShaderMaterial
## con shaders/sprite_wind_hd2d.gdshader: billboard Y igual que el sprite, más un
## balanceo suave (base fija, punta móvil, fase distinta por posición).
##
## Un material por textura (no por instancia). La fuerza depende de la altura:
## los árboles se mueven poco, las flores algo más. Los sprites bajos (flores,
## cultivos) no proyectan sombra: no se notaba y ahorra pasadas de sombra.
## Es @tool: se ve en el editor; los overrides no se guardan en el nivel.

const SHADER := preload("res://shaders/sprite_wind_hd2d.gdshader")

@export var group: StringName = &"viento"
@export var enabled: bool = true:
	set(value):
		enabled = value
		_update()

@export_group("Viento")
## Desplazamiento de la punta (fracción de la altura) para árboles (≥ 3 m)…
@export_range(0.0, 0.3, 0.005) var tree_strength: float = 0.025:
	set(value):
		tree_strength = value
		_update()
## …arbustos (≥ 0.6 m)…
@export_range(0.0, 0.3, 0.005) var bush_strength: float = 0.05:
	set(value):
		bush_strength = value
		_update()
## …y flores / cultivos.
@export_range(0.0, 0.3, 0.005) var flower_strength: float = 0.08:
	set(value):
		flower_strength = value
		_update()
@export_range(0.0, 5.0, 0.05) var wind_speed: float = 1.1:
	set(value):
		wind_speed = value
		_update()
@export_range(0.0, 1.0, 0.05) var flutter: float = 0.35:
	set(value):
		flutter = value
		_update()

@export_group("Sombras")
## Sprites más bajos que esto (m) no proyectan sombra.
@export var no_shadow_below: float = 0.6

var _materials: Dictionary = {}  # ruta de textura -> ShaderMaterial
var _heights: Dictionary = {}    # ruta de textura -> altura (m)


func _ready() -> void:
	_apply.call_deferred()


## Aplica el material a los sprites del grupo (también se puede llamar tras
## instanciar vegetación nueva en tiempo de juego).
func _apply() -> void:
	if not is_inside_tree():
		return
	var scope: Node = owner if owner != null else get_parent()
	for n in get_tree().get_nodes_in_group(group):
		if scope != null and n != scope and not scope.is_ancestor_of(n):
			continue
		for s: Sprite3D in n.find_children("*", "Sprite3D", true, false):
			_setup_sprite(s)
		if n is Sprite3D:
			_setup_sprite(n)
	_update()


func _setup_sprite(s: Sprite3D) -> void:
	if s.texture == null:
		return
	var path := s.texture.resource_path
	if not _materials.has(path):
		var aabb := s.get_aabb()
		var height := maxf(aabb.end.y, 0.05)
		var m := ShaderMaterial.new()
		m.shader = SHADER
		m.set_shader_parameter(&"albedo_texture", s.texture)
		m.set_shader_parameter(&"sway_height", height)
		m.set_shader_parameter(&"roughness", 1.0)
		m.set_shader_parameter(&"specular", 0.5)
		_materials[path] = m
		_heights[path] = height
	s.material_override = _materials[path] if enabled else null
	if _heights[path] < no_shadow_below:
		s.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func _update() -> void:
	for path: String in _materials:
		var m: ShaderMaterial = _materials[path]
		var h: float = _heights[path]
		var strength := tree_strength if h >= 3.0 else (bush_strength if h >= 0.6 else flower_strength)
		m.set_shader_parameter(&"wind_strength", strength if enabled else 0.0)
		m.set_shader_parameter(&"wind_speed", wind_speed)
		m.set_shader_parameter(&"flutter", flutter)
