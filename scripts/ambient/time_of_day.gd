@tool
class_name TimeOfDay
extends Node
## Hora del día de un nivel: aplica un TimeOfDayPreset (mañana, mediodía,
## atardecer, noche) al nodo Hd2dLighting (sol, ambiente, niebla), al
## Environment (exposición, bloom, color, cielo), a la viñeta y a los faroles.
## Los demás nodos de ambiente (fondo, sombras de nubes, partículas, sonido)
## leen `current` y escuchan `changed`; se encuentran con el grupo "time_of_day".
##
## Debug: F1 pasa al siguiente horario con una transición suave (ver
## `debug_key`). Es @tool: el horario elegido en `preset_index` se ve en el editor.

signal changed

const HALO_SHADER := preload("res://shaders/lamp_halo.gdshader")

@export var presets: Array[TimeOfDayPreset] = []:
	set(value):
		presets = value
		_apply_index()
## Horario inicial (índice en `presets`).
@export var preset_index: int = 2:
	set(value):
		preset_index = value
		_apply_index()

@export_group("Destinos")
@export var lighting: Hd2dLighting
@export var world_environment: WorldEnvironment
## ColorRect con el shader de viñeta (scenes/ui/vignette.tscn → Overlay).
@export var vignette: CanvasItem
## Raíz bajo la que se buscan las OmniLight3D de los faroles.
@export var lamps_root: Node

@export_group("Debug")
@export var debug_key: Key = KEY_F1
@export_range(0.0, 5.0, 0.1) var transition_seconds: float = 1.5

## Valores aplicados ahora mismo (interpolados durante una transición).
var current: TimeOfDayPreset

var _from: TimeOfDayPreset
var _to: TimeOfDayPreset
var _t: float = 1.0
var _suppress := false
var _lamps: Array[OmniLight3D] = []
var _halo_material: ShaderMaterial
var _label: Label
var _label_time: float = 0.0


func _ready() -> void:
	add_to_group(&"time_of_day")
	_collect_lamps()
	_apply_index()


func _apply_index() -> void:
	if _suppress or not is_node_ready() or presets.is_empty():
		return
	var p := presets[clampi(preset_index, 0, presets.size() - 1)]
	if p == null:
		return
	_t = 1.0
	_to = p
	_apply(p)


## Pasa al horario `index` con transición (o de golpe con `instant`).
func set_preset(index: int, instant: bool = false) -> void:
	if presets.is_empty():
		return
	index = posmod(index, presets.size())
	if instant or transition_seconds <= 0.0 or current == null:
		preset_index = index
		return
	_from = current
	_to = presets[index]
	_t = 0.0
	_suppress = true  # cambia el índice sin reaplicar de golpe
	preset_index = index
	_suppress = false


func next_preset() -> void:
	set_preset(_index_of(_to) + 1)
	_show_label(_to.display_name)


func is_transitioning() -> bool:
	return _t < 1.0


func current_name() -> String:
	return _to.display_name if _to else ""


func _index_of(p: TimeOfDayPreset) -> int:
	var i := presets.find(p)
	return maxi(i, 0)


func _unhandled_input(event: InputEvent) -> void:
	if Engine.is_editor_hint():
		return
	var k := event as InputEventKey
	if k and k.pressed and not k.echo and k.keycode == debug_key:
		next_preset()
		get_viewport().set_input_as_handled()


func _process(delta: float) -> void:
	if _t < 1.0 and _from and _to:
		_t = minf(_t + delta / maxf(transition_seconds, 0.01), 1.0)
		var s := _t * _t * (3.0 - 2.0 * _t)
		_apply(_to if _t >= 1.0 else lerp_presets(_from, _to, s))
	if _label and _label_time > 0.0:
		_label_time -= delta
		_label.modulate.a = clampf(_label_time / 0.5, 0.0, 1.0)


## Interpola todos los float y Color de dos presets (los demás campos: los de `b`).
static func lerp_presets(a: TimeOfDayPreset, b: TimeOfDayPreset, t: float) -> TimeOfDayPreset:
	var r := b.duplicate() as TimeOfDayPreset
	for prop in b.get_property_list():
		if not (prop.usage & PROPERTY_USAGE_STORAGE):
			continue
		match prop.type:
			TYPE_FLOAT:
				r.set(prop.name, lerpf(a.get(prop.name), b.get(prop.name), t))
			TYPE_COLOR:
				r.set(prop.name, (a.get(prop.name) as Color).lerp(b.get(prop.name), t))
	return r


func _apply(p: TimeOfDayPreset) -> void:
	current = p
	if lighting:
		lighting.sun_color = p.sun_color
		lighting.sun_energy = p.sun_energy
		lighting.sun_elevation_degrees = p.sun_elevation_degrees
		lighting.sun_azimuth_degrees = p.sun_azimuth_degrees
		lighting.shadow_softness = p.shadow_softness
		lighting.ambient_color = p.ambient_color
		lighting.ambient_energy = p.ambient_energy
		lighting.fog_density = p.fog_density
		lighting.fog_color = p.fog_color
		if lighting.sun:
			lighting.sun.light_volumetric_fog_energy = p.sun_fog_energy
	var env: Environment = world_environment.environment if world_environment else null
	if env:
		env.tonemap_exposure = p.exposure
		env.glow_intensity = p.glow_intensity
		env.glow_bloom = p.glow_bloom
		env.glow_hdr_threshold = p.glow_threshold
		env.adjustment_saturation = p.saturation
		env.adjustment_contrast = p.contrast
		env.volumetric_fog_emission = p.fog_emission
		var sky_mat := env.sky.sky_material as ShaderMaterial if env.sky else null
		if sky_mat:
			sky_mat.set_shader_parameter(&"top_color", p.sky_top_color)
			sky_mat.set_shader_parameter(&"horizon_color", p.sky_horizon_color)
			sky_mat.set_shader_parameter(&"ground_color", p.haze_color.darkened(0.5))
			sky_mat.set_shader_parameter(&"cloud_color", p.cloud_color)
			sky_mat.set_shader_parameter(&"cloud_coverage", p.cloud_coverage)
			sky_mat.set_shader_parameter(&"stars", p.stars)
	if vignette and vignette.material is ShaderMaterial:
		var vm := vignette.material as ShaderMaterial
		vm.set_shader_parameter(&"intensity", p.vignette_intensity)
		vm.set_shader_parameter(&"vignette_color", p.vignette_color)
	_apply_lamps(p)
	changed.emit()


# --- Faroles -------------------------------------------------------------------

func _collect_lamps() -> void:
	_lamps.clear()
	if lamps_root == null:
		return
	for l: OmniLight3D in lamps_root.find_children("*", "OmniLight3D", true, false):
		if not l.has_meta(&"base_energy"):
			l.set_meta(&"base_energy", l.light_energy)
			l.set_meta(&"base_range", l.omni_range)
			l.set_meta(&"base_fog", l.light_volumetric_fog_energy)
		_lamps.append(l)
	if _halo_material == null:
		_halo_material = ShaderMaterial.new()
		_halo_material.shader = HALO_SHADER
	for l in _lamps:
		if l.get_node_or_null(^"Halo") == null:
			# Halo sobre la cabeza del farol: la OmniLight está en el plano del
			# sprite y no lo ilumina, así que de noche el farol se vería apagado.
			var q := QuadMesh.new()
			q.size = Vector2(0.9, 0.9)
			var h := MeshInstance3D.new()
			h.name = "Halo"
			h.mesh = q
			h.material_override = _halo_material
			h.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			h.position = Vector3(0.0, 0.0, 0.05)
			l.add_child(h)


func _apply_lamps(p: TimeOfDayPreset) -> void:
	for l in _lamps:
		if not is_instance_valid(l):
			continue
		var e: float = l.get_meta(&"base_energy") * p.lamp_energy
		l.light_energy = e
		l.omni_range = l.get_meta(&"base_range") * p.lamp_range
		l.light_volumetric_fog_energy = l.get_meta(&"base_fog") * clampf(p.lamp_energy, 0.0, 1.5)
		l.visible = e > 0.01
	if _halo_material:
		_halo_material.set_shader_parameter(&"energy", p.lamp_glow)
		for l in _lamps:
			if is_instance_valid(l) and l.has_node(^"Halo"):
				(l.get_node(^"Halo") as Node3D).visible = p.lamp_glow > 0.01


# --- Etiqueta de debug ---------------------------------------------------------

func _show_label(text: String) -> void:
	if Engine.is_editor_hint():
		return
	if _label == null:
		var layer := CanvasLayer.new()
		layer.layer = 20
		add_child(layer)
		_label = Label.new()
		_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		_label.set_anchors_and_offsets_preset(Control.PRESET_CENTER_TOP)
		_label.position.y = 24.0
		_label.add_theme_font_size_override(&"font_size", 28)
		_label.add_theme_color_override(&"font_outline_color", Color(0, 0, 0, 0.8))
		_label.add_theme_constant_override(&"outline_size", 6)
		layer.add_child(_label)
	_label.text = "Hora: %s  (F1)" % text
	_label_time = 2.0
