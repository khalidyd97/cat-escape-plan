extends SceneTree
## Takes pictures of the models so they can be checked by eye.
## Usage: godot --path . --position 4000,4000 --resolution 1100x800 --script tests/gallery.gd -- <out_dir> <set>

const Rules = preload("res://scripts/rules.gd")
const Models = preload("res://scripts/models.gd")
const Player = preload("res://scripts/player.gd")
const Chaser = preload("res://scripts/chaser.gd")
const Stage = preload("res://scripts/stage.gd")

var out := ""


func _init() -> void:
	var a := OS.get_cmdline_user_args()
	out = a[0]
	_go(a[1])


func _shot(name: String) -> void:
	for i in 3:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out + "/" + name + ".png")


func _go(which: String) -> void:
	await process_frame
	var w := Node3D.new()
	root.add_child(w)
	Stage.build(w)
	var cam := Camera3D.new()
	w.add_child(cam)
	cam.fov = 45
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(60, 60)
	ground.mesh = pm
	if which == "cat" or which == "vet" or which == "things":
		w.add_child(ground)
	match which:
		"cat":
			var modes := ["run", "run", "up", "down", "slide", "leap", "sit", "sad", "dizzy", "crouch"]
			for i in modes.size():
				var c := Player.new()
				w.add_child(c)
				c.position = Vector3((i % 5) * 1.9 - 3.8, 0, 2.4 if i >= 5 else 0.0)
				c.mode = modes[i]
				c.fear = 1.0 if modes[i] == "leap" else 0.0
				for k in 4 if i == 0 else 13:
					c.animate(0.03)
				if modes[i] == "sad":
					c.wear_cone(true)
			for i in 40:
				await process_frame
			cam.look_at_from_position(Vector3(0, 4.2, -7.5), Vector3(0, 0.6, 1.2))
			await _shot("cat_front")
			cam.look_at_from_position(Vector3(-2.0, 3.4, 9.5), Vector3(0, 0.5, 1.0))
			await _shot("cat_back")
		"vet":
			var modes := ["busy", "show", "lunge", "run", "proud"]
			for i in modes.size():
				var c := Chaser.new()
				w.add_child(c)
				c.position = Vector3(i * 2.0 - 4.0, 0, 0)
				c.mode = modes[i]
				c.hold_cone(modes[i] != "proud" and modes[i] != "busy")
				for k in 30:
					c.animate(0.03)
			cam.look_at_from_position(Vector3(-1.5, 2.6, -9.0), Vector3(0, 1.0, 0))
			await _shot("vet")
		"things":
			var x := -7.0
			for t: int in [Rules.Type.LOW, Rules.Type.HIGH, Rules.Type.BLOCK, Rules.Type.CUCUMBER]:
				for v in Models.kinds(t):
					var m := MeshInstance3D.new()
					m.mesh = Models.obstacle(t, v)
					w.add_child(m)
					m.position = Vector3(x, 0, 0)
					x += 2.3 if t != Rules.Type.LOW else 2.2
			for v in 4:
				var m := MeshInstance3D.new()
				m.mesh = Models.obstacle(Rules.Type.VAN, v)
				w.add_child(m)
				m.position = Vector3(v * 3.4 - 3.0, 0, -6)
			var r := MeshInstance3D.new()
			r.mesh = Models.ramp()
			w.add_child(r)
			r.position = Vector3(-3.0, 0, -6)
			for i in 5:
				var f := MeshInstance3D.new()
				f.mesh = Models.fish()
				w.add_child(f)
				f.position = Vector3(-6.5 + i, 0.8, 2.5)
				f.rotation.y = i * 0.6
			cam.look_at_from_position(Vector3(1.5, 6.0, 14.0), Vector3(1.5, 0.8, -1.0))
			await _shot("things")
		"alley":
			for i in 6:
				var m := MeshInstance3D.new()
				m.mesh = Models.first_chunk() if i == 0 else Models.chunk(i - 1)
				w.add_child(m)
				m.position.z = 5.0 - i * Models.CHUNK
			cam.fov = 70
			cam.look_at_from_position(Vector3(0, 4.3, 4.0), Vector3(0, 1.6, -9))
			await _shot("alley1")
			cam.look_at_from_position(Vector3(0, 4.3, -40.0), Vector3(0, 1.6, -53))
			await _shot("alley2")
		"room":
			w.add_child(Models.room())
			var c := Player.new()
			w.add_child(c)
			c.position = Vector3(0, 1.0, 10)
			var v := Chaser.new()
			w.add_child(v)
			v.position = Vector3(0.9, 0, 12.3)
			v.mode = "show"
			for k in 30:
				c.animate(0.03)
				v.animate(0.03)
			cam.fov = 70
			cam.look_at_from_position(Vector3(0.4, 1.9, 6.6), Vector3(0, 1.8, 10))
			await _shot("room_in")
			cam.look_at_from_position(Vector3(0, 3.0, -6), Vector3(0, 2, 5))
			await _shot("room_out")
	quit()
