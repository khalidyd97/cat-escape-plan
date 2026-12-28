extends SceneTree
## Shared helper: starts the real game and can play it automatically.
## Run with --fixed-fps 60, so game time does not depend on the computer.

const Rules = preload("res://scripts/rules.gd")
const Planner = preload("res://tests/planner.gd")

var game: Node3D
var planner := Planner.new()
var bot := true
var frame := 0


func open_game(save_name: String, p_seed: int) -> void:
	await process_frame
	if DisplayServer.get_name() == "headless":
		root.size = Vector2i(540, 960)   # headless windows start at 64 x 64
	game = load("res://scenes/main.tscn").instantiate()
	game.save.path = "user://test_%s.cfg" % save_name
	DirAccess.remove_absolute(ProjectSettings.globalize_path(game.save.path))
	game.auto_pause = false
	game.next_seed = p_seed
	root.add_child(game)
	await process_frame


func close_game() -> void:
	DirAccess.remove_absolute(ProjectSettings.globalize_path(game.save.path))


## Next frame. The automatic player decides 10 times per second.
func tick() -> void:
	frame += 1
	if bot and frame % 6 == 0 and game.state == game.State.RUN and not game.paused and not game.sim.caught and game._control_in <= 0.0:
		_think()
	await process_frame


func _think() -> void:
	var r: Rules.Runner = game.sim.runner
	for pad: float in [0.7, 0.3, 0.0]:
		planner.load_track(game.sim.track.obstacles, pad)
		var path := planner.search(r, r.s + 38.0, 12, 2500)
		if path[0] >= 0:
			if path[0] > 0:
				game.act(path[0])
			return


func wait(seconds: float) -> void:
	for i in int(seconds * 60.0):
		await tick()


## Plays on without drawing, to reach a place quickly.
func fast_to(s: float) -> void:
	var n := 0
	while game.sim.runner.s < s and not game.sim.caught:
		if n % 12 == 0:
			_think()
		n += 1
		game.sim.step()
		game.sim.events.clear()
	await tick()


func until_s(s: float) -> void:
	while game.sim.runner.s < s and not game.sim.caught:
		await tick()


func key(code: Key) -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.keycode = code
		e.physical_keycode = code
		e.pressed = down
		Input.parse_input_event(e)


func swipe(by: Vector2) -> void:
	var from := Vector2(300, 600)
	var t := InputEventScreenTouch.new()
	t.position = from
	t.pressed = true
	Input.parse_input_event(t)
	var d := InputEventScreenDrag.new()
	d.position = from + by
	d.relative = by
	Input.parse_input_event(d)
	t = InputEventScreenTouch.new()
	t.position = from + by
	Input.parse_input_event(t)
