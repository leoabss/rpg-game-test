extends SceneTree
# Test de recorrido del pueblo principal (scenes/pueblo_principal.tscn) con input
# simulado: una vuelta completa por waypoints (sin quedar atascado ni caer por
# huecos), subir a la iglesia y rodearla, cruzar los dos puentes, subir al mirador,
# entrar a los dos huertos por su hueco, y comprobar que bloquean el agua, los
# pretiles (verja de la terraza, muro bajo del mirador), el portón de hierro, las
# vallas de patios y huertos, el portón de madera y el muro del pueblo.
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
		[-3.0, -2.5, "plaza: hacia el eje", 0.0],
		[-3.0, -10.0, "rodear el pozo (entre el pozo y la banca)", 0.0],
		[-4.0, -11.1, "entrada al pasillo del mercado oeste", 0.0],
		[-12.4, -11.1, "recorrer el pasillo del mercado oeste", 0.0],
		[-4.0, -11.1, "salir del pasillo oeste", 0.0],
		[4.0, -11.1, "cruzar el eje", 0.0],
		[12.4, -11.1, "recorrer el pasillo del mercado este", 0.0],
		[4.0, -11.1, "salir del pasillo este", 0.0],
		[0.0, -15.5, "pie de la escalinata", 0.0],
		[0.0, -23.5, "subir a la iglesia (atrio, +2 m)", 2.0],
		[-10.0, -24.0, "terraza: lado oeste", 2.0],
		[-10.0, -43.3, "terraza: detrás de la iglesia (O)", 2.0],
		[10.0, -43.3, "terraza: detrás de la iglesia (E)", 2.0],
		[10.3, -40.5, "rincón detrás de la iglesia (arbustos y vasija)", 2.0],
		[10.0, -24.0, "terraza: lado este", 2.0],
		[0.0, -23.0, "volver al atrio", 2.0],
		[0.0, -14.0, "bajar la escalinata", 0.0],
		[10.0, -2.5, "plaza -> Calle Mayor este", 0.0],
		[26.0, -2.5, "hasta el puente de piedra", 0.0],
		[38.0, -2.5, "cruzar el puente de piedra", 0.0],
		[44.0, -6.5, "frente a la casa común", 0.0],
		[54.5, -7.0, "frente a la casa carreta", 0.0],
		[47.0, -1.5, "calle este -> huerto este", 0.0],
		[47.0, 5.0, "entrar al huerto este (hueco)", 0.0],
		[47.0, -1.5, "salir del huerto este", 0.0],
		[37.0, -2.5, "volver a la calle del arroyo", 0.0],
		[37.0, 12.0, "bajar por la orilla este", 0.0],
		[26.0, 12.0, "cruzar el puente de madera", 0.0],
		[26.0, 21.6, "rincón de la orilla del arroyo (muro sur)", 0.0],
		[24.5, 11.5, "volver al camino sur", 0.0],
		[24.5, 5.0, "rincón: patio de la casa de piedra (por su hueco)", 0.0],
		[24.5, 11.5, "salir del patio", 0.0],
		[0.0, 12.0, "camino sur", 0.0],
		[-20.0, 13.0, "camino sur -> huerto oeste", 0.0],
		[-20.0, 19.5, "entrar al huerto oeste (hueco)", 0.0],
		[-20.0, 13.0, "salir del huerto oeste", 0.0],
		[-8.0, 12.0, "volver al camino sur", 0.0],
		[0.0, 3.0, "subir a la plaza", 0.0],
		[-13.3, -0.5, "Calle Mayor hacia la tienda", 0.0],
		[-13.3, 3.5, "frente a la tienda (junto a la taberna)", 0.0],
		[-13.3, -0.5, "volver a la Calle Mayor", 0.0],
		[15.0, -0.5, "cruzar la plaza por la Calle Mayor", 0.0],
		[15.0, 5.0, "frente a la casa de piedra", 0.0],
		[0.0, 12.0, "volver al camino sur", 0.0],
		[-29.0, 11.0, "pie del mirador", 0.0],
		[-29.0, 7.8, "mirador nivel 1 (+1 m)", 1.0],
		[-27.5, 7.7, "mirador: pie de la 2.a escalera", 1.0],
		[-27.5, 4.0, "mirador nivel 2 (+2 m)", 2.0],
		[-27.5, 7.85, "bajar al nivel 1", 1.0],
		[-29.0, 7.8, "hacia la escalera 1", 1.0],
		[-30.0, 6.8, "rincón del mirador (franja oeste del nivel 1)", 1.0],
		[-29.0, 7.8, "volver a la escalera 1", 1.0],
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
	# Pretiles reales (ya no hay muros invisibles en terraza ni mirador).
	e = await push(Vector3(-8, 2.05, -24), ["move_down"], 2.0)
	check(e.y > 1.9 and e.z < -20.25, "verja: no cae por el frente de la terraza")
	e = await push(Vector3(8, 2.05, -24), ["move_down", "move_right"], 2.0)
	check(e.y > 1.9 and e.z < -20.25, "verja: frente este de la terraza")
	e = await push(Vector3(-11, 2.05, -30), ["move_left"], 2.0)
	check(e.y > 1.9 and e.x > -13.5, "verja: no cae por el lado de la terraza")
	e = await push(Vector3(11, 2.05, -36), ["move_right"], 2.0)
	check(e.y > 1.9 and e.x < 13.5, "verja: lado este de la terraza")
	e = await push(Vector3(0, 2.05, -43.3), ["move_up"], 2.0)
	check(e.y > 1.9 and e.z > -44.25, "portón de hierro cerrado (jardín de la iglesia)")
	e = await push(Vector3(-9, 2.05, -43.3), ["move_up"], 2.0)
	check(e.y > 1.9 and e.z > -44.25, "verja del jardín de la iglesia")
	e = await push(Vector3(-27.5, 2.05, 4.0), ["move_up"], 2.0)
	check(e.y > 1.9 and e.z > 2.75, "muro bajo: fondo del mirador")
	e = await push(Vector3(-30.1, 1.05, 5.0), ["move_left"], 2.0)
	check(e.y > 0.9 and e.x > -30.75, "muro bajo: lado oeste del mirador")
	e = await push(Vector3(-26.5, 1.05, 7.4), ["move_right"], 2.0)
	check(e.y > 0.9 and e.x < -25.25, "muro bajo: lado este del mirador")
	e = await push(Vector3(-25.8, 1.05, 7.4), ["move_down"], 2.0)
	check(e.y > 0.9 and e.z < 8.25, "muro bajo: frente del mirador")
	# Vallas y portones.
	e = await push(Vector3(-17, 0, 19), ["move_down"], 2.0)
	check(e.z < 22.0, "valla del huerto oeste")
	e = await push(Vector3(-22, 0, 19), ["move_left"], 2.0)
	check(e.x > -26.0, "portón de madera del huerto oeste")
	e = await push(Vector3(50, 0, 11), ["move_up"], 2.0)
	check(e.z > 8.0, "valla del huerto este")
	e = await push(Vector3(27.5, 0, 11), ["move_up"], 2.0)
	check(e.z > 7.5, "valla del patio de la casa de piedra")
	e = await push(Vector3(-22, 0, 8), ["move_up"], 2.0)
	check(e.z > 5.4, "valla del patio de la tienda")
	e = await push(Vector3(27, 0, -6), ["move_up"], 2.0)
	check(e.z > -11.0, "valla del patio de la casa grande")
	# Muro del pueblo (con los muros invisibles de respaldo detrás).
	e = await push(Vector3(-45, 0, -8), ["move_up"], 2.0)
	check(e.z > -10.0, "muro: costado oeste del castillo")
	e = await push(Vector3(-31, 0, -8), ["move_up"], 2.0)
	check(e.z > -10.0, "muro: costado este del castillo")
	e = await push(Vector3(0, 0, 18), ["move_down"], 3.0)
	check(e.z < 23.75, "muro sur")
	e = await push(Vector3(-44, 0, -3), ["move_left"], 2.0)
	check(e.x > -46.75, "muro oeste")
	e = await push(Vector3(56, 0, 5), ["move_right"], 2.0)
	check(e.x < 59.75, "muro este")
	e = await push(Vector3(-26.4, 0, -15), ["move_up"], 2.0)
	check(e.z > -20.75, "muro norte")

	# Vegetación: viento aplicado y golpeables de los rincones con botín.
	var wind := 0
	var sprites := 0
	for n in scene.get_tree().get_nodes_in_group(&"viento"):
		for s: Sprite3D in n.find_children("*", "Sprite3D", true, false):
			if s.texture == null:
				continue  # placeholder oculto del arbusto golpeable
			sprites += 1
			if s.material_override is ShaderMaterial and (s.material_override as ShaderMaterial).shader.resource_path.ends_with("sprite_wind_hd2d.gdshader"):
				wind += 1
	print("sprites con viento: %d / %d" % [wind, sprites])
	min_y = 0.0
	max_y = 0.0
	check(sprites > 400 and wind == sprites, "viento en todos los sprites de vegetación")
	var loot := 0
	for corner in ["RinconIglesia", "RinconPatio", "RinconMirador", "RinconArroyo"]:
		for c in scene.get_node("Vegetacion/Rincones/" + corner).get_children():
			if float(c.get(&"drop_chance")) > 0.0:
				loot += 1
	check(loot >= 14, "rincones: %d golpeables con botín" % loot)

	# Ambiente: hora del día (atardecer por defecto, F1 cicla los 4 horarios),
	# faroles que destacan de noche, luciérnagas solo de noche, agua animada,
	# fondo de colinas, sombras de nubes y sonido ambiente.
	var tod = scene.get_node("Ambiente/HoraDelDia")
	check(tod.current_name() == "Atardecer", "horario inicial: %s" % tod.current_name())
	var lamp: OmniLight3D = scene.get_node("Decoracion/Faroles").find_children("*", "OmniLight3D", true, false)[0]
	var parts = scene.get_node("Ambiente/Particulas")
	var energy := {}
	var names := []
	for i in 4:
		var key := InputEventKey.new()
		key.keycode = KEY_F1
		key.pressed = true
		Input.parse_input_event(key)
		await process_frame
		key = key.duplicate()
		key.pressed = false
		Input.parse_input_event(key)
		await process_frame
		var guard := 0
		while tod.is_transitioning() and guard < 20000:
			await process_frame
			guard += 1
		names.append(tod.current_name())
		energy[tod.current_name()] = lamp.light_energy if lamp.visible else 0.0
		if tod.current_name() == "Noche":
			check(parts.fireflies.emitting, "luciérnagas de noche")
		else:
			check(not parts.fireflies.emitting, "sin luciérnagas: %s" % tod.current_name())
	print("horarios con F1: ", names, "  energía del farol: ", energy)
	check(names == ["Noche", "Mañana", "Mediodía", "Atardecer"], "F1 cicla los 4 horarios")
	check(energy.get("Noche", 0.0) > 2.0 * energy.get("Atardecer", 0.0) and energy.get("Mediodía", 1.0) == 0.0,
			"faroles: apagados a mediodía, más fuertes de noche")
	var water: MeshInstance3D = scene.get_node("Terreno/Arroyo/Agua")
	check((water.material_override as ShaderMaterial).shader.resource_path.ends_with("water_hd2d.gdshader"), "agua animada")
	var hills: MeshInstance3D = scene.get_node("Ambiente/Colinas")
	check(hills.mesh != null and hills.mesh.get_faces().size() > 1000, "fondo de colinas generado")
	check((scene.get_node("Ambiente/SombrasNubes") as Decal).texture_albedo != null, "sombras de nubes")
	check(parts.leaves != null and parts.leaves.process_material.emission_point_count > 300, "hojas desde las copas")
	var snd = scene.get_node("Ambiente/Sonido")
	check(snd.wind.stream != null and snd.water.stream != null and snd.crickets.stream != null, "sonido ambiente generado")

	print("RESULTADO: %s (%d fallos)" % ["OK" if failures == 0 else "FALLOS", failures])
	quit()
