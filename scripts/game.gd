extends Node3D
## Runs the whole game: start screen, break-out, run, getting caught.

const Rules = preload("res://scripts/rules.gd")
const Sim = preload("res://scripts/sim.gd")
const Models = preload("res://scripts/models.gd")
const Stage = preload("res://scripts/stage.gd")
const Player = preload("res://scripts/player.gd")
const VetMotion = preload("res://scripts/vet_motion.gd")
const CHASERS := {"shino": preload("res://scripts/shino.gd"), "vet": preload("res://scripts/chaser.gd")}
const Intro = preload("res://scripts/intro.gd")
const Burst = preload("res://scripts/burst.gd")
const Sfx = preload("res://scripts/sfx.gd")
const Fx = preload("res://scripts/fx.gd")
const Ui = preload("res://scripts/ui.gd")
const Save = preload("res://scripts/save.gd")
const Cool = preload("res://scripts/cool.gd")

enum State { TITLE, INTRO, RUN, CAUGHT, OVER }

const VIEW_AHEAD := 150.0
const SWIPE := 24.0
const RUN_WIDTH := 54.0          # camera width in degrees, on a portrait screen
const FISH_MAX := 200
const HINT_RUNS := 3
const SHIFT := 2048.0            # move the world back this often, so numbers stay small

var state := State.TITLE
var paused := false
var auto_pause := true
var next_seed := 0               # 0 = random; tests set a fixed one

var save := Save.new()
var cool := Cool.new()
var sfx: Sfx
var ui: Ui
var cat: Player
var vet: VetMotion               # Shino or Dr. Cone
var cam: Camera3D
var world: Node3D
var room: Node3D
var shards: Burst
var puffs: Burst
var sparks: Burst
var fx: Fx
var sim: Sim
var intro: Intro

var _base := 0.0
var _acc := 0.0
var _since_land := 0.0
var _control_in := 0.0
var _gap := 3.0
var _trail: Array[Vector3] = []   # x, y, s of the cat, for the vet to follow
var _vet_x := 1.3
var _views := {}                  # obstacle id -> {"o", "nodes"}
var _seen_id := 0
var _pool := {}                   # mesh -> spare nodes
var _chunks: Array[Dictionary] = []
var _chunk_end := 0.0
var _chunk_last := -1
var _fish: MultiMeshInstance3D
var _flying: Array[Dictionary] = []
var _clock := 0.0
var _streak := 0
var _streak_left := 0.0
var _caught_time := 0.0
var _caught_from := Vector3.ZERO
var _vet_from := Vector3.ZERO
var _new_best := false
var _hint_step := 0

var _cam_off := Vector3(0, 2, -3.5)
var _cam_look := Vector3(0, 2, 0)
var _cam_width := 36.0
var _aim_off := Vector3.ZERO
var _aim_look := Vector3.ZERO
var _aim_width := 36.0
var _aim_quick := 5.0
var _shake := 0.0
var _freeze := 0.0               # the picture stands still this long
var _dust_in := 0.0
var _shades: Array[MeshInstance3D] = []   # flat shadows under the cat and the vet in the room

var _touch_from := Vector2.ZERO
var _touch_used := true


func _ready() -> void:
	save.read()
	Stage.build(self)
	if cool.phone:
		cool.calm(self)
	cool.fit(get_viewport())
	get_viewport().size_changed.connect(func() -> void: cool.fit(get_viewport()))
	Models.warm_up()
	world = Node3D.new()
	add_child(world)
	cat = Player.new()
	add_child(cat)
	_call_chaser()
	cam = Camera3D.new()
	cam.near = 0.1
	cam.far = 400.0
	add_child(cam)
	shards = Burst.new()
	shards.setup(Models.shard())
	add_child(shards)
	puffs = Burst.new()
	puffs.setup(Models.puff())
	puffs.gravity = -1.5
	puffs.grow = true
	add_child(puffs)
	sparks = Burst.new()
	sparks.setup(Models.fish())
	sparks.gravity = 6.0
	add_child(sparks)
	fx = Fx.new()
	add_child(fx)
	fx.setup(cam, self)
	for i in 2:
		_shades.append(_make_shade())
	_fish = MultiMeshInstance3D.new()
	_fish.multimesh = MultiMesh.new()
	_fish.multimesh.transform_format = MultiMesh.TRANSFORM_3D
	_fish.multimesh.mesh = Models.fish()
	_fish.multimesh.instance_count = FISH_MAX
	_fish.multimesh.visible_instance_count = 0
	_fish.custom_aabb = AABB(Vector3(-20, -5, -9000), Vector3(40, 30, 18000))
	add_child(_fish)
	sfx = Sfx.new()
	sfx.enabled = save.sound
	add_child(sfx)
	ui = Ui.new()
	add_child(ui)
	ui.start_pressed.connect(start_run.bind(true))
	ui.again_pressed.connect(func() -> void: start_run(false))
	ui.home_pressed.connect(go_home)
	ui.pause_pressed.connect(set_paused.bind(true))
	ui.resume_pressed.connect(set_paused.bind(false))
	ui.sound_pressed.connect(_toggle_sound)
	ui.chaser_pressed.connect(_change_chaser)
	intro = Intro.new(self)
	go_home()


# ---------------------------------------------------------------- flow

func go_home() -> void:
	set_paused(false)
	_reset()
	state = State.TITLE
	intro.update(0.0)
	cam_snap()
	ui.show_title(save.best, save.sound)
	ui.set_chaser(vet.NAME)


func start_run(full: bool) -> void:
	set_paused(false)
	if not full:
		_reset()
	state = State.INTRO
	intro.start(full)
	intro.update(0.0)
	if not full:
		cam_snap()
	ui.start_intro()
	sfx.play("click")


func _reset() -> void:
	_base = 0.0
	_acc = 0.0
	_since_land = 0.0
	_gap = 3.0
	_streak = 0
	_hint_step = 0
	_shake = 0.0
	_freeze = 0.0
	fx.speed = 0.0
	fx.sweat.clear()
	_trail.clear()
	for id: int in _views.keys():
		_drop_view(id)
	for f in _flying:
		_give(f.n)
	_flying.clear()
	for c in _chunks:
		_give(c.n)
	_chunks.clear()
	_chunk_end = -Models.WINDOW_Z
	_chunk_last = -1
	_seen_id = 0
	shards.clear()
	puffs.clear()
	sparks.clear()
	if room:
		room.queue_free()
	room = Models.room()
	add_child(room)
	sim = Sim.new(next_seed if next_seed else randi())
	cat.wear_cone(false)
	cat.show_stars(false)
	cat.side_speed = 0.0
	intro.set_scene()
	_refresh_world()


func _land() -> void:
	state = State.RUN
	_since_land = 0.0
	_control_in = intro.control_after
	_acc = 0.0
	vet.visible = false
	_dust(Vector3(0, 0.1, 0), 9)
	sfx.play("land")
	ui.show_hud()


func set_paused(on: bool) -> void:
	if on and state != State.RUN:
		return
	paused = on
	cool.still(on)
	ui.show_pause(on, save.sound)


func _call_chaser() -> void:
	if vet:
		remove_child(vet)
		vet.queue_free()
	vet = CHASERS[save.chaser].new()
	cat.cone_size = vet.WORN
	add_child(vet)


## The button on the start screen: the other one runs after Biscuit.
func _change_chaser() -> void:
	if state != State.TITLE:
		return
	save.chaser = "vet" if save.chaser == "shino" else "shino"
	save.write()
	_call_chaser()
	intro.set_scene()
	intro.update(0.0)
	ui.set_chaser(vet.NAME)
	sfx.play("click")


func _toggle_sound() -> void:
	save.sound = not save.sound
	sfx.enabled = save.sound
	save.write()
	ui.set_sound(save.sound)
	sfx.play("click")


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and auto_pause and state == State.RUN and not paused:
		set_paused(true)


# ---------------------------------------------------------------- input

func act(action: int) -> void:
	if state == State.RUN and not paused and _control_in <= 0.0:
		sim.act(action)


func _unhandled_input(e: InputEvent) -> void:
	if e is InputEventKey and e.pressed and not e.echo:
		if state == State.INTRO:
			if intro.time > 0.25:
				intro.skip()
			return
		match e.keycode:
			KEY_LEFT, KEY_A:
				act(Rules.Action.LEFT)
			KEY_RIGHT, KEY_D:
				act(Rules.Action.RIGHT)
			KEY_UP, KEY_W, KEY_SPACE:
				act(Rules.Action.JUMP)
			KEY_DOWN, KEY_S:
				act(Rules.Action.SLIDE)
			KEY_ESCAPE, KEY_P:
				if state == State.RUN:
					set_paused(not paused)
	elif e is InputEventScreenTouch and e.index == 0:
		if e.pressed:
			_touch_from = e.position
			_touch_used = false
			if state == State.INTRO and intro.time > 0.25:
				intro.skip()
	elif e is InputEventScreenDrag and e.index == 0 and not _touch_used:
		var d: Vector2 = e.position - _touch_from
		if maxf(absf(d.x), absf(d.y)) >= SWIPE:
			_touch_used = true
			if absf(d.x) > absf(d.y):
				act(Rules.Action.RIGHT if d.x > 0.0 else Rules.Action.LEFT)
			else:
				act(Rules.Action.SLIDE if d.y > 0.0 else Rules.Action.JUMP)


# ---------------------------------------------------------------- every frame

func _process(delta: float) -> void:
	cool.rest(paused or state == State.TITLE or state == State.OVER)
	if paused:
		return
	var dt := minf(delta, 0.05)
	_clock += dt
	fx.update(dt)
	if _freeze > 0.0:
		_freeze -= dt
		return
	match state:
		State.TITLE:
			intro.update(dt)
		State.INTRO:
			intro.update(dt)
			if intro.landed:
				_land()
		State.RUN:
			_run(dt)
		State.CAUGHT:
			_play_caught(dt)
	if state != State.INTRO:
		shards.update(dt)
	puffs.update(dt)
	sparks.update(dt)
	_fly(dt)
	cat.animate(dt)
	if vet.visible:
		vet.animate(dt)
	_place_fish()
	_place_shades()
	_move_camera(dt)


func z_of(s: float) -> float:
	return _base - s


func _run(dt: float) -> void:
	_since_land += dt
	_control_in = maxf(0.0, _control_in - dt)
	_acc += dt
	while _acc >= Rules.TICK and not sim.caught:
		_acc -= Rules.TICK
		sim.step()
	var r := sim.runner
	if r.s - _base > SHIFT:
		_shift_world(SHIFT)
	if r.s > 70.0 and room:
		room.queue_free()
		room = null
	_refresh_world()

	var v := Rules.speed_at(r.s)
	var old_x := cat.position.x
	cat.position = Vector3(r.x, r.y, z_of(r.s + _acc * v))
	cat.side_speed = lerpf(cat.side_speed, (r.x - old_x) / maxf(dt, 0.001), 0.5)
	cat.speed = v
	cat.fear = clampf(sim.stumble_left - Sim.STUMBLE_TIME + 1.6, 0.0, 1.0)
	if not r.grounded:
		cat.mode = "up" if r.vy > 0.0 else "down"
	elif r.slide > 0.0 or _since_land < 0.28:
		cat.mode = "slide"
	else:
		cat.mode = "run"

	_trail.append(Vector3(r.x, r.y, r.s))
	while _trail.size() > 2 and _trail[0].z < r.s - 18.0:
		_trail.pop_front()
	_chase(dt, v)
	_run_dust(dt, v)
	fx.speed = 0.12 + 0.38 * (v - Rules.SPEED_START) / (Rules.SPEED_TOP - Rules.SPEED_START)
	fx.clear = 0.92
	fx.centre = Vector2(0.5, 0.40)
	_handle_events()
	if state != State.RUN:
		return
	_streak_left -= dt
	if _streak_left <= 0.0:
		_streak = 0
	ui.set_score(sim.score(), sim.fish_count)
	ui.set_danger(clampf(sim.stumble_left / Sim.STUMBLE_TIME, 0.0, 1.0))
	_hints(r.s)

	if _since_land > 0.3:
		var wide := RUN_WIDTH + 7.0 * (v - Rules.SPEED_START) / (Rules.SPEED_TOP - Rules.SPEED_START)
		aim(Vector3(r.x * 0.72, 3.9 + r.y * 0.5, 6.4), Vector3(r.x * 0.8, 1.1 + r.y * 0.45, -6.0), wide, 4.5 if _since_land < 1.3 else 14.0)
	else:
		aim(Vector3(0.4, 2.4, 5.6), Vector3(0, 1.3, -3.0), 54.0, 6.0)


## The chaser bursts out of the back door, then follows the path the cat took.
func _chase(dt: float, v: float) -> void:
	const OPEN := 0.5
	if _since_land < OPEN:
		return
	var r := sim.runner
	if not vet.visible and _since_land < OPEN + 0.3:
		vet.visible = true
		vet.mode = "run"
		vet.hold_cone(true)
		vet.snap()
		_gap = 2.9
		sfx.play("crash", 0.8, -7.0)
		sfx.play("shout", vet.VOICE, -1.0)
		_dust(Vector3(Models.WALL_X - 0.4, 1.0, z_of(Models.DOOR_S)), 12)
		shake(0.12)
	if sim.stumble_left > 0.0:
		_gap = move_toward(_gap, 2.5, dt * 14.0)
	elif _since_land > 3.2:
		_gap = move_toward(_gap, 15.0, dt * 2.2)
	vet.speed = v
	vet.mode = "run"
	var at := _trail_at(r.s - _gap)
	_vet_x = lerpf(_vet_x, _free_place(at, r.s - _gap, v), 1.0 - exp(-dt * 9.0))
	var on_sidewalk := absf(_vet_x) > 3.6
	var spot := Vector3(_vet_x, 0.12 if on_sidewalk else minf(at.y, 2.0), z_of(r.s - _gap))
	var out := smoothstep(0.0, 1.0, (_since_land - OPEN) / 0.75)
	if out < 1.0:
		var door := Vector3(Models.WALL_X + 0.6, 0.0, z_of(Models.DOOR_S))
		spot = Vector3(lerpf(door.x, spot.x, out), sin(out * PI) * 0.5, lerpf(door.z, spot.z, out * out))
	vet.rotation.y = lerpf(PI / 2, 0.0, out)
	vet.position = spot
	vet.visible = _gap < 9.0          # further back he is behind the camera


## Beside the cat's path if there is room, otherwise on the sidewalk.
## Never right behind the cat, because that would hide it from the player.
func _free_place(at: Vector3, s: float, v: float) -> float:
	var sidewalk := 4.2 if at.x > -1.0 else -4.2
	if at.y > 2.1:
		return sidewalk
	for side: float in ([1.3, -1.3] if at.x < 1.0 else [-1.3, 1.3]):
		var x := at.x + side
		var free := absf(x) < 3.6
		for id: int in _views:
			var o: Rules.Obstacle = _views[id].o
			if o.type != Rules.Type.CUCUMBER and o.s1 > s - 0.8 and o.s0 - o.ramp < s + v * 0.45 and absf(x - o.lane * Rules.LANE) < 1.5:
				free = false
				break
		if free:
			return x
	return sidewalk


func _trail_at(s: float) -> Vector3:
	for i in range(_trail.size() - 1, -1, -1):
		if _trail[i].z <= s:
			return _trail[i]
	return Vector3.ZERO if _trail.is_empty() else _trail[0]


func _handle_events() -> void:
	for e in sim.events:
		match e.type:
			"jump":
				sfx.play("jump", randf_range(0.95, 1.05), -4.0)
				_dust(cat.position + Vector3(0, 0.1, 0.2), 3)
			"slide":
				sfx.play("slide", 1.0, -4.0)
			"lane":
				sfx.play("lane", randf_range(0.9, 1.1), -5.0)
			"land":
				sfx.play("land", 1.0, -9.0)
				_dust(cat.position + Vector3(0, 0.05, 0), 3)
			"fish":
				_streak = _streak + 1 if _streak_left > 0.0 else 0
				_streak_left = 0.9
				var steps := [0, 2, 4, 7, 9, 12, 14, 16]
				sfx.play("fish", pow(2.0, steps[mini(_streak, 7)] / 12.0) * 0.8, -8.0)
				for i in 2:
					sparks.throw(Vector3(e.x, e.y, z_of(e.s)), Vector3(randf_range(-2, 2), randf_range(1, 3.5), -Rules.speed_at(e.s) * 0.9), 0.4, 0.35)
			"whisker":
				sfx.play("whisker", 1.0, -5.0)
				fx.rush(0.6, 0.75)
				ui.pop_text("Whisker! +%d" % Sim.WHISKER_POINTS)
			"stumble":
				sfx.play("stumble")
				sfx.play("meow", 1.2, -4.0)
				shake(0.3)
				fx.rush(0.9, 0.62)
				fx.sweat_from(cat.position + Vector3(0, 1.1, -0.4), -Rules.speed_at(sim.runner.s) * 0.95)
				ui.pop_text(vet.CLOSE, true)
			"scare":
				sfx.play("scare")
				shake(0.2)
				fx.rush(0.9, 0.62)
				fx.sweat_from(cat.position + Vector3(0, 1.1, -0.4), -Rules.speed_at(sim.runner.s) * 0.95)
				ui.pop_text("Cucumber!", true)
				_kick(e.obstacle)
			"caught":
				_begin_caught(e)
	sim.events.clear()


func _hints(s: float) -> void:
	if save.runs >= HINT_RUNS:
		return
	var touch := OS.has_feature("mobile") or OS.has_feature("web_android") or OS.has_feature("web_ios")
	var at := [26.0, 64.0, 89.0, 113.0]
	if _hint_step < at.size() and s > at[_hint_step]:
		ui.hint([
			"Swipe left or right to dodge" if touch else "Press Left or Right to dodge",
			"Swipe up to jump" if touch else "Press Up to jump",
			"Swipe down to slide" if touch else "Press Down to slide",
			""][_hint_step])
		_hint_step += 1


# ---------------------------------------------------------------- caught

func _begin_caught(e: Dictionary) -> void:
	state = State.CAUGHT
	_caught_time = 0.0
	_caught_from = cat.position
	if not vet.visible or _gap > 8.0:
		_gap = 9.0
		vet.position = Vector3(cat.position.x * 0.5, 0, cat.position.z + _gap)
		vet.visible = true
	vet.rotation.y = 0.0
	_vet_from = vet.position
	cat.mode = "dizzy"
	cat.fear = 0.6
	cat.show_stars(true)
	if e.how == "crash":
		sfx.play("crash")
	sfx.play("yowl", 1.0, -1.0)
	shake(0.6)
	fx.impact(0.10)
	fx.rush(1.0, 0.45)
	fx.speed = 0.0
	_freeze = 0.26
	_dust(cat.position + Vector3(0, 0.5, -0.3), 10)
	save.runs += 1
	_new_best = sim.score() > save.best
	if _new_best:
		save.best = sim.score()
	save.write()
	ui.hide_hud()


func _play_caught(dt: float) -> void:
	var before := _caught_time
	_caught_time += dt
	var t := _caught_time
	if t < 0.72:
		var u := 1.0 - pow(1.0 - minf(t / 0.35, 1.0), 2.0)
		var floor_y := Rules.ground_at(_caught_from.x, sim.runner.s, _caught_from.y, sim._near)
		cat.position = Vector3(_caught_from.x, lerpf(_caught_from.y, floor_y, u) + sin(u * PI) * 0.5, _caught_from.z + u * 1.3)
		vet.mode = "run"
		var goal := Vector3(cat.position.x + 0.5, floor_y, cat.position.z + 1.2)
		vet.position = _vet_from.lerp(goal, smoothstep(0.0, 0.66, t))
		aim(Vector3(cat.position.x * 0.8, 3.6 + floor_y, 5.6), Vector3(cat.position.x, 0.8 + floor_y, -1.0), 46.0, 5.0)
	elif before < 0.72:
		_stage_caught()
	elif before < 1.48 and t >= 1.48:
		state = State.OVER
		ui.show_over({
			"metres": int(sim.runner.s), "fish": sim.fish_count, "whiskers": sim.whiskers,
			"score": sim.score(), "best": save.best, "new_best": _new_best, "how": _how(),
		})
		if _new_best:
			sfx.play("record", 1.0, -4.0)


## White flash, then the photo: cone on the cat, proud vet behind.
func _stage_caught() -> void:
	ui.flash()
	fx.speed = 0.55
	fx.clear = 0.72
	fx.centre = Vector2(0.5, 0.30)
	var s := sim.runner.s
	for id: int in _views.keys():
		var o: Rules.Obstacle = _views[id].o
		if o.s1 > s - 9.0 and o.s0 - o.ramp < s + 8.0:
			_drop_view(id)
	for f in sim.track.fish:
		if absf(f.s - s) < 12.0:
			f.taken = true
	for f in _flying:
		_give(f.n)
	_flying.clear()
	cat.position = Vector3(_caught_from.x, 0.0, _caught_from.z + 1.3)
	cat.mode = "sad"
	cat.fear = 0.0
	cat.side_speed = 0.0
	cat.glance = Vector2(0, -0.6)
	cat.show_stars(false)
	cat.snap()
	cat.wear_cone(true)
	var side := -1.0 if cat.position.x > 1.0 else 1.0
	vet.position = cat.position + Vector3(side * 0.95, 0, 1.3)
	vet.rotation.y = side * 0.18
	vet.mode = "proud"
	vet.hold_cone(false)
	vet.visible = true
	vet.snap()
	_dust(cat.position + Vector3(0, 0.6, 0), 8)
	sfx.play("pop")
	sfx.play("fail", 1.0, -5.0)
	aim(Vector3(cat.position.x * 0.9 - side * 0.35, 1.45, -3.6), Vector3(cat.position.x + side * 0.32, -0.42, 0.3), 44.0, 3.0)
	cam_snap()


func _how() -> String:
	match sim.caught_by:
		Rules.Type.LOW:
			return "Boxes"
		Rules.Type.HIGH:
			return "Washing line"
		Rules.Type.BLOCK:
			return "Dumpster"
		Rules.Type.VAN:
			return "Parked van"
	return "Cucumber"


# ---------------------------------------------------------------- world objects

func _take(mesh: Mesh) -> MeshInstance3D:
	var spare: Array = _pool.get(mesh, [])
	var n: MeshInstance3D
	if spare.is_empty():
		n = MeshInstance3D.new()
		n.mesh = mesh
		world.add_child(n)
	else:
		n = spare.pop_back()
	n.rotation = Vector3.ZERO
	n.visible = true
	return n


func _give(n: MeshInstance3D) -> void:
	n.visible = false
	if not _pool.has(n.mesh):
		_pool[n.mesh] = []
	_pool[n.mesh].append(n)


func _refresh_world() -> void:
	var s := sim.runner.s
	for o in sim.track.obstacles:
		if o.id > _seen_id and not _views.has(o.id) and not o.gone and o.s0 - o.ramp < s + VIEW_AHEAD:
			_add_view(o)
	for id: int in _views.keys():
		if _views[id].o.s1 < s - 12.0:
			_drop_view(id)
	while _chunk_end < s + VIEW_AHEAD + 20.0:
		var mesh: Mesh
		if _chunk_last < 0:
			mesh = Models.first_chunk()
			_chunk_last = 0
		else:
			var k := randi_range(0, Models.CHUNK_KINDS - 2)
			if k >= _chunk_last:
				k += 1
			_chunk_last = k
			mesh = Models.chunk(k)
		var n := _take(mesh)
		n.position = Vector3(0, 0, z_of(_chunk_end))
		_chunk_end += Models.CHUNK
		_chunks.append({"n": n, "end": _chunk_end})
	while not _chunks.is_empty() and _chunks[0].end < s - 45.0:
		_give(_chunks.pop_front().n)


func _add_view(o: Rules.Obstacle) -> void:
	var nodes: Array[MeshInstance3D] = []
	var x := o.lane * Rules.LANE
	if o.type == Rules.Type.VAN:
		var count := roundi((o.s1 - o.s0) / 6.2)
		for i in count:
			var n := _take(Models.obstacle(o.type, o.variant + i * 3))
			n.position = Vector3(x, 0, z_of(o.s0 + i * 6.2))
			nodes.append(n)
		if o.ramp > 0.0:
			var n := _take(Models.ramp())
			n.position = Vector3(x, 0, z_of(o.s0))
			nodes.append(n)
	else:
		var n := _take(Models.obstacle(o.type, o.variant))
		n.position = Vector3(x, 0, z_of((o.s0 + o.s1) * 0.5))
		if o.type == Rules.Type.CUCUMBER:
			n.rotation.y = (o.variant % 7 - 3) * 0.16
		nodes.append(n)
	_views[o.id] = {"o": o, "nodes": nodes}


func _drop_view(id: int) -> void:
	for n: MeshInstance3D in _views[id].nodes:
		_give(n)
	_views.erase(id)


## The scared cat sends the cucumber flying.
func _kick(o: Rules.Obstacle) -> void:
	if not _views.has(o.id):
		return
	var n: MeshInstance3D = _views[o.id].nodes[0]
	_views.erase(o.id)
	_flying.append({"n": n, "v": Vector3(randf_range(-3, 3), 8.0, -Rules.speed_at(sim.runner.s) * 1.25), "t": 0.0})


func _fly(dt: float) -> void:
	var i := 0
	while i < _flying.size():
		var f := _flying[i]
		f.t += dt
		f.v.y -= 20.0 * dt
		f.n.position += f.v * dt
		f.n.rotation += Vector3(9.0, 5.0, 7.0) * dt
		if f.t > 1.3:
			_give(f.n)
			_flying.remove_at(i)
		else:
			i += 1


func _place_fish() -> void:
	var mm := _fish.multimesh
	var i := 0
	var s := sim.runner.s
	for f in sim.track.fish:
		if f.taken or f.s < s - 6.0:
			continue
		if f.s > s + 110.0 or i >= FISH_MAX:
			break
		var turn := _clock * 3.2 + f.s * 0.35
		mm.set_instance_transform(i, Transform3D(Basis(Vector3.UP, turn) * Basis.from_scale(Vector3(1.45, 2.0, 2.0)), Vector3(f.x, f.y + sin(turn) * 0.05, z_of(f.s))))
		i += 1
	mm.visible_instance_count = i


func _dust(pos: Vector3, count: int) -> void:
	for i in count:
		puffs.throw(pos + Vector3(randf_range(-0.3, 0.3), 0, randf_range(-0.2, 0.2)), Vector3(randf_range(-1.6, 1.6), randf_range(0.2, 1.4), randf_range(-1.0, 1.0)), randf_range(0.4, 0.95), randf_range(0.35, 0.65))


## Drawn puffs behind the running feet. They fly along a little, so they stay in the picture.
func _run_dust(dt: float, v: float) -> void:
	_dust_in -= dt
	if _dust_in > 0.0:
		return
	_dust_in = 0.065
	if cat.position.y < 0.05 or sim.runner.grounded:
		puffs.throw(cat.position + Vector3(randf_range(-0.2, 0.2), 0.10, 0.45), Vector3(randf_range(-0.5, 0.5), 0.5, -v * 0.62), randf_range(0.30, 0.50), 0.36)
	if vet.visible and _since_land > 1.2:
		puffs.throw(vet.position + Vector3(randf_range(-0.25, 0.25), 0.12, 0.25), Vector3(randf_range(-0.6, 0.6), 0.6, -v * 0.62), randf_range(0.40, 0.65), 0.36)


func _make_shade() -> MeshInstance3D:
	var n := MeshInstance3D.new()
	var disc := CylinderMesh.new()
	disc.top_radius = 0.5
	disc.bottom_radius = 0.5
	disc.height = 0.001
	disc.rings = 0
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.albedo_color = Color(0.22, 0.14, 0.42, 0.45)
	disc.material = m
	n.mesh = disc
	n.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(n)
	return n


func _place_shades() -> void:
	var who: Array[Node3D] = [cat, vet]
	for i in 2:
		var p := who[i].position
		var inside := (state == State.TITLE or state == State.INTRO) and p.z > Models.WINDOW_Z + 0.3 and who[i].visible
		_shades[i].visible = inside
		if inside:
			var on_table := i == 0 and p.z > 9.3
			_shades[i].position = Vector3(p.x, 1.006 if on_table else 0.012, p.z + (0.06 if i == 0 else 0.0))
			_shades[i].scale = Vector3(0.62, 1, 0.95) if i == 0 else Vector3(0.9, 1, 0.7)


## Everything moves back by the same amount, so nobody can see it.
func _shift_world(by: float) -> void:
	_base += by
	for n: Node3D in world.get_children():
		n.position.z += by
	cat.position.z += by
	vet.position.z += by
	shards.shift(by)
	puffs.shift(by)
	sparks.shift(by)
	fx.sweat.shift(by)


# ---------------------------------------------------------------- camera

## The camera is placed relative to the cat along the alley.
func aim(offset: Vector3, look: Vector3, width: float, quick: float) -> void:
	_aim_off = offset
	_aim_look = look
	_aim_width = width
	_aim_quick = quick


func cam_snap() -> void:
	_cam_off = _aim_off
	_cam_look = _aim_look
	_cam_width = _aim_width


func shake(amount: float) -> void:
	_shake = maxf(_shake, amount)


func _move_camera(dt: float) -> void:
	var k := 1.0 - exp(-dt * _aim_quick)
	_cam_off = _cam_off.lerp(_aim_off, k)
	_cam_look = _cam_look.lerp(_aim_look, k)
	_cam_width = lerpf(_cam_width, _aim_width, k)
	_shake = maxf(0.0, _shake - dt * 1.4)
	var wobble := Vector3(sin(_clock * 61.0), sin(_clock * 53.0 + 1.0), 0.0) * _shake * _shake * 0.5
	var z := cat.position.z
	cam.position = Vector3(_cam_off.x, _cam_off.y, z + _cam_off.z) + wobble
	cam.look_at(Vector3(_cam_look.x, _cam_look.y, z + _cam_look.z) + wobble * 0.5)
	var size := get_viewport().get_visible_rect().size
	# Wide windows keep the portrait framing and just show more at the sides.
	var aspect := minf(size.x / size.y, 9.0 / 16.0)
	cam.fov = clampf(rad_to_deg(2.0 * atan(tan(deg_to_rad(_cam_width) * 0.5) / aspect)), 20.0, 105.0)
