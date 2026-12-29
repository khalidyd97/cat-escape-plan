extends "res://tests/bot.gd"
## Measures how fast the game draws. Run it alone, without --fixed-fps.
## Usage: godot --path . --disable-vsync --resolution 540x960 --script tests/speed.gd


func _init() -> void:
	await open_game("speed", 7)
	game.sfx.enabled = false
	game.cool.on = false
	Engine.max_fps = 0
	game.start_run(false)
	while game.state != game.State.RUN or game._control_in > 0.0:
		await process_frame
	# Skip ahead without drawing, then measure a busy part at real speed.
	bot = false
	await fast_to(400.0)
	var stop_at: float = game.sim.time + 8.0
	var times: Array[float] = []
	var last := Time.get_ticks_usec()
	var calls := 0
	var next := 0.0
	while game.sim.time < stop_at:
		if game.sim.caught:
			break
		if game._control_in <= 0.0 and game.sim.time >= next:
			next = game.sim.time + 0.1
			_think()
			last = Time.get_ticks_usec()   # do not count the automatic player
		await process_frame
		var now := Time.get_ticks_usec()
		times.append((now - last) / 1000.0)
		last = now
		calls = maxi(calls, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
	times.sort()
	var total := 0.0
	for t in times:
		total += t
	print("size %s: average %.1f ms (%.0f per second), slowest 1%% %.1f ms, worst %.1f ms, up to %d draw calls, %d frames, %.0f m" % [
		root.size, total / times.size(), 1000.0 * times.size() / total, times[int(times.size() * 0.99)], times[-1], calls, times.size(), game.sim.runner.s])
	close_game()
	quit()
