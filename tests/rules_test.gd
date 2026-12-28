extends SceneTree
## Checks the movement rules one by one.
## Usage: godot --headless --path . --script tests/rules_test.gd

const Rules = preload("res://scripts/rules.gd")
const Track = preload("res://scripts/track.gd")
const Sim = preload("res://scripts/sim.gd")
const Planner = preload("res://tests/planner.gd")
const T = Rules.Type
const A = Rules.Action

var failed := 0
var passed := 0


func check(name: String, ok: bool, note := "") -> void:
	if ok:
		passed += 1
	else:
		failed += 1
		print("  FAIL: %s %s" % [name, note])


## An empty track with only the obstacles we add.
func lab() -> Track:
	var t := Track.new(1)
	t.obstacles.clear()
	t.fish.clear()
	return t


## Runs for `metres`, doing actions at given distances. Returns [hit, runner].
func drive(t: Track, plan: Dictionary, metres := 60.0, start: Rules.Runner = null) -> Array:
	var r := start if start else Rules.Runner.new()
	var todo := plan.duplicate()
	while r.s < metres:
		for at: float in todo.keys():
			if r.s >= at:
				Rules.act(r, todo[at])
				todo.erase(at)
		var h := Rules.step(r, t.obstacles, Rules.TICK)
		if h != Rules.Hit.NONE:
			return [h, r]
	return [Rules.Hit.NONE, r]


func _init() -> void:
	var t := lab()
	t._add(T.LOW, 0, 30.0)
	check("low obstacle stops a runner", drive(t, {})[0] == Rules.Hit.CRASH)
	check("jump clears low", drive(t, {26.0: A.JUMP})[0] == Rules.Hit.NONE)
	check("slide does not clear low", drive(t, {28.0: A.SLIDE})[0] == Rules.Hit.CRASH)
	check("lane change avoids low", drive(t, {20.0: A.LEFT})[0] == Rules.Hit.NONE)

	t = lab()
	t._add(T.HIGH, 0, 30.0)
	check("high obstacle stops a runner", drive(t, {})[0] == Rules.Hit.CRASH)
	check("slide clears high", drive(t, {28.0: A.SLIDE})[0] == Rules.Hit.NONE)
	check("jump does not clear high", drive(t, {26.0: A.JUMP})[0] == Rules.Hit.CRASH)

	t = lab()
	t._add(T.BLOCK, 0, 30.0)
	check("jump does not clear a dumpster", drive(t, {25.7: A.JUMP})[0] == Rules.Hit.CRASH)

	t = lab()
	var van := t._add(T.VAN, 0, 30.0, 18.6)
	check("van front stops a runner", drive(t, {})[0] == Rules.Hit.CRASH)
	var best := false
	for i in 40:
		best = best or drive(t, {20.0 + i * 0.25: A.JUMP}, 40.0)[0] == Rules.Hit.NONE
	check("nobody can jump onto a van without a ramp", not best)
	var res := drive(t, {5.0: A.LEFT, 36.0: A.RIGHT}, 60.0)
	check("side of van is a bump", res[0] == Rules.Hit.SIDE)
	check("bump returns to the old lane", (res[1] as Rules.Runner).lane == -1)
	van.ramp = Rules.RAMP_LEN
	res = drive(t, {}, 40.0)
	check("ramp leads to the roof", res[0] == Rules.Hit.NONE and is_equal_approx(res[1].y, Rules.VAN_TOP), str(res[1].y))
	res = drive(t, {}, 60.0)
	check("runner lands after the van", res[0] == Rules.Hit.NONE and res[1].grounded and res[1].y == 0.0)
	t._add(T.VAN, 1, 30.0, 18.6)
	res = drive(t, {36.0: A.RIGHT}, 44.0)
	check("roof to roof", res[0] == Rules.Hit.NONE and is_equal_approx(res[1].y, Rules.VAN_TOP) and res[1].lane == 1)

	t = lab()
	t._add(T.CUCUMBER, 0, 30.0)
	check("cucumber scares", drive(t, {})[0] == Rules.Hit.SCARE)
	check("jump clears cucumber", drive(t, {27.0: A.JUMP})[0] == Rules.Hit.NONE)

	# Jump shape
	var r := Rules.Runner.new()
	Rules.act(r, A.JUMP)
	var top := 0.0
	var air := 0.0
	while not r.grounded:
		Rules.step(r, [] as Array[Rules.Obstacle], Rules.TICK)
		top = maxf(top, r.y)
		air += Rules.TICK
	check("jump height about 2.0 m", absf(top - 2.0) < 0.1, str(top))
	check("jump time about 0.62 s", absf(air - 0.62) < 0.03, str(air))

	# Buffered jump and fast drop
	r = Rules.Runner.new()
	Rules.act(r, A.JUMP)
	var pressed := false
	var bounced := false
	for i in 140:
		if not pressed and r.vy < 0.0 and r.y < 1.0:
			Rules.act(r, A.JUMP)
			pressed = true
		Rules.step(r, [] as Array[Rules.Obstacle], Rules.TICK)
		bounced = bounced or (pressed and r.vy > 5.0)
	check("early jump press still counts", bounced)
	r = Rules.Runner.new()
	Rules.act(r, A.JUMP)
	for i in 30:
		Rules.step(r, [] as Array[Rules.Obstacle], Rules.TICK)
	Rules.act(r, A.SLIDE)
	for i in 14:
		Rules.step(r, [] as Array[Rules.Obstacle], Rules.TICK)
	check("fast drop lands in a slide", r.grounded and r.slide > 0.0)

	# Two scares in five seconds means caught, one does not
	for spacing: float in [25.0, 130.0]:
		var sim := Sim.new(1)
		sim.track.obstacles.clear()
		sim.track.head = 1.0e9
		sim.track._add(T.CUCUMBER, 0, 30.0)
		sim.track._add(T.CUCUMBER, 0, 30.0 + spacing)
		while not sim.caught and sim.runner.s < 200.0:
			sim.step()
		check("two scares %.0f m apart" % spacing, sim.caught == (spacing < 60.0))

	# The planner must notice an impossible track
	t = lab()
	for lane in range(-1, 2):
		t._add(T.BLOCK, lane, 40.0)
	var p := Planner.new()
	p.load_track(t.obstacles)
	check("planner spots an impossible wall", p.search(Rules.Runner.new(), 80.0, 12) == [-1])

	# Track promises
	for sd in range(1, 41):
		t = Track.new(sd)
		t.ensure(4000.0)
		var first := 1.0e9
		for o in t.obstacles:
			first = minf(first, o.s0 - o.ramp)
		check("nothing before 60 m, seed %d" % sd, first > 60.0, str(first))
	check("row time at start", is_equal_approx(Track.row_time(0.0), 0.95))
	check("row time never below 0.62", Track.row_time(1.0e6) >= 0.6199)

	print("%s rules: %d passed, %d failed" % ["PASS" if failed == 0 else "FAIL", passed, failed])
	quit(1 if failed else 0)
