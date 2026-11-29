extends SceneTree
# Capturas del pueblo principal desde la cámara del juego (con ventana: necesita GPU).
#   Godot_console --path . -s res://tools/capture_pueblo.gd -- [carpeta_salida] [vistas]
# Vistas por defecto: los nodos de PuntosDeVista + "cenital" (cámara ortográfica
# desde arriba, sin niebla ni DOF, para el plano de docs/diseno_pueblo.md).
# "General" usa la cámara del juego alejada (distance 42, pitch 28).
# Con la vista "sin_tono" en la lista se quita el nodo TonoPiedra (comparar el
# tono de la piedra antes/después); los archivos llevan el sufijo _sin_tono.
# Con "hora=<preset>" (manana, mediodia, atardecer, noche) se pone ese horario
# (Ambiente/HoraDelDia) y los archivos llevan el sufijo _<preset>.

const SCENE := "res://scenes/pueblo_principal.tscn"
const SIZE := Vector2i(1600, 900)
# Vista cenital: centro (x, z) y alto visible en metros (ancho según la ventana).
const TOP_CENTER := Vector2(6.0, -12.0)
const TOP_HEIGHT_M := 78.0
const TOP_SIZE := Vector2i(1600, 1080)

var out_dir := "res://docs/capturas"
var only: PackedStringArray = []
var suffix := ""


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		out_dir = args[0]
	if args.size() > 1:
		only = args[1].split(",")
	_run.call_deferred()


func _wait(frames: int) -> void:
	for i in frames:
		await process_frame


func _save(name: String) -> void:
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	var path := out_dir.path_join("pueblo_%s%s.png" % [name, suffix])
	img.save_png(ProjectSettings.globalize_path(path) if path.begins_with("res://") else path)
	print("captura: ", path)


func _run() -> void:
	DisplayServer.window_set_size(SIZE)
	root.size = SIZE
	var scene: Node = load(SCENE).instantiate()
	if only.has("sin_tono"):
		scene.get_node("TonoPiedra").free()
		suffix = "_sin_tono"
	root.add_child(scene)
	root.get_node("GameFeel").mute = true
	for item in only:
		if item.begins_with("hora="):
			var hora := item.substr(5)
			var tod: Node = scene.get_node("Ambiente/HoraDelDia")
			for i in tod.presets.size():
				if tod.presets[i].resource_path.get_file().get_basename() == hora:
					tod.set_preset(i, true)
			suffix += "_" + hora
	var p: CharacterBody3D = scene.get_node("Player")
	var cam: Camera3D = scene.get_node("OctopathCamera")
	var hud := scene.get_node_or_null("HUD")
	await _wait(10)
	for marker: Node3D in scene.get_node("PuntosDeVista").get_children():
		var n := marker.name.to_snake_case()
		if only.size() > 0 and not only.has(n):
			continue
		if n == "general":
			cam.set("distance", 42.0)
			cam.set("pitch_degrees", 28.0)
		p.global_position = marker.global_position + Vector3.UP * 0.05
		p.velocity = Vector3.ZERO
		await _wait(4)
		cam.set("_focus_point", p.global_position + cam.get("focus_offset"))
		await _wait(45)  # niebla volumétrica y DOF se asientan
		await _save(n)
		if n == "general":
			cam.set("distance", 14.0)
			cam.set("pitch_degrees", 18.0)
	if only.size() == 0 or only.has("cenital"):
		await _top_view(scene, cam, hud)
	quit()


func _top_view(scene: Node, game_cam: Camera3D, hud: Node) -> void:
	DisplayServer.window_set_size(TOP_SIZE)
	root.size = TOP_SIZE
	var env: Environment = (scene.get_node("WorldEnvironment") as WorldEnvironment).environment
	env.volumetric_fog_enabled = false
	env.fog_enabled = false
	var clouds := scene.get_node_or_null("Ambiente/SombrasNubes")
	if clouds:
		clouds.visible = false
	(scene.get_node("Sun") as DirectionalLight3D).directional_shadow_max_distance = 300.0
	for n in ["Vignette", "HUD"]:
		var c := scene.get_node_or_null(n)
		if c is CanvasItem:
			c.visible = false
		elif c is CanvasLayer:
			c.visible = false
	var top := Camera3D.new()
	top.projection = Camera3D.PROJECTION_ORTHOGONAL
	top.size = TOP_HEIGHT_M
	top.far = 400.0
	scene.add_child(top)
	top.global_position = Vector3(TOP_CENTER.x, 150.0, TOP_CENTER.y)
	top.look_at(Vector3(TOP_CENTER.x, 0.0, TOP_CENTER.y), Vector3(0, 0, -1))
	game_cam.current = false
	top.current = true
	await _wait(30)
	await _save("cenital")
