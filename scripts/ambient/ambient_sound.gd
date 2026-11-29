class_name AmbientSound
extends Node3D
## Sonido ambiente placeholder generado por código (sin archivos), a volumen bajo:
##  - viento: ruido filtrado en bucle con ráfagas lentas (siempre);
##  - pájaros: trinos cortos al azar, desde árboles cercanos al jugador (de día);
##  - agua: murmullo en bucle desde el punto del arroyo más cercano al jugador
##    (AudioStreamPlayer3D: solo se oye cerca);
##  - grillos: bucle de chirridos (de noche).
## Los volúmenes por capa los pone TimeOfDay (`wind_volume`, `birds_volume`,
## `crickets_volume`) y se acercan suavemente. Para sonidos reales, reemplazar
## los streams de los reproductores. Respeta GameFeel.mute (tests).

## El oyente (normalmente el jugador): pájaros y agua se colocan respecto a él.
@export var follow: Node3D
## Volumen general (dB) y por capa a volumen 1.
@export var master_db: float = -6.0
@export var wind_db: float = -20.0
@export var birds_db: float = -16.0
@export var crickets_db: float = -24.0
@export var water_db: float = -8.0
## Tramo del arroyo: x del centro y rango z (el sonido del agua se pone en el
## punto más cercano al oyente).
@export var stream_x: float = 32.0
@export var stream_z_range: Vector2 = Vector2(-21.0, 24.0)
@export var stream_y: float = -0.3
## Nodos con árboles (Sprite3D) de donde salen los pájaros.
@export var tree_roots: Array[NodePath] = []

const RATE := 16000

var wind: AudioStreamPlayer
var crickets: AudioStreamPlayer
var water: AudioStreamPlayer3D
var birds: Array[AudioStreamPlayer3D] = []

var _bird_streams: Array[AudioStreamWAV] = []
var _trees: PackedVector3Array = []
var _targets := {"wind": 0.0, "birds": 0.0, "crickets": 0.0}
var _levels := {"wind": 0.0, "birds": 0.0, "crickets": 0.0}
var _bird_timer: float = 1.0
var _rng := RandomNumberGenerator.new()
var _tod: Node


func _ready() -> void:
	_rng.seed = 99
	wind = AudioStreamPlayer.new()
	wind.name = "Viento"
	wind.stream = _make_wind()
	add_child(wind)
	crickets = AudioStreamPlayer.new()
	crickets.name = "Grillos"
	crickets.stream = _make_crickets()
	add_child(crickets)
	water = AudioStreamPlayer3D.new()
	water.name = "Agua"
	water.stream = _make_water()
	water.unit_size = 5.0
	water.max_distance = 26.0
	water.volume_db = master_db + water_db
	add_child(water)
	for i in 4:
		_bird_streams.append(_make_bird(i))
	for i in 3:
		var b := AudioStreamPlayer3D.new()
		b.name = "Pajaro%d" % i
		b.unit_size = 8.0
		b.max_distance = 45.0
		add_child(b)
		birds.append(b)
	for path in tree_roots:
		var root := get_node_or_null(path)
		if root:
			for s: Node3D in root.find_children("*", "Sprite3D", true, false):
				_trees.append(s.global_position)
	_connect_tod.call_deferred()


func _connect_tod() -> void:
	_tod = get_tree().get_first_node_in_group(&"time_of_day")
	if _tod:
		_tod.changed.connect(_on_tod_changed)
	_on_tod_changed()
	_levels = _targets.duplicate()
	if not _muted():
		wind.play()
		crickets.play()
		water.play()


func _on_tod_changed() -> void:
	if _tod and _tod.current:
		_targets.wind = _tod.current.wind_volume
		_targets.birds = _tod.current.birds_volume
		_targets.crickets = _tod.current.crickets_volume


func _muted() -> bool:
	var gf := get_node_or_null(^"/root/GameFeel")
	return gf != null and gf.get(&"mute") == true


static func _to_db(level: float, base_db: float) -> float:
	return -80.0 if level <= 0.001 else base_db + linear_to_db(level)


func _process(delta: float) -> void:
	if _muted():
		for p: Node in [wind, crickets, water]:
			if p.playing:
				p.stop()
		return
	for k in _levels:
		_levels[k] = move_toward(_levels[k], _targets[k], delta * 0.5)
	wind.volume_db = _to_db(_levels.wind, master_db + wind_db)
	crickets.volume_db = _to_db(_levels.crickets, master_db + crickets_db)
	if follow:
		var f := follow.global_position
		water.global_position = Vector3(stream_x, stream_y, clampf(f.z, stream_z_range.x, stream_z_range.y))
	# Pájaros: un trino cada pocos segundos desde un árbol cercano.
	_bird_timer -= delta
	if _bird_timer <= 0.0:
		_bird_timer = _rng.randf_range(1.5, 5.0)
		if _levels.birds > 0.02 and _rng.randf() < _levels.birds:
			_play_bird()


func _play_bird() -> void:
	var player: AudioStreamPlayer3D = null
	for b in birds:
		if not b.playing:
			player = b
			break
	if player == null:
		return
	var origin := follow.global_position if follow else global_position
	var pos := origin + Vector3(_rng.randf_range(-15, 15), 5.0, _rng.randf_range(-20, 5))
	if not _trees.is_empty():
		for i in 12:
			var t := _trees[_rng.randi() % _trees.size()]
			if t.distance_to(origin) < 30.0:
				pos = t + Vector3(0, 4.0, 0)
				break
	player.global_position = pos
	player.stream = _bird_streams[_rng.randi() % _bird_streams.size()]
	player.pitch_scale = _rng.randf_range(0.9, 1.12)
	player.volume_db = _to_db(_levels.birds, master_db + birds_db)
	player.play()


# --- Generación de sonidos ---------------------------------------------------------

func _wav(data: PackedFloat32Array, loop: bool) -> AudioStreamWAV:
	var bytes := PackedByteArray()
	bytes.resize(data.size() * 2)
	for i in data.size():
		bytes.encode_s16(i * 2, int(clampf(data[i], -1.0, 1.0) * 32767.0))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = RATE
	w.data = bytes
	if loop:
		w.loop_mode = AudioStreamWAV.LOOP_FORWARD
		w.loop_end = data.size()
	return w


## Fundido cruzado del final sobre el principio: bucle sin chasquido.
func _make_loop(raw: PackedFloat32Array, fade: int) -> PackedFloat32Array:
	var n := raw.size() - fade
	var out := raw.slice(0, n)
	for i in fade:
		var t := float(i) / fade
		out[i] = raw[i] * t + raw[n + i] * (1.0 - t)
	return out


func _make_wind() -> AudioStreamWAV:
	var n := RATE * 6
	var fade := RATE / 2
	var raw := PackedFloat32Array()
	raw.resize(n + fade)
	var lp := 0.0
	var lp2 := 0.0
	for i in raw.size():
		var t := float(i) / RATE
		# Ráfagas: el corte del filtro sube y baja despacio.
		var gust := 0.5 + 0.3 * sin(TAU * t / 6.5) + 0.2 * sin(TAU * t / 2.3 + 1.0)
		var k := 0.015 + 0.035 * gust
		lp += (_rng.randf_range(-1.0, 1.0) - lp) * k
		lp2 += (lp - lp2) * k
		raw[i] = lp2 * 6.0 * (0.55 + 0.45 * gust)
	return _wav(_make_loop(raw, fade), true)


func _make_water() -> AudioStreamWAV:
	var n := RATE * 4
	var fade := RATE / 2
	var raw := PackedFloat32Array()
	raw.resize(n + fade)
	var lp := 0.0
	var prev := 0.0
	var bubble_f := 0.0
	var bubble_t := 1.0
	for i in raw.size():
		var t := float(i) / RATE
		# Murmullo: ruido de banda media + burbujas (tonos cortos que suben).
		var noise := _rng.randf_range(-1.0, 1.0)
		lp += (noise - lp) * 0.25
		var band := lp - prev
		prev = lp
		if _rng.randf() < 0.0012:
			bubble_f = _rng.randf_range(500.0, 1100.0)
			bubble_t = 0.0
		bubble_t += 1.0 / RATE
		var bubble := sin(TAU * bubble_f * bubble_t * (1.0 + bubble_t * 6.0)) * exp(-bubble_t * 40.0) * 0.35
		raw[i] = band * 1.3 * (0.8 + 0.2 * sin(TAU * t * 0.7)) + bubble
	return _wav(_make_loop(raw, fade), true)


func _make_crickets() -> AudioStreamWAV:
	var n := RATE * 3
	var data := PackedFloat32Array()
	data.resize(n)
	# Dos grillos con ritmos distintos: pulsos de un tono agudo (~4.4 kHz).
	for c in 2:
		var f := 4400.0 + c * 260.0
		var period := 0.75 if c == 0 else 1.0
		var offset := 0.0 if c == 0 else 0.33
		for i in n:
			var t := float(i) / RATE
			var ph := fmod(t + offset, period)
			var env := 0.0
			# Cada chirrido = 3 pulsos rápidos.
			if ph < 0.12:
				env = sin(PI * fmod(ph, 0.04) / 0.04)
			data[i] += sin(TAU * f * t) * env * 0.25
	return _wav(data, true)


func _make_bird(variant: int) -> AudioStreamWAV:
	var notes := [[2600.0, 3400.0, 0.09], [3200.0, 2400.0, 0.07], [2200.0, 3800.0, 0.05], [3000.0, 3000.0, 0.06]]
	var spec: Array = notes[variant % notes.size()]
	var f0: float = spec[0]
	var f1: float = spec[1]
	var dur: float = spec[2]
	var count := 2 + variant % 3
	var gap := 0.05
	var total: float = count * (dur + gap) + 0.05
	var n := int(total * RATE)
	var data := PackedFloat32Array()
	data.resize(n)
	var phase := 0.0
	for i in n:
		var t := float(i) / RATE
		var k := int(t / (dur + gap))
		var local := fmod(t, dur + gap)
		if k >= count or local > dur:
			continue
		var u: float = local / dur
		var f := lerpf(f0, f1, u) * (1.0 + 0.04 * sin(TAU * 40.0 * t)) * (1.0 + 0.05 * k)
		phase += TAU * f / RATE
		data[i] = sin(phase) * sin(PI * u) * 0.5
	return _wav(data, false)
