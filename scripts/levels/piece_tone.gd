@tool
class_name PieceTone
extends Node
## Ajuste de color de las piezas modulares de piedra de un nivel (muros, pilares,
## rejas, acantilado, escaleras, puente de piedra...). Bajo el sol cálido del
## look HD-2D la piedra gris del pack se veía naranja: este nodo cambia el
## StandardMaterial3D importado de cada superficie por un ShaderMaterial
## (piece_hd2d, mismo ajuste de color que prop_hd2d pero con textura nearest y
## alpha scissor) con menos saturación y un tinte frío.
##
## Solo afecta a los nodos del grupo `group` dentro de la escena de este nodo
## (los edificios no están en el grupo). Un material por textura: no se duplica
## por instancia. Es @tool: los cambios se ven en el editor, pero los overrides
## viven en las mallas de las escenas instanciadas y no se guardan en el nivel.

const SHADER_BACK := preload("res://shaders/piece_hd2d.gdshader")
const SHADER_DOUBLE := preload("res://shaders/piece_hd2d_double.gdshader")

@export var group: StringName = &"tono_piedra"
## Texturas que no se tocan (p.ej. las tapas de césped del acantilado y la plataforma).
@export var skip_keywords: PackedStringArray = PackedStringArray(["suelo_"])

@export_group("Color")
## 0 = gris, 1 = original.
@export_range(0.0, 2.0, 0.01) var saturation: float = 0.55:
	set(value):
		saturation = value
		_update()
@export_range(0.0, 3.0, 0.01) var brightness: float = 1.0:
	set(value):
		brightness = value
		_update()
@export_range(0.0, 2.0, 0.01) var contrast: float = 1.0:
	set(value):
		contrast = value
		_update()
## Tinte multiplicativo (frío = compensa el sol naranja).
@export var tint: Color = Color(0.94, 0.96, 1.0):
	set(value):
		tint = value
		_update()
@export_range(0.0, 1.0, 0.01) var roughness: float = 0.9:
	set(value):
		roughness = value
		_update()
@export_range(0.0, 1.0, 0.01) var specular: float = 0.3:
	set(value):
		specular = value
		_update()

var _materials: Dictionary = {}  # "ruta_textura|cull" -> ShaderMaterial


func _ready() -> void:
	_apply.call_deferred()


func _apply() -> void:
	if not is_inside_tree():
		return
	var scope: Node = owner if owner != null else get_parent()
	for n in get_tree().get_nodes_in_group(group):
		if scope != null and n != scope and not scope.is_ancestor_of(n):
			continue
		for mi: MeshInstance3D in n.find_children("*", "MeshInstance3D", true, false):
			if mi.mesh == null:
				continue
			for i in mi.mesh.get_surface_count():
				var mat := _convert(mi.mesh.surface_get_material(i))
				if mat != null:
					mi.set_surface_override_material(i, mat)
	_update()


func _convert(src: Material) -> ShaderMaterial:
	var std := src as StandardMaterial3D
	if std == null or std.albedo_texture == null:
		return null
	var path := std.albedo_texture.resource_path
	for k in skip_keywords:
		if path.contains(k):
			return null
	var double := std.cull_mode == BaseMaterial3D.CULL_DISABLED
	var key := "%s|%s" % [path, double]
	if not _materials.has(key):
		var m := ShaderMaterial.new()
		m.shader = SHADER_DOUBLE if double else SHADER_BACK
		m.set_shader_parameter(&"albedo_texture", std.albedo_texture)
		var scissor := std.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
		m.set_shader_parameter(&"alpha_scissor_threshold", std.alpha_scissor_threshold if scissor else 0.0)
		_materials[key] = m
	return _materials[key]


func _update() -> void:
	for m: ShaderMaterial in _materials.values():
		m.set_shader_parameter(&"saturation", saturation)
		m.set_shader_parameter(&"brightness", brightness)
		m.set_shader_parameter(&"contrast", contrast)
		m.set_shader_parameter(&"tint", tint)
		m.set_shader_parameter(&"roughness", roughness)
		m.set_shader_parameter(&"specular", specular)
