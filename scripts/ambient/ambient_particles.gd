class_name AmbientParticles
extends Node3D
## Partículas ambientales sutiles de un nivel (se crean por código al empezar):
##  - Polvo: motas de luz flotando alrededor del jugador (aditivas, cuadradas).
##  - Hojas: caen de las copas de los árboles (puntos de emisión = copas de los
##    Sprite3D bajo `tree_roots`), giran y se mecen con turbulencia.
##  - Luciérnagas: solo de noche, cerca del suelo alrededor del jugador, con
##    parpadeo y brillo suficiente para el bloom.
## Las cantidades y el color del polvo los pone TimeOfDay (`dust_amount`,
## `leaves_amount`, `fireflies_amount`, `dust_color`) vía `amount_ratio`.

## Lo que siguen el polvo y las luciérnagas (normalmente el jugador).
@export var follow: Node3D
## Nodos cuyos Sprite3D son árboles (se usan sus copas para las hojas).
@export var tree_roots: Array[NodePath] = []

@export_group("Polvo")
@export var dust_count: int = 80
@export var dust_extents: Vector3 = Vector3(13.0, 2.5, 9.0)
@export var dust_offset: Vector3 = Vector3(0.0, 2.2, -3.0)
@export var dust_size: float = 0.045

@export_group("Hojas")
@export var leaves_count: int = 60
@export var leaf_size: float = 0.14
## Puntos de emisión por árbol.
@export var points_per_tree: int = 3

@export_group("Luciérnagas")
@export var fireflies_count: int = 40
@export var fireflies_extents: Vector3 = Vector3(12.0, 0.9, 9.0)
@export var fireflies_offset: Vector3 = Vector3(0.0, 1.1, -2.5)
@export var firefly_color: Color = Color(1.7, 2.3, 0.7)
@export var firefly_size: float = 0.07

var dust: GPUParticles3D
var leaves: GPUParticles3D
var fireflies: GPUParticles3D
var _tod: Node


func _ready() -> void:
	dust = _make_dust()
	fireflies = _make_fireflies()
	leaves = _make_leaves()
	_connect_tod.call_deferred()


func _connect_tod() -> void:
	_tod = get_tree().get_first_node_in_group(&"time_of_day")
	if _tod:
		_tod.changed.connect(_on_tod_changed)
	_on_tod_changed()


func _on_tod_changed() -> void:
	if _tod == null or _tod.current == null:
		return
	var p = _tod.current
	_set_ratio(dust, p.dust_amount)
	_set_ratio(leaves, p.leaves_amount)
	_set_ratio(fireflies, p.fireflies_amount)
	if dust:
		(dust.process_material as ParticleProcessMaterial).color = p.dust_color * 1.6


func _set_ratio(ps: GPUParticles3D, ratio: float) -> void:
	if ps == null:
		return
	ps.amount_ratio = clampf(ratio, 0.0, 1.0)
	ps.emitting = ratio > 0.01


func _process(_delta: float) -> void:
	if follow == null or not is_instance_valid(follow):
		return
	var base := follow.global_position
	if dust:
		dust.global_position = base + dust_offset
	if fireflies:
		fireflies.global_position = base + fireflies_offset


# --- Construcción --------------------------------------------------------------

func _fade_ramp(points: PackedFloat32Array, alphas: PackedFloat32Array) -> GradientTexture1D:
	var g := Gradient.new()
	g.offsets = points
	var colors := PackedColorArray()
	for a in alphas:
		colors.append(Color(1, 1, 1, a))
	g.colors = colors
	var t := GradientTexture1D.new()
	t.gradient = g
	return t


func _quad(size: float, mat: Material) -> QuadMesh:
	var q := QuadMesh.new()
	q.size = Vector2(size, size)
	q.material = mat
	return q


func _additive_material() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.disable_receive_shadows = true
	return m


func _base_particles(node_name: String, count: int, lifetime: float) -> GPUParticles3D:
	var ps := GPUParticles3D.new()
	ps.name = node_name
	ps.amount = count
	ps.lifetime = lifetime
	ps.preprocess = lifetime
	ps.local_coords = false
	ps.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	ps.visibility_aabb = AABB(Vector3(-25, -6, -25), Vector3(50, 16, 50))
	add_child(ps)
	return ps


func _make_dust() -> GPUParticles3D:
	var ps := _base_particles("Polvo", dust_count, 7.0)
	var m := ParticleProcessMaterial.new()
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = dust_extents
	m.direction = Vector3(1, 0.25, 0)
	m.spread = 180.0
	m.initial_velocity_min = 0.02
	m.initial_velocity_max = 0.12
	m.gravity = Vector3(0.03, 0.02, 0)
	m.turbulence_enabled = true
	m.turbulence_noise_strength = 0.5
	m.turbulence_noise_scale = 5.0
	m.turbulence_influence_min = 0.02
	m.turbulence_influence_max = 0.06
	m.scale_min = 0.6
	m.scale_max = 1.3
	m.color = Color(1.6, 1.3, 0.9)
	m.color_ramp = _fade_ramp(PackedFloat32Array([0.0, 0.25, 0.75, 1.0]), PackedFloat32Array([0.0, 0.55, 0.55, 0.0]))
	ps.process_material = m
	ps.draw_pass_1 = _quad(dust_size, _additive_material())
	return ps


func _make_fireflies() -> GPUParticles3D:
	var ps := _base_particles("Luciernagas", fireflies_count, 6.0)
	var m := ParticleProcessMaterial.new()
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	m.emission_box_extents = fireflies_extents
	m.spread = 180.0
	m.initial_velocity_min = 0.05
	m.initial_velocity_max = 0.25
	m.gravity = Vector3.ZERO
	m.turbulence_enabled = true
	m.turbulence_noise_strength = 1.2
	m.turbulence_noise_scale = 3.0
	m.turbulence_influence_min = 0.05
	m.turbulence_influence_max = 0.15
	m.color = firefly_color
	# Parpadeo: tres destellos por vida, desfasados por la vida aleatoria.
	m.color_ramp = _fade_ramp(
			PackedFloat32Array([0.0, 0.12, 0.25, 0.42, 0.55, 0.72, 0.86, 1.0]),
			PackedFloat32Array([0.0, 1.0, 0.1, 0.9, 0.05, 1.0, 0.2, 0.0]))
	m.lifetime_randomness = 0.4
	ps.process_material = m
	ps.draw_pass_1 = _quad(firefly_size, _additive_material())
	ps.emitting = false
	return ps


func _make_leaves() -> GPUParticles3D:
	var pts := PackedVector3Array()
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	for path in tree_roots:
		var root := get_node_or_null(path)
		if root == null:
			continue
		for s: Sprite3D in root.find_children("*", "Sprite3D", true, false):
			var h := s.get_aabb().end.y * s.global_transform.basis.get_scale().y
			if h < 2.5:
				continue
			for i in points_per_tree:
				var a := rng.randf() * TAU
				var r := rng.randf_range(0.0, h * 0.22)
				pts.append(s.global_position + Vector3(cos(a) * r, h * rng.randf_range(0.45, 0.8), sin(a) * r * 0.5))
	if pts.is_empty():
		return null
	var img := Image.create(pts.size(), 1, false, Image.FORMAT_RGBF)
	for i in pts.size():
		var v := pts[i] - global_position
		img.set_pixel(i, 0, Color(v.x, v.y, v.z))
	var ps := _base_particles("Hojas", leaves_count, 9.0)
	var aabb := AABB(pts[0], Vector3.ZERO)
	for v in pts:
		aabb = aabb.expand(v)
	ps.visibility_aabb = AABB(aabb.position - global_position - Vector3(4, 10, 4), aabb.size + Vector3(8, 14, 8))
	var m := ParticleProcessMaterial.new()
	m.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_POINTS
	m.emission_point_texture = ImageTexture.create_from_image(img)
	m.emission_point_count = pts.size()
	m.spread = 180.0
	m.initial_velocity_min = 0.0
	m.initial_velocity_max = 0.2
	m.gravity = Vector3(0.18, -0.45, 0.06)
	m.damping_min = 0.2
	m.damping_max = 0.4
	m.turbulence_enabled = true
	m.turbulence_noise_strength = 1.5
	m.turbulence_noise_scale = 2.5
	m.turbulence_influence_min = 0.08
	m.turbulence_influence_max = 0.2
	m.angle_min = -180.0
	m.angle_max = 180.0
	m.angular_velocity_min = -120.0
	m.angular_velocity_max = 120.0
	m.scale_min = 0.7
	m.scale_max = 1.2
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.45, 0.75, 1.0])
	g.colors = PackedColorArray([Color(0.45, 0.62, 0.2), Color(0.78, 0.72, 0.25), Color(0.9, 0.52, 0.18), Color(0.7, 0.32, 0.12)])
	var gt := GradientTexture1D.new()
	gt.gradient = g
	m.color_initial_ramp = gt
	m.color_ramp = _fade_ramp(PackedFloat32Array([0.0, 0.08, 0.85, 1.0]), PackedFloat32Array([0.0, 1.0, 1.0, 0.0]))
	ps.process_material = m
	var mat := StandardMaterial3D.new()
	mat.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	mat.vertex_color_use_as_albedo = true
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
	mat.alpha_scissor_threshold = 0.5
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_NEAREST
	mat.albedo_texture = _leaf_texture()
	mat.cull_mode = BaseMaterial3D.CULL_DISABLED
	ps.draw_pass_1 = _quad(leaf_size, mat)
	return ps


## Hoja de 6×5 px en blanco (el color sale del ramp): forma de gota con nervio.
func _leaf_texture() -> ImageTexture:
	var rows := ["..##..", ".####.", "######", ".#o##.", "..#..."]
	var img := Image.create(6, 5, false, Image.FORMAT_RGBA8)
	for y in rows.size():
		for x in rows[y].length():
			var c: String = rows[y][x]
			if c == "#":
				img.set_pixel(x, y, Color(1, 1, 1, 1))
			elif c == "o":
				img.set_pixel(x, y, Color(0.75, 0.75, 0.75, 1))
	return ImageTexture.create_from_image(img)
