extends SceneTree
## Photographs Biscuit for the clinic posters, on a clear background. Then run tools/posters.py.
## Usage: godot --path . --position 4000,4000 --script tools/poster_cat.gd


func _init() -> void:
	_go()


func _go() -> void:
	await process_frame
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path("res://art_source/posters"))
	# [name, size, camera, target, height of the picture, look, mode, fierce]
	for v: Array in [["brave", Vector2i(1200, 1400), Vector3(-1.6, 0.95, -4.0), Vector3(0, 0.62, -0.1), 1.36, Vector2(0.10, 0.10), "sit", 0.42],
			["side", Vector2i(1800, 1260), Vector3(-5.0, 0.56, 0.02), Vector3(0, 0.56, 0.02), 1.26, Vector2(0.75, 0.0), "stand", 0.0],
			["lost", Vector2i(1200, 1130), Vector3(-3.0, 1.1, -3.4), Vector3(0, 0.55, 0.0), 1.36, Vector2(0.35, 0.0), "run", 0.5]]:
		var view := SubViewport.new()
		view.size = v[1]
		view.own_world_3d = true
		view.transparent_bg = true
		view.msaa_3d = Viewport.MSAA_4X
		view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
		root.add_child(view)
		var sun := DirectionalLight3D.new()
		view.add_child(sun)
		sun.rotation = Vector3(-0.8, 2.6, 0)
		var cat: Node3D = load("res://scripts/player.gd").new()
		view.add_child(cat)
		cat.mode = v[6]
		cat.look = v[5]
		cat._blink = 99.0
		for i in 40:
			cat.animate(0.03)
		cat._coat.set_shader_parameter("fierce", v[7])
		var cam := Camera3D.new()
		view.add_child(cam)
		cam.projection = Camera3D.PROJECTION_ORTHOGONAL
		cam.size = v[4]
		cam.look_at_from_position(v[2], v[3])
		for i in 6:
			await process_frame
		await RenderingServer.frame_post_draw
		view.get_texture().get_image().save_png("res://art_source/posters/%s.png" % v[0])
		view.queue_free()
	quit()
