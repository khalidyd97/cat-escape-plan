extends "res://tests/bot.gd"
## Plays the real game and takes pictures at chosen moments.
## Usage: godot --path . --fixed-fps 60 --disable-vsync --position 4000,4000 --resolution 540x960 --script tests/shots.gd -- <out_dir> <set>

var out := ""


func _init() -> void:
	var a := OS.get_cmdline_user_args()
	out = a[0]
	_go(a[1])


func snap(name: String) -> void:
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out + "/" + name + ".png")


func until_intro(t: float) -> void:
	while game.state == game.State.INTRO and game.intro.time < t:
		await tick()


func _go(which: String) -> void:
	await open_game("shots_" + which, 7)
	game.sfx.enabled = false
	await wait(0.6)
	match which:
		"intro":
			await snap("i0_title")
			game.start_run(true)
			for t: float in [0.6, 1.05, 1.4, 1.85, 2.25, 2.42, 2.5, 2.75, 3.2]:
				await until_intro(t)
				await snap("i_%.2f" % t)
			await wait(0.25)
			await snap("i_landed")
			for i in 5:
				await wait(0.22)
				await snap("i_run%d" % i)
		"run":
			game.start_run(false)
			for s: float in [40.0, 80.0, 105.0, 180.0, 260.0, 340.0, 420.0, 520.0, 640.0]:
				await until_s(s)
				await snap("r_%d" % int(s))
		"slide":
			game.start_run(false)
			await wait(1.7)
			await fast_to(60.0)
			bot = false
			var rr: Rules.Runner = game.sim.runner
			for o: Rules.Obstacle in game.sim.track.obstacles:
				o.gone = true
			for id: int in game._views.keys():
				game._drop_view(id)
			game.sim.track._add(Rules.Type.HIGH, rr.lane, rr.s + 11.0)
			game.sim._near_until = -1.0
			await wait(0.3)
			await snap("s_0")
			rr.slide = Rules.SLIDE_TIME
			for k in 9:
				await wait(0.08)
				await snap("s_%d" % (k + 1))
		"extra":
			game.start_run(false)
			await wait(1.7)
			await fast_to(300.0)
			bot = false
			var T := Rules.Type
			var ramp: Rules.Obstacle = null
			while ramp == null:
				for o: Rules.Obstacle in game.sim.track.obstacles:
					if o.type == T.VAN and o.ramp > 0.0 and o.s0 > game.sim.runner.s + 30.0:
						ramp = o
						break
				if ramp == null:
					game.sim.runner.s += 60.0
					game.sim._near_until = -1.0
					await tick()
			var r: Rules.Runner = game.sim.runner
			r.s = ramp.s0 - 13.0
			r.lane = ramp.lane
			r.x = ramp.lane * Rules.LANE
			r.y = 0.0
			game.sim._near_until = -1.0
			await wait(0.4)
			await snap("x_1ramp")
			await wait(0.65)
			await snap("x_2roof")
			for o: Rules.Obstacle in game.sim.track.obstacles:
				o.gone = true
			for id: int in game._views.keys():
				game._drop_view(id)
			await wait(1.0)
			game.sim.track._add(T.CUCUMBER, r.lane, r.s + 16.0)
			game.sim._near_until = -1.0
			await wait(0.5)
			await snap("x_3cucumber")
			while game.sim.stumble_left <= 0.0:
				await tick()
			await wait(0.35)
			await snap("x_4scared")
			await wait(0.6)
			await snap("x_5close")
		"wide", "tall":
			await snap("w_%s_1title" % which)
			game.start_run(false)
			await wait(1.7)
			await fast_to(180.0)
			await wait(0.5)
			await snap("w_%s_2run" % which)
			bot = false
			while not game.sim.caught:
				await tick()
			await wait(3.0)
			await snap("w_%s_3over" % which)
		"over":
			game.start_run(false)
			await until_s(30.0)
			bot = false
			while not game.sim.caught:
				await tick()
			await snap("o_0impact")
			await wait(0.4)
			await snap("o_1")
			await wait(0.4)
			await snap("o_2")
			await wait(0.6)
			await snap("o_25photo")
			await wait(1.4)
			await snap("o_3")
			game.start_run(false)
			await wait(1.4)
			game.set_paused(true)
			await wait(0.2)
			OS.low_processor_usage_mode = false   # a paused game draws nothing new, and snap waits for a picture
			await snap("o_4_pause")
	print("shots done: ", which, " s=", snappedf(game.sim.runner.s, 0.1), " caught=", game.sim.caught)
	close_game()
	quit()
