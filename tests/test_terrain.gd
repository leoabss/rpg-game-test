extends SceneTree
# Test de terreno caminable con input simulado sobre el ejemplo del catálogo
# (scenes/catalogo_assets.tscn, nodo EjemploTerreno): subir escaleras de 1 y 2 m,
# subir la pendiente y cruzar los dos puentes.
# Correr: Godot_console --headless --path . -s res://tests/test_terrain.gd
# Debe terminar con "RESULTADO: OK (0 fallos)".

var scene: Node
var p
var failures := 0


func _initialize() -> void:
	_run.call_deferred()


func walk(start: Vector3, actions: Array, seconds: float) -> Dictionary:
	p.global_position = start
	p.velocity = Vector3.ZERO
	for i in 3:
		await physics_frame
	var max_y := -INF
	for a in actions:
		Input.action_press(a)
	var frames := int(seconds * 60.0)
	for i in frames:
		await physics_frame
		max_y = maxf(max_y, p.global_position.y)
	for a in actions:
		Input.action_release(a)
	for i in 10:
		await physics_frame
	return {"end": p.global_position, "max_y": max_y}


func check(cond: bool, msg: String, r: Dictionary) -> void:
	var status := "OK" if cond else "FALLO"
	if not cond:
		failures += 1
	print("%-46s %s  fin=%s  y_max=%.2f" % [msg, status, r["end"].snappedf(0.01), r["max_y"]])


func _run() -> void:
	scene = load("res://scenes/catalogo_assets.tscn").instantiate()
	root.add_child(scene)
	root.get_node("GameFeel").mute = true
	p = scene.get_node("Player")
	var ex: Node3D = scene.get_node("EjemploTerreno")
	var o := ex.global_position
	for i in 10:
		await physics_frame

	# 1) Escalera larga (2 m) hasta lo alto del acantilado.
	var r := await walk(o + Vector3(6, 0, 4.5), ["move_up"], 1.75)
	check(r["end"].y > 1.9 and r["end"].z < o.z and r["end"].z > o.z - 2.0, "escalera larga -> acantilado (2 m)", r)
	# 2) Escalera de 1 m: suelo -> nivel bajo de la plataforma.
	r = await walk(o + Vector3(17, 0, 3.0), ["move_up"], 1.6)
	check(r["end"].y > 0.9 and r["end"].z < o.z, "escalera 1 m -> plataforma nivel 1", r)
	# 3) Escalera de 1 m: nivel bajo -> nivel alto.
	r = await walk(o + Vector3(18.5, 1.05, -0.3), ["move_up"], 1.8)
	check(r["end"].y > 1.9 and r["end"].z < o.z - 2.5, "escalera 1 m -> plataforma nivel 2", r)
	# 4) Pendiente: desde el suelo hasta el nivel bajo de la plataforma.
	r = await walk(o + Vector3(26, 0, -3.0), ["move_left"], 2.2)
	check(r["end"].y > 0.9 and r["end"].x < o.x + 21.0, "pendiente -> plataforma nivel 1", r)
	# 5) Puente de madera (cruza +X, 6 m).
	r = await walk(o + Vector3(28, 0, 2.0), ["move_right"], 3.2)
	check(r["end"].x > o.x + 37.0 and r["max_y"] > 0.3, "cruzar puente de madera", r)
	# 6) Puente de piedra (arco, cruza +X, 6 m).
	r = await walk(o + Vector3(28, 0, -6.0), ["move_right"], 3.6)
	check(r["end"].x > o.x + 37.0 and r["max_y"] > 1.2, "cruzar puente de piedra (arco)", r)
	print("RESULTADO: %s (%d fallos)" % ["OK" if failures == 0 else "FALLOS", failures])
	quit()
