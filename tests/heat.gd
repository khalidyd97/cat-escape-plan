extends "res://tests/bot.gd"
## Shows what each part of the picture costs the graphics chip, on one frozen moment of a run.
## The 3D picture has as many dots as an iPhone screen across (1179); the window is shorter, so it fits a desktop. Run it alone, without --fixed-fps.
## Usage: godot --path . --position 4000,4000 --disable-vsync --resolution 590x1040 --script tests/heat.gd [-- <folder for pictures>]

const PHONE := 1179.0
var env: Environment
var sun: DirectionalLight3D


func _init() -> void:
	await open_game("heat", 7)
	game.sfx.enabled = false
	game.cool.on = false
	game.start_run(false)
	while game.state != game.State.RUN or game._control_in > 0.0:
		await process_frame
	bot = false
	await fast_to(400.0)
	game._gap = 15.0
	for i in 30:
		await process_frame
	game.set_process(false)
	Engine.max_fps = 0
	sun = game.get_node("Sun")
	env = game.get_node("Sky").environment
	var rid := root.get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(rid, true)
	var tests := {
		"before": {},
		"800 dots wide": {"wide": 800.0},
		"+ one shadow map": {"wide": 800.0, "calm": true},
		"+ simpler far shapes": {"wide": 800.0, "calm": true, "lod": 3.0},
		"+ no glow (phone now)": {"wide": 800.0, "calm": true, "lod": 3.0, "glow": false},
	}
	var out := OS.get_cmdline_user_args()
	var sums := {}
	for turn in 3:
		for name: String in tests:
			_use(tests[name])
			for i in 8:
				await process_frame
			var gpu: Array[float] = []
			for i in 30:
				await process_frame
				gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(rid))
			gpu.sort()
			if turn == 0:
				var shapes := int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
				print("%-24s %d triangles" % [name, shapes])
				if out:
					root.get_texture().get_image().save_png("%s/%s.png" % [out[0], name.trim_prefix("+ ").replace(" ", "_")])
			sums[name] = sums.get(name, []) + [gpu[15]]
	for name: String in tests:
		var v: Array = sums[name]
		v.sort()
		print("%-24s %5.2f ms per picture  (%s)" % [name, v[1], ", ".join(v.map(func(x: float) -> String: return "%.2f" % x))])
	close_game()
	quit()


func _use(t: Dictionary) -> void:
	root.scaling_3d_scale = t.get("wide", PHONE) / root.size.x
	root.msaa_3d = t.get("msaa", Viewport.MSAA_4X)
	env.glow_enabled = t.get("glow", true)
	sun.shadow_enabled = t.get("shadow", true)
	root.mesh_lod_threshold = t.get("lod", 1.0)
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
	sun.directional_shadow_max_distance = 60.0
	if t.has("calm"):
		sun.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL
		sun.directional_shadow_max_distance = 45.0
