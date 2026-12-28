extends SceneTree
## Proves that random tracks can be survived without a single stumble.
## Usage: godot --headless --path . --script tests/fairness.gd -- <first_seed> <count> <metres> <decision_ticks>

const Rules = preload("res://scripts/rules.gd")
const Track = preload("res://scripts/track.gd")
const Planner = preload("res://tests/planner.gd")


func _init() -> void:
	var a := OS.get_cmdline_user_args()
	var first := int(a[0]) if a.size() > 0 else 1
	var count := int(a[1]) if a.size() > 1 else 10
	var metres := float(a[2]) if a.size() > 2 else 6000.0
	var ticks := int(a[3]) if a.size() > 3 else 12
	var began := Time.get_ticks_msec()
	var bad := 0
	var fish := 0
	var obstacles := 0
	for sd in range(first, first + count):
		var track := Track.new(sd)
		track.ensure(metres + 60.0)
		fish += track.fish.size()
		obstacles += track.obstacles.size()
		var planner := Planner.new()
		planner.load_track(track.obstacles)
		var path := planner.search(Rules.Runner.new(), metres, ticks)
		if path == [-1]:
			bad += 1
			print("  IMPOSSIBLE seed %d, stuck near %.0f m after %d tries" % [sd, planner.furthest, planner.explored])
	var km := count * metres / 1000.0
	print("%s seeds %d-%d, %.0f m each, one decision per %.2f s: %d impossible. Per km: %.0f obstacles, %.0f fish. %.1f s" % [
		"PASS" if bad == 0 else "FAIL", first, first + count - 1, metres, ticks * Rules.TICK, bad, obstacles / km, fish / km, (Time.get_ticks_msec() - began) / 1000.0])
	quit(1 if bad else 0)
