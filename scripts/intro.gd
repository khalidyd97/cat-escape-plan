extends RefCounted
## The break-out: Biscuit escapes from the vet's room into the alley.
## Scene time runs from 0 to LAND. The cat always moves towards -z.

const LAND := 3.4
const SHORT_START := 2.05
const TABLE := Vector3(0, 1.0, 10.0)
const CART := Vector3(0, 0.98, 7.85)
const WINDOW_Z := 5.0
const VET_SPOT := Vector3(0.95, 0, 12.4)

var game: Node3D
var time := 0.0
var full := true
var active := false
var landed := false
var control_after := 1.6     # seconds after landing until the player has control
var _rate := 1.0
var _clock := 0.0
var _smashed := false
var _tray_hit := false
var _said := {}
var _tray: Array[Dictionary] = []


func _init(p_game: Node3D) -> void:
	game = p_game


## Everyone in place for the start screen.
func set_scene() -> void:
	active = false
	landed = false
	time = 0.0
	_smashed = false
	_tray_hit = false
	_said.clear()
	_tray.clear()
	game.cat.position = TABLE
	game.cat.rotation = Vector3.ZERO
	game.cat.mode = "sit"
	game.cat.fear = 0.0
	game.cat.look = Vector2.ZERO
	game.cat.glance = Vector2.ZERO
	game.cat.snap()
	game.vet.visible = true
	game.vet.position = VET_SPOT
	game.vet.rotation.y = PI
	game.vet.mode = "busy"
	game.vet.hold_cone(false)
	game.vet.snap()


func start(p_full: bool) -> void:
	full = p_full
	active = true
	landed = false
	time = 0.0 if full else SHORT_START
	_rate = 1.0 if full else (LAND - SHORT_START) / 0.7
	control_after = 1.6 if full else 0.8
	if not full:
		game.vet.visible = false
		_break_tray()


func skip() -> void:
	if not active or landed or time > LAND - 0.35:
		return
	_break_tray()
	time = LAND - 0.3
	_rate = 1.0
	control_after = 0.35


func _once(key: String, at: float) -> bool:
	if time < at or _said.has(key):
		return false
	_said[key] = true
	return true


## Horizontal and vertical place of the cat at scene time t.
static func cat_at(t: float) -> Vector3:
	if t < 1.6:
		return TABLE
	if t < 2.0:
		var u := (t - 1.6) / 0.4
		return TABLE.lerp(CART, u) + Vector3(0, 0.55 * 4.0 * u * (1.0 - u), 0)
	if t < 2.4:
		var u := (t - 2.0) / 0.4
		return Vector3(0, lerpf(CART.y, 1.75, sin(u * PI / 2)), lerpf(CART.z, WINDOW_Z, u))
	if t < 2.9: # slow motion through the glass
		var u := (t - 2.4) / 0.5
		return Vector3(0, 1.75 + 0.2 * sin(u * PI / 2), lerpf(WINDOW_Z, 4.0, u))
	var u := clampf((t - 2.9) / 0.5, 0.0, 1.0)
	return Vector3(0, 1.95 * (1.0 - u * u), lerpf(4.0, 0.0, u))


func update(dt: float) -> void:
	_clock += dt
	var cat: Node3D = game.cat
	var vet: Node3D = game.vet
	if not active:
		# Start screen: look around a little
		cat.look = Vector2(sin(_clock * 0.7) * 0.18, 0.0)
		cat.glance = Vector2(sin(_clock * 0.7 + 0.5), 0.0)
		_camera(Vector3(sin(_clock * 0.35) * 0.35, 2.0, -3.5), Vector3(0, 2.05, 0), 36.0, 4.0)
		return
	time += dt * _rate
	var slow := full and time > 2.4 and time < 2.9
	if not landed:
		cat.position = cat_at(time)
	if full:
		_act_vet(dt)
	if _once("noticed", 0.8) and full:
		cat.fear = 0.0
	if time < 0.8:
		cat.look = cat.look.lerp(Vector2.ZERO, dt * 5.0)
		_camera(Vector3(0.2, 2.0, -3.4), Vector3(0, 2.0, 0), 36.0, 4.0)
	elif time < 1.6:
		if time < 1.15: # over the shoulder, at the cone
			cat.look = cat.look.lerp(Vector2(-0.95, 0.05), 1.0 - exp(-dt * 16.0))
			cat.glance = Vector2(1.0, 0.4)
		else: # straight at the player
			cat.look = cat.look.lerp(Vector2.ZERO, 1.0 - exp(-dt * 26.0))
			cat.glance = Vector2.ZERO
			cat.fear = 1.0
			if _once("gasp", 1.15):
				game.sfx.play("scare", 0.95)
				game.fx.centre = Vector2(0.5, 0.5)
				game.fx.rush(1.0, 0.55)
				game.fx.sweat_from(cat.position + Vector3(0, 1.15, -0.1), -0.4, 6)
				game.shake(0.25)
		if time < 1.15:
			_camera(Vector3(0.1, 1.95, -2.4), Vector3(-0.15, 1.85, 0), 40.0, 9.0)
		else: # sudden close-up
			_camera(Vector3(0.05, 1.85, -2.0), Vector3(0, 1.78, 0), 29.0, 24.0)
		if time > 1.48:
			cat.mode = "crouch"
	elif time < 2.4:
		cat.look = cat.look.lerp(Vector2(-0.85, 0.0), 1.0 - exp(-dt * 9.0)) # his face stays in the picture
		cat.fear = 0.8
		cat.mode = "leap"
		if time > 1.97 and not _tray_hit:
			_break_tray()
			game.sfx.play("crash", 1.5, -6.0)
		if _once("jump", 1.6) and full:
			game.sfx.play("jump")
		_camera(Vector3(2.7, 2.0, 0.6), Vector3(0, 1.55, 0.0), 56.0, 7.0)
	elif not landed:
		cat.look = cat.look.lerp(Vector2.ZERO, 1.0 - exp(-dt * 12.0))
		cat.mode = "leap" if time < 3.05 else "down"
		cat.fear = 0.5
		if not _smashed:
			_smash()
		_camera(Vector3(0.75, 2.35, 4.7), Vector3(0, 1.5, -2.0), 56.0, 6.0)
	if not full and time < 2.4:
		game.cam_snap()
	_move_tray(dt)
	game.shards.update(dt * (0.22 if slow else 1.0))
	if time >= LAND and not landed:
		landed = true
		active = false
		cat.position = Vector3.ZERO
		cat.fear = 0.0
		cat.look = Vector2.ZERO


func _act_vet(dt: float) -> void:
	var vet: Node3D = game.vet
	if time < 1.6:
		vet.mode = "show" if time > 0.25 else "busy"
		vet.rotation.y = lerp_angle(PI, 0.0, smoothstep(0.1, 0.6, time))
		if _once("ready", 0.3):
			vet.hold_cone(true)
			game.sfx.play("shout", 1.1 * game.vet.VOICE, -3.0)
		vet.position = VET_SPOT + Vector3(-0.15, 0, -0.5) * smoothstep(0.8, 1.6, time)
	elif time < 3.0:
		vet.mode = "lunge"
		vet.position = VET_SPOT + Vector3(-0.15, 0, -0.5) + Vector3(-0.5, 0, -1.0) * smoothstep(1.6, 2.0, time)
		if _once("miss", 1.75):
			game.sfx.play("shout", 1.35 * game.vet.VOICE)


func _smash() -> void:
	_smashed = true
	game.sfx.play("glass")
	game.sfx.play("meow", 1.15, -3.0)
	var room: Node3D = game.room
	room.get_node("Glass").visible = false
	for i in 46:
		var p := Vector3(randf_range(-1.8, 1.8), randf_range(1.1, 3.4), WINDOW_Z + 0.15)
		var away := (p - Vector3(0, 1.8, WINDOW_Z + 2.0)).normalized()
		game.shards.throw(p, away * randf_range(4.0, 10.0) + Vector3(0, randf_range(0.0, 3.5), -3.0), randf_range(0.5, 1.5), randf_range(1.2, 2.2))
	game.shake(0.25)
	game.fx.centre = Vector2(0.5, 0.45)
	game.fx.impact(0.07)
	game.fx.rush(1.0, 0.5)


func _break_tray() -> void:
	if _tray_hit:
		return
	_tray_hit = true
	for n: Node3D in game.room.get_node("Tray").get_children():
		_tray.append({"n": n, "v": Vector3(randf_range(-2.5, 2.5), randf_range(3.0, 5.5), randf_range(-1.5, 2.5)), "w": Vector3(randf_range(-9, 9), randf_range(-9, 9), randf_range(-9, 9))})


func _move_tray(dt: float) -> void:
	for t in _tray:
		var n: Node3D = t.n
		t.v.y -= 14.0 * dt
		n.position += t.v * dt
		if n.position.y < -0.9:
			n.position.y = -0.9
			t.v = Vector3(t.v.x * 0.6, -t.v.y * 0.4, t.v.z * 0.6)
			t.w *= 0.6
		n.rotation += t.w * dt


func _camera(offset: Vector3, look: Vector3, width: float, quick: float) -> void:
	game.aim(offset, look, width, quick)
