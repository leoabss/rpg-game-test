extends SceneTree
# Test de recorrido del pueblo principal (scenes/pueblo_principal.tscn) con input
# simulado: una vuelta completa por waypoints (sin quedar atascado ni caer por
# huecos), subir a la iglesia y rodearla, cruzar los dos puentes, subir al mirador,
# y comprobar que el agua, los bordes de la terraza y los límites bloquean.
# Correr: Godot_console --headless --path . -s res://tests/test_pueblo.gd
# Debe terminar con "RESULTADO: OK (0 fallos)".

const ACTIONS := ["move_left", "move_right", "move_up", "move_down"]

var scene: Node
var p
var failures := 0
var min_y := INF
var max_y := -INF


func _initialize() -> void:
	_run.call_deferred()


func _press(action: String, on: bool) -> void:
	if on and not Input.is_action_pressed(action):
		Input.action_press(action)
	elif not on and Input.is_action_pressed(action):
		Input.action_release(action)


func _release_all() -> void:
	for a in ACTIONS:
		_press(a, false)


## Camina hacia (x, z) con las 8 direcciones del input. false si no llega a tiempo.
func go_to(x: float, z: float, timeout := 12.0, tol := 0.5) -> bool:
	min_y = INF
	max_y = -INF
	for i in int(timeout * 60.0):
		var d := Vector2(x - p.global_position.x, z - p.global_position.z)
		min_y = minf(min_y, p.global_position.y)
		max_y = maxf(max_y, p.global_position.y)
		if d.length() < tol:
			_release_all()
			return true
		var dead := 0.2
		_press("move_right", d.x > dead)
		_press("move_left", d.x < -dead)
		_press("move_down", d.y > dead)
		_press("move_up", d.y < -dead)
		await physics_frame
	_release_all()
	return false


## Empuja en una dirección fija durante `seconds` desde `start`.
func push(start: Vector3, actions: Array, seconds: float) -> Vector3:
	p.global_position = start
	p.velocity = Vector3.ZERO
	for i in 5:
		await physics_frame
	min_y = INF
	for a in actions:
		_press(a, true)
	for i in int(seconds * 60.0):
		await physics_frame
		min_y = minf(min_y, p.global_position.y)
	_release_all()
	for i in 10:
		await physics_frame
	return p.global_position


func check(cond: bool, msg: String) -> void:
	if not cond:
		failures += 1
	print("%-52s %s  pos=%s  y[min %.2f, max %.2f]" % [msg, "OK" if cond else "FALLO",
			p.global_position.snappedf(0.01), min_y, max_y])


func _run() -> void:
	scene = load("res://scenes/pueblo_principal.tscn").instantiate()
	root.add_child(scene)
	root.get_node("GameFeel").mute = true
	p = scene.get_node("Player")
	for i in 20:
		await physics_frame

	# --- Recorrido completo por waypoints: [x, z, nombre, y esperada o null] ---
	var tour := [
		[-30.0, -2.5, "puerta -> Calle Mayor", 0.0],
		[-8.0, -2.5, "Calle Mayor -> plaza", 0.0],
		[-6.0, -12.0, "rodear el pozo", 0.0],
		[0.0, -15.5, "pie de la escalinata", 0.0],
		[0.0, -23.5, "subir a la iglesia (atrio, +2 m)", 2.0],
		[-10.0, -24.0, "terraza: lado oeste", 2.0],
		[-10.0, -44.5, "terraza: detrás de la iglesia (O)", 2.0],
		[10.0, -44.5, "terraza: detrás de la iglesia (E)", 2.0],
		[10.0, -24.0, "terraza: lado este", 2.0],
		[0.0, -23.0, "volver al atrio", 2.0],
		[0.0, -14.0, "bajar la escalinata", 0.0],
		[10.0, -2.5, "plaza -> Calle Mayor este", 0.0],
		[26.0, -2.5, "hasta el puente de piedra", 0.0],
		[38.0, -2.5, "cruzar el puente de piedra", 0.0],
		[44.0, -6.5, "frente a la casa común", 0.0],
		[54.5, -7.0, "frente a la casa carreta", 0.0],
		[37.0, -2.5, "volver a la calle del arroyo", 0.0],
		[37.0, 12.0, "bajar por la orilla este", 0.0],
		[26.0, 12.0, "cruzar el puente de madera", 0.0],
		[0.0, 12.0, "camino sur", 0.0],
		[0.0, 3.0, "subir a la plaza", 0.0],
		[-12.5, 3.5, "frente a la tienda", 0.0],
		[15.0, 5.0, "frente a la casa de piedra", 0.0],
		[0.0, 12.0, "volver al camino sur", 0.0],
		[-29.0, 11.0, "pie del mirador", 0.0],
		[-29.0, 7.8, "mirador nivel 1 (+1 m)", 1.0],
		[-27.5, 7.7, "mirador: pie de la 2.a escalera", 1.0],
		[-27.5, 4.0, "mirador nivel 2 (+2 m)", 2.0],
		[-27.5, 7.7, "bajar al nivel 1", 1.0],
		[-29.0, 7.8, "hacia la escalera 1", 1.0],
		[-29.0, 11.0, "bajar del mirador", 0.0],
		[-36.0, 11.0, "camino sur oeste", 0.0],
		[-38.0, -3.0, "volver a la puerta del castillo", 0.0],
	]
	var lowest := INF
	for w in tour:
		var ok: bool = await go_to(w[0], w[1])
		lowest = minf(lowest, min_y)
		var y_ok := w[3] == null or absf(p.global_position.y - float(w[3])) < 0.25
		# Los puentes se cruzan por encima del tablero (arco de piedra hasta 1.3 m, madera 0.35 m).
		if String(w[2]).begins_with("cruzar el puente de piedra"):
			y_ok = y_ok and max_y > 1.2
		elif String(w[2]).begins_with("cruzar el puente de madera"):
			y_ok = y_ok and max_y > 0.3
		check(ok and y_ok, "recorrido: " + w[2])
	print("altura mínima en todo el recorrido: %.2f" % lowest)
	check(lowest > -0.05, "nunca cae por debajo del suelo (sin huecos)")

	# --- Bloqueos ---
	var e := await push(Vector3(36.5, 0, 5), ["move_left"], 2.0)
	check(e.x > 34.0 and min_y > -0.05, "agua bloqueada desde la orilla este")
	e = await push(Vector3(27.5, 0, 5), ["move_right"], 2.0)
	check(e.x < 30.0 and min_y > -0.05, "agua bloqueada desde la orilla oeste")
	e = await push(Vector3(36.5, 0, -14), ["move_left"], 2.0)
	check(e.x > 34.0 and min_y > -0.05, "agua bloqueada al norte")
	e = await push(Vector3(-8, 2.05, -24), ["move_down"], 2.0)
	check(e.y > 1.9, "no cae por el frente de la terraza")
	e = await push(Vector3(-11, 2.05, -30), ["move_left"], 2.0)
	check(e.y > 1.9 and e.x > -14.0, "no cae por el lado de la terraza")
	e = await push(Vector3(5, 2.05, -45), ["move_up"], 2.0)
	check(e.y > 1.9 and e.z > -48.0, "no cae por el fondo de la terraza")
	e = await push(Vector3(-27.5, 2.05, 4.0), ["move_up"], 2.0)
	check(e.y > 1.9, "no cae por el fondo del mirador")
	e = await push(Vector3(0, 0, 18), ["move_down"], 3.0)
	check(e.z < 24.0, "límite sur")
	e = await push(Vector3(-44, 0, -3), ["move_left"], 2.0)
	check(e.x > -48.0, "límite oeste")
	e = await push(Vector3(56, 0, 5), ["move_right"], 2.0)
	check(e.x < 60.0, "límite este")
	e = await push(Vector3(-30, 0, -15), ["move_up"], 2.0)
	check(e.z > -21.0, "límite norte")

	print("RESULTADO: %s (%d fallos)" % ["OK" if failures == 0 else "FALLOS", failures])
	quit()
