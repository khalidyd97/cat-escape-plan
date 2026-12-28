extends "res://tests/bot.gd"
## Plays the real game from start to finish and checks what happens.
## Usage: godot --headless --fixed-fps 60 --path . --script tests/flow.gd -- <menus|long> [seed] [metres]

var failed := 0
var passed := 0


func check(name: String, ok: bool, note := "") -> void:
	if ok:
		passed += 1
	else:
		failed += 1
		print("  FAIL: %s %s" % [name, note])


func _init() -> void:
	var a := OS.get_cmdline_user_args()
	if a.size() > 0 and a[0] == "long":
		_long(int(a[1]), float(a[2]))
	else:
		_menus()


func finish(name: String) -> void:
	close_game()
	print("%s %s: %d passed, %d failed" % ["PASS" if failed == 0 else "FAIL", name, passed, failed])
	quit(1 if failed else 0)


func _menus() -> void:
	var S := 0
	await open_game("menus", 7)
	bot = false
	S = game.State.TITLE
	check("opens on the start screen", game.state == S)
	check("cat sits on the table", game.cat.position.is_equal_approx(Vector3(0, 1, 10)))
	await wait(0.3)
	check("start button has focus", root.gui_get_focus_owner() != null and root.gui_get_focus_owner().name == "Start")
	check("Shino is the chaser at first", game.vet.NAME == "Shino" and "Shino" in game.ui._chaser_button.text)
	game.ui.chaser_pressed.emit()
	await wait(0.1)
	var file := ConfigFile.new()
	check("the button calls Dr. Cone", game.vet.NAME == "Dr. Cone" and game.vet.visible and "Dr. Cone" in game.ui._chaser_button.text)
	check("the choice is in the file", file.load(game.save.path) == OK and file.get_value("game", "chaser") == "vet")
	check("he stands where she stood", game.vet.position.distance_to(game.intro.VET_SPOT) < 0.01)
	game.ui.chaser_pressed.emit()
	await wait(0.1)
	check("and back to Shino", game.vet.NAME == "Shino" and game.save.chaser == "shino")
	key(KEY_ENTER)
	await wait(0.1)
	check("Enter starts the break-out", game.state == game.State.INTRO)
	var frames := 0
	while game.state == game.State.INTRO and frames < 600:
		await tick()
		frames += 1
	check("full scene lands after about 3.4 s", absf(frames / 60.0 + 0.1 - 3.4) < 0.15, str(frames / 60.0))
	check("score starts at landing", game.sim.runner.s < 1.0)
	game.act(Rules.Action.LEFT)
	check("no control right after landing", game.sim.runner.lane == 0)
	await wait(1.7)
	check("control at about 5 s", game._control_in <= 0.0)
	check("vet is out and chasing", game.vet.visible and game.vet.position.z > game.cat.position.z)

	key(KEY_LEFT)
	await wait(0.05)
	check("Left key", game.sim.runner.lane == -1)
	swipe(Vector2(60, 5))
	await wait(0.05)
	check("swipe right", game.sim.runner.lane == 0)
	swipe(Vector2(4, -60))
	await wait(0.05)
	check("swipe up jumps", not game.sim.runner.grounded)
	swipe(Vector2(4, 60))
	await wait(0.12)
	check("swipe down drops and slides", game.sim.runner.grounded and game.sim.runner.slide > 0.0)
	swipe(Vector2(10, 0))
	await wait(0.05)
	check("tiny finger move does nothing", game.sim.runner.lane == 0)

	key(KEY_P)
	await wait(0.05)
	var s: float = game.sim.runner.s
	check("P pauses", game.paused)
	await wait(0.5)
	check("nothing moves while paused", game.sim.runner.s == s)
	key(KEY_P)
	await wait(0.1)
	check("P continues", not game.paused and game.sim.runner.s > s)

	while not game.sim.caught:
		await tick()
	check("dumpster stops the cat", game.sim.caught_by == Rules.Type.BLOCK and game.sim.runner.s < 63.0)
	await wait(2.6)
	check("result screen", game.state == game.State.OVER and game.ui._over.visible)
	check("cat wears the cone", game.cat._cone.visible)
	check("best score saved", game.save.best == game.sim.score() and game.save.best > 50, str(game.save.best))
	var f := ConfigFile.new()
	check("best score is in the file", f.load(game.save.path) == OK and f.get_value("game", "best") == game.save.best)

	key(KEY_ENTER)
	frames = 0
	await wait(0.05)
	check("Enter runs again", game.state == game.State.INTRO)
	check("cone is off again", not game.cat._cone.visible)
	while game.state == game.State.INTRO and frames < 600:
		await tick()
		frames += 1
	check("short scene lands in about 0.7 s", frames / 60.0 < 0.8, str(frames / 60.0))
	await wait(0.85)
	check("control about 1.5 s after Run again", game._control_in <= 0.0)

	game.go_home()
	await wait(0.4)
	check("back to the clinic", game.state == game.State.TITLE and game.ui._title.visible)
	game.start_run(true)
	await wait(0.5)
	key(KEY_X)
	await wait(0.45)
	check("any key skips to the landing", game.state == game.State.RUN)
	for i in 6:
		game.start_run(false)
		await wait(0.35)
	check("quick restarts leave one room", game.get_children().filter(func(n: Node) -> bool: return n.name.begins_with("Room")).size() <= 1)
	await finish("menus")


func _long(sd: int, metres: float) -> void:
	await open_game("long_%d" % sd, sd)
	game.sfx.enabled = false
	game.start_run(false)
	await until_s(minf(600.0, metres * 0.3))
	var nodes := get_node_count()
	await until_s(metres)
	var s: float = game.sim.runner.s
	check("automatic player survives %.0f m" % metres, not game.sim.caught, "caught at %.0f m by %d, %s" % [s, game.sim.caught_by, game.sim.runner.lane])
	check("old objects are reused", get_node_count() < nodes + 120, "%d -> %d" % [nodes, get_node_count()])
	check("room is gone", game.room == null)
	check("world numbers stay small", absf(game.cat.position.z) < 2100.0, str(game.cat.position.z))
	check("fish were collected", game.sim.fish_count > metres * 0.03, str(game.sim.fish_count))
	check("cat and camera together", game.cam.position.z - game.cat.position.z < 9.0)
	print("  seed %d: %.0f m, %d fish, %d whiskers, score %d, nodes %d" % [sd, s, game.sim.fish_count, game.sim.whiskers, game.sim.score(), get_node_count()])
	await finish("long run")
