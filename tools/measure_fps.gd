extends SceneTree
# Mide FPS del pueblo principal con ventana (1600×900, vsync off) en varios puntos
# de vista, con las luces de los faroles encendidas y apagadas.
#   Godot_console --path . -s res://tools/measure_fps.gd -- [vistas separadas por coma]

const SCENE := "res://scenes/pueblo_principal.tscn"
const SIZE := Vector2i(1600, 900)
const SECONDS := 3.0

var views: PackedStringArray = ["Plaza", "Mercado", "CalleMayor", "Taberna", "PuentePiedra", "General"]


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		views = args[0].split(",")
	_run.call_deferred()


func _wait(frames: int) -> void:
	for i in frames:
		await process_frame


func _measure() -> float:
	await _wait(30)
	var t0 := Time.get_ticks_usec()
	var frames := 0
	while Time.get_ticks_usec() - t0 < int(SECONDS * 1_000_000.0):
		await process_frame
		frames += 1
	return frames / ((Time.get_ticks_usec() - t0) / 1_000_000.0)


func _run() -> void:
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	DisplayServer.window_set_size(SIZE)
	root.size = SIZE
	Engine.max_fps = 0
	var scene: Node = load(SCENE).instantiate()
	root.add_child(scene)
	root.get_node("GameFeel").mute = true
	var p: Node3D = scene.get_node("Player")
	var cam: Camera3D = scene.get_node("OctopathCamera")
	var lights: Array = scene.find_children("*", "OmniLight3D", true, false)
	print("luces omni: %d (con sombra: %d)" % [lights.size(), lights.filter(func(l): return l.shadow_enabled).size()])
	print("%-14s %10s %10s" % ["vista", "con luces", "sin luces"])
	for v in views:
		var marker: Node3D = scene.get_node("PuntosDeVista/" + v)
		if v == "General":
			cam.set("distance", 42.0)
			cam.set("pitch_degrees", 28.0)
		p.global_position = marker.global_position + Vector3.UP * 0.05
		await _wait(3)
		cam.set("_focus_point", p.global_position + cam.get("focus_offset"))
		for l in lights:
			l.visible = true
		var on := await _measure()
		for l in lights:
			l.visible = false
		var off := await _measure()
		print("%-14s %10.0f %10.0f   (%.2f ms/frame por las luces)" % [v, on, off, 1000.0 / on - 1000.0 / off])
		if v == "General":
			cam.set("distance", 14.0)
			cam.set("pitch_degrees", 18.0)
	quit()
