extends RefCounted
## Every shape in the world, painted in the anime look. The shapes are in assets/models, the paint in assets/art
## (made by tools/paint.py). Meshes are made once and then shared.

const Rules = preload("res://scripts/rules.gd")
const Look = preload("res://scripts/look.gd")

const CHUNK := 24.0          # length of one street piece
const CHUNK_KINDS := 6
const WALL_X := 5.2          # house fronts
const WINDOW_Z := 5.0        # the clinic window is 5 m behind the landing spot
const DOOR_S := 14.0         # the back door Dr. Cone uses

const COOL := Color(0.56, 0.46, 0.74)
const SHADE := Color(0.68, 0.57, 0.86)   # the shady side of the street
const VAN := Color(0.62, 0.58, 0.86)

static var _meshes := {}
static var _paints := {}
static var _scenes := {}


## Makes everything before the first run, so nothing stutters later.
static func warm_up() -> void:
	first_chunk()
	for i in CHUNK_KINDS:
		chunk(i)
	for t: int in [Rules.Type.LOW, Rules.Type.HIGH, Rules.Type.BLOCK, Rules.Type.VAN, Rules.Type.CUCUMBER]:
		for i in kinds(t):
			obstacle(t, i)
	ramp()
	fish()
	shard()


static func kinds(type: int) -> int:
	return 1 if type == Rules.Type.CUCUMBER else (4 if type == Rules.Type.VAN else 3)


static func obstacle(type: int, variant: int) -> Mesh:
	var k := variant % kinds(type)
	match type:
		Rules.Type.LOW:
			return _mesh("cans%d" % k)
		Rules.Type.HIGH:
			return _mesh("wash0", k)
		Rules.Type.BLOCK:
			return _mesh("bin%d" % k)
		Rules.Type.VAN:
			return _mesh("van", k)
	return _mesh("cucumber")


static func ramp() -> Mesh:
	return _mesh("ramp")


static func fish() -> Mesh:
	return _mesh("fish")


static func shard() -> Mesh:
	return _mesh("shard")


static func chunk(kind: int) -> Mesh:
	return _mesh("chunk_%d" % kind)


static func first_chunk() -> Mesh:
	return _mesh("first")


static func puff() -> Mesh:
	return _square("dust")


## A square that a shader draws on: dust, sweat, surprise marks.
static func _square(shader: String) -> Mesh:
	var q := QuadMesh.new()
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/%s.gdshader" % shader)
	q.material = m
	return q


## A finished mesh with painted materials instead of photo ones. `k` picks the colours.
static func _mesh(file: String, k := 0) -> Mesh:
	var key := "%s/%d" % [file, k]
	if _meshes.has(key):
		return _meshes[key]
	if ResourceLoader.exists("res://assets/models/street/%s.res" % file):
		var s: ArrayMesh = load("res://assets/models/street/%s.res" % file)   # made by tools/build_street.gd
		for i in s.get_surface_count():
			s.surface_set_material(i, paint(s.surface_get_name(i)))
		_meshes[key] = s
		return s
	var n := _scene(file)
	var from: Mesh = (n as MeshInstance3D if n is MeshInstance3D else n.find_children("*", "MeshInstance3D", true, false)[0]).mesh
	var m: Mesh = from.duplicate()
	n.free()
	for i in range(m.get_surface_count() - 1, -1, -1):
		var name := from.surface_get_material(i).resource_name
		if name == "prop_contact":
			(m as ArrayMesh).surface_remove(i)   # the soft ground shadow of the realistic look
		else:
			m.surface_set_material(i, paint(name, k))
	_meshes[key] = m
	return m


static func _scene(file: String) -> Node3D:
	if not _scenes.has(file):
		_scenes[file] = load("res://assets/models/%s.glb" % file)
	return _scenes[file].instantiate()


## The paint for a material name in the model files.
static func paint(name: String, k := 0) -> Material:
	var key := "%s/%d" % [name, k]
	if not _paints.has(key):
		_paints[key] = _mix(name, k)
	return _paints[key]


static func _mix(name: String, k: int) -> Material:
	match name:
		"prop_van_side": return Look.cel("van_side%d" % k, 3.0, {"shade": VAN})
		"prop_van_rear": return Look.cel("van_rear%d" % k, 3.0, {"shade": VAN})
		"prop_van_parts": return Look.cel("van_parts", 2.0, {"shade": VAN})
		"prop_wash0": return Look.cel("wash%d" % k, 3.0, {"shade": Color(0.70, 0.58, 0.84)})
		"prop_fish": return Look.cel("fish", 2.6, {"shade": Color(0.98, 0.80, 0.62), "actor": 1.0, "shine": 1.0, "haze": 0.3})
		"prop_cucumber": return Look.cel("cucumber", 3.0, {"shade": Color(0.55, 0.60, 0.70), "shine": 0.8})
		"prop_glass": return Look.cel("", 1.8, {"tint": Color(0.72, 0.93, 1.0), "shade": Color(0.75, 0.75, 1.0), "shine": 1.0, "actor": 1.0})
		"prop_glass_edge": return Look.cel("", 0.0, {"tint": Color.WHITE, "shade": Color.WHITE})
		"room_glass", "room_window":
			var g := ShaderMaterial.new()
			g.shader = load("res://shaders/glass.gdshader")
			return g
		# the street
		"st_kit": return Look.cel("street", 0.0, {"shade": SHADE, "glow_paint": load("res://assets/art/street_glow.png"), "glow": 0.55})
		"st_ink":
			var ink := ShaderMaterial.new()
			ink.shader = Look.INK
			ink.set_shader_parameter("width", 2.4)
			return ink
		"st_props": return Look.cel("props", 1.6, {"shade": SHADE})
		"st_road": return _plain(Color(0.60, 0.59, 0.70))
		"st_patch": return _plain(Color(0.55, 0.54, 0.66))
		"st_seam": return _plain(Color(0.46, 0.44, 0.57))
		"st_line": return _plain(Color(0.98, 0.95, 0.88))
		"st_kerb": return _plain(Color(0.95, 0.90, 0.92))
		"st_pave": return _plain(Color(0.84, 0.78, 0.84))
		"st_rope": return Look.cel("", 0.0, {"tint": Color(0.22, 0.17, 0.28), "shade": SHADE, "thin": Vector4(-1, -1, 2, 2)})
		"st_bulb": return Look.cel("", 1.4, {"tint": Color(1.0, 0.86, 0.45), "shade": Color(1.25, 1.2, 1.1), "haze": 0.4})
	if name.begins_with("prop_"):
		return Look.cel(name.trim_prefix("prop_"), 3.0, {"shade": COOL})
	return Look.cel(name, 0.0, {"shade": COOL})


static func _plain(tint: Color) -> Material:
	return Look.cel("", 0.0, {"tint": tint, "shade": SHADE})


# ---------------------------------------------------------------- the clinic room

## Room node with its walls, furniture and the parts that move: "Glass" and the things on the "Tray".
## Local places: the window wall is at z = 0, the room goes back to z = 10.
static func room() -> Node3D:
	var root := Node3D.new()
	root.name = "Room"
	root.position.z = WINDOW_Z
	for part: String in ["room_shell", "room_things"]:
		var n := _scene(part)
		root.add_child(n)
		for m in _all_meshes(n):
			m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			for i in m.mesh.get_surface_count():
				m.set_surface_override_material(i, _room_paint(m.mesh.surface_get_material(i).resource_name, part))
	var glass := MeshInstance3D.new()
	glass.name = "Glass"
	var pane := QuadMesh.new()
	pane.size = Vector2(4.0, 2.49)
	pane.material = paint("room_window")
	glass.mesh = pane
	glass.position = Vector3(0, 2.225, 0.15)
	root.add_child(glass)
	var tray := Node3D.new()
	tray.name = "Tray"
	tray.position = Vector3(0, 0.98, 2.85)
	root.add_child(tray)
	var all := _scene("room_tray")
	for n: Node3D in all.get_children():
		all.remove_child(n)
		n.owner = null
		tray.add_child(n)
		for m in _all_meshes(n):
			for i in m.mesh.get_surface_count():
				m.set_surface_override_material(i, _tray_paint(m.mesh.surface_get_material(i).resource_name))
	all.free()
	return root


static func _all_meshes(n: Node) -> Array:
	return ([n] if n is MeshInstance3D else []) + n.find_children("*", "MeshInstance3D", true, false)


static func _tray_paint(name: String) -> Material:
	if not _paints.has("tray" + name):
		_paints["tray" + name] = Look.cel(name, 2.0, {"actor": 1.0, "shade": Color(0.66, 0.60, 0.90)})
	return _paints["tray" + name]


static func _room_paint(name: String, part: String) -> Material:
	if name == "room_glass":
		return paint(name)
	var key := part + name
	if _paints.has(key):
		return _paints[key]
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/room.gdshader")
	m.set_shader_parameter("tone", load("res://assets/art/%s_tone.png" % part))
	match name:
		"room_mint": m.set_shader_parameter("paint", load("res://assets/art/mint.png"))
		"room_fabric":
			m.set_shader_parameter("tint", Color(0.36, 0.78, 0.84))
			m.set_shader_parameter("glow", 0.65)
		"room_glow":
			m.set_shader_parameter("paint", load("res://assets/art/room_print.png"))
			m.set_shader_parameter("glow", 1.0)
			m.set_shader_parameter("tint", Color(1.15, 1.12, 1.05))
		_: m.set_shader_parameter("paint", load("res://assets/art/%s.png" % name))
	_paints[key] = m
	return m
