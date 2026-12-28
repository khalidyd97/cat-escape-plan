extends SceneTree
## Builds the street from the KayKit City Builder Bits (art_source/kaykit) and saves it in assets/models/street.
## Usage: godot --headless --path . --script tools/build_street.gd
## Every surface carries the name of its paint, see _mix() in scripts/models.gd.

const K := 5.0             # one unit of the kit is five metres here
const WALL := 5.2          # house fronts
const LEN := 24.0
const CURB := 0.16
const FROM := "res://art_source/kaykit/"
const TO := "res://assets/models/street/"
const WIDE := {"A": 1.2, "B": 1.6, "C": 1.2, "D": 1.6, "E": 2.0, "F": 2.0, "G": 2.0, "H": 2.0}
const ROWS := [
	["EBA", "FCD"], ["CGD", "BHA"], ["BAF", "ABE"], ["HCB", "DFC"], ["DEC", "CGB"], ["ADG", "EAD"]]
const ITEMS := ["bench", "firehydrant", "bush", "trash_A", "boxes", "dumpster", "bush", "bench"]
# places in the colour picture: column, row
const MINT := Vector2(3, 3)
const LIT := Vector2(4, 3)
const GREEN := Vector2(5, 3)
const WHITE := Vector2(6, 3)
const DARK := Vector2(7, 3)

var _pieces := {}
var _kit: SurfaceTool
var _flat := {}
var _rng := RandomNumberGenerator.new()


func _init() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(TO))
	for k in ROWS.size():
		_street(k, ROWS[k][0], ROWS[k][1])
	_street(-1, "DAF", "ABE")
	for k in 3:
		_begin()
		_put("box_A", Vector3(-0.42, 0, 0), 0.1 * (k - 1), Vector3(4.1, 4.7, 3.4))
		_put("box_B" if k else "box_A", Vector3(0.44, 0, 0), -0.12 * k, Vector3(4.6, 4.9, 4.2))
		_save("cans%d" % k)
		_begin()
		_put("dumpster", Vector3.ZERO, 0.0, Vector3(3.35, 5.0, 4.1))
		_put("box_A", Vector3(-0.3 + 0.3 * k, 1.5, 0), 0.3 * k, Vector3.ONE * 5.0)
		_save("bin%d" % k)
	quit()


# ---------------------------------------------------------------- one piece of street

## `k` = -1 is the piece outside the clinic: the clinic stands on the right, its back door 19 m in.
func _street(k: int, left: String, right: String) -> void:
	_begin()
	_rng.seed = 40 + k
	_floor("st_road", -3.75, 3.75, 0, -LEN, 0.0)
	for x: float in [-1.1, 1.1]:
		for i in 6:
			_floor("st_line", x - 0.06, x + 0.06, -i * 4.0 - 0.8, -i * 4.0 - 2.6, 0.012)
	if k == 1 or k == 4:          # a zebra crossing
		for i in 8:
			_floor("st_line", -3.3 + i * 0.86, -3.3 + i * 0.86 + 0.5, -10.7, -13.3, 0.014)
	else:
		_manhole(Vector3((_rng.randi() % 3 - 1) * 2.2 + 0.3, 0.012, -4.0 - _rng.randf() * 14.0))
	for s: float in [-1.0, 1.0]:
		var x0 := minf(s * 4.0, s * 5.9)
		var x1 := maxf(s * 4.0, s * 5.9)
		_floor("st_pave", x0, x1, 0, -LEN, CURB)
		_floor("st_kerb", minf(s * 3.75, s * 4.0), maxf(s * 3.75, s * 4.0), 0, -LEN, CURB + 0.01)
		_floor("st_line", minf(s * 3.55, s * 3.65), maxf(s * 3.55, s * 3.65), 0, -LEN, 0.012)
		var e := s * 3.75
		var za := 0.0 if s > 0 else -LEN
		var zb := -LEN - za
		_quad("st_kerb", Vector3(e, CURB + 0.01, za), Vector3(e, CURB + 0.01, zb), Vector3(e, 0, zb), Vector3(e, 0, za))
		for i in 12:
			_floor("st_seam", x0, x1, -i * 2.0, -i * 2.0 - 0.05, CURB + 0.005)
		var clinic := k < 0 and s > 0
		var z := 0.0
		for b in (right if s > 0 else left):
			var w: float = WIDE[b] * K
			_put("building_%s_withoutBase" % b, Vector3(s * (WALL + 0.65 * K), CURB - 0.1 * K, z - w * 0.5), -s * PI / 2, Vector3.ONE * K, clinic and b == "E")
			z -= w
		for i in 4:
			var f: String = ITEMS[_rng.randi() % ITEMS.size()]
			var zz := -2.5 - i * 6.0 - _rng.randf() * 2.0
			if clinic and zz < -15.5 and zz > -22.5:
				continue
			if f == "boxes":
				_put("box_A", Vector3(s * 4.72, CURB, zz), -s * PI / 2, Vector3.ONE * 4.2)
				_put("box_B", Vector3(s * 4.7, CURB, zz - 0.85), 0.5, Vector3.ONE * 4.2)
			else:
				_put(f, Vector3(s * (4.62 if f == "dumpster" else 4.72), CURB, zz), -s * PI / 2, Vector3.ONE * (3.4 if f in ["bench", "dumpster"] else 4.2))
		_put("trafficlight_A" if s > 0 and k in [1, 4] else "streetlight", Vector3(s * 4.05, CURB, -9.5 if s > 0 else -16.0), 0.0 if s > 0 else PI, Vector3.ONE * 5.2)
		if clinic:
			_clinic()
			continue
		var sz := -5.0 - _rng.randf() * 12.0
		var a := minf(s * 5.15, s * 4.05)
		var b2 := maxf(s * 5.15, s * 4.05)
		_quad("st_props", Vector3(a, 5.6, sz), Vector3(b2, 5.6, sz), Vector3(b2, 4.15, sz), Vector3(a, 4.15, sz),
			Rect2(0.876, 0.003, 0.122, 0.162) if s > 0 else Rect2(0.752, 0.003, 0.121, 0.150))
		_box(Vector3((a + b2) * 0.5 + s * 0.1, 5.68, sz), Vector3(1.35, 0.06, 0.06), DARK)
	if k in [0, 3]:
		_fire_escape(-1.0, -5.0 if k == 0 else -13.0)
	if k in [2, 5]:
		_fire_escape(1.0, -9.0 if k == 2 else -5.0)
	if k >= 0 and k % 2 == 0:
		_washing(-9.0 - k)
	else:
		_bulbs(-4.0, 6.6)
		_bulbs(-16.0, 7.2)
	_save("first" if k < 0 else "chunk_%d" % k)


func _clinic() -> void:
	# the open back door
	var z := -19.0
	_box(Vector3(5.02, CURB + 1.15, z), Vector3(0.10, 2.3, 1.35), DARK)
	for s: float in [-1.0, 1.0]:
		_box(Vector3(4.98, CURB + 1.2, z + s * 0.75), Vector3(0.2, 2.4, 0.16), WHITE)
	_box(Vector3(4.98, CURB + 2.45, z), Vector3(0.2, 0.18, 1.7), WHITE)
	_box(Vector3(4.55, CURB + 1.12, z - 0.72), Vector3(0.95, 2.2, 0.07), GREEN)
	# signs with the green cross, seen from the window
	for at: float in [-14.9, -23.0]:
		_box(Vector3(4.5, 5.1, at), Vector3(1.3, 1.5, 0.16), WHITE)
		_box(Vector3(4.5, 5.1, at), Vector3(0.95, 0.30, 0.22), GREEN)
		_box(Vector3(4.5, 5.1, at), Vector3(0.30, 0.95, 0.22), GREEN)
		_box(Vector3(4.6, 5.9, at), Vector3(1.4, 0.07, 0.07), DARK)


func _fire_escape(s: float, z: float) -> void:
	for f in 2:
		var y := 3.75 + f * 3.5
		var x := s * 4.65
		_box(Vector3(x, y, z), Vector3(1.0, 0.08, 3.4), DARK)
		for h: float in [0.5, 0.95]:
			_box(Vector3(s * 4.17, y + h, z), Vector3(0.05, 0.05, 3.4), DARK)
			for e: float in [-1.7, 1.7]:
				_box(Vector3(x, y + h, z + e), Vector3(1.0, 0.05, 0.05), DARK)
		for i in 6:
			_box(Vector3(s * 4.17, y + 0.48, z - 1.7 + i * 0.68), Vector3(0.05, 0.95, 0.05), DARK)
	for i in 9:                    # the steps between the two floors, and their rail
		_box(Vector3(s * 4.75, 4.1 + i * 0.36, z + 1.3 - i * 0.3), Vector3(0.6, 0.05, 0.22), DARK)
	_box(Vector3(s * 4.42, 5.75, z + 0.1), Vector3(0.05, 0.05, 3.9), DARK, Basis(Vector3.RIGHT, 0.876))


func _washing(z: float) -> void:
	_rope(z, 7.6, 0.022)
	for i in range(1, 16, 2):
		var a := -WALL + i * 0.65
		var ya := 7.6 + 0.022 * a * a
		var h := 0.8 + _rng.randf() * 0.7
		var cell := Vector2(_rng.randi() % 4, _rng.randi() % 2)
		_quad("st_props", Vector3(a - 0.2, ya, z), Vector3(a + 0.75, ya, z), Vector3(a + 0.71, ya - h, z), Vector3(a - 0.16, ya - h, z),
			Rect2(cell.x / 32.0 + 0.004, 0.875 + cell.y / 16.0 + 0.004, 0.023, 0.054))


func _bulbs(z: float, y: float) -> void:
	_rope(z, y, 0.03)
	for i in 7:
		var x := -4.5 + i * 1.5
		var at := Vector3(x, y + 0.03 * x * x, z)
		_box(at + Vector3.DOWN * 0.08, Vector3(0.09, 0.12, 0.09), DARK)
		var ball := SphereMesh.new()
		ball.radius = 0.12
		ball.height = 0.28
		ball.radial_segments = 8
		ball.rings = 4
		_tool("st_bulb").append_from(ball, 0, Transform3D(Basis(), at + Vector3.DOWN * 0.26))


## A round cable, so its shadow is a clean line.
func _rope(z: float, y: float, bend: float) -> void:
	var st := _tool("st_rope")
	for i in 16:
		var a := -WALL + i * 0.65
		var b := a + 0.65
		var pa := Vector3(a, y + bend * a * a, z)
		var pb := Vector3(b, y + bend * b * b, z)
		for q in 4:
			var n0 := Vector3(0, cos(q * PI / 2), sin(q * PI / 2))
			var n1 := Vector3(0, cos((q + 1) * PI / 2), sin((q + 1) * PI / 2))
			for c: Array in [[pa, n0], [pb, n1], [pb, n0], [pa, n0], [pa, n1], [pb, n1]]:
				st.set_normal(c[1])
				st.set_uv(Vector2(0.5, 0.5))
				st.add_vertex(c[0] + c[1] * 0.022)


func _manhole(at: Vector3) -> void:
	for ring: Array in [["st_seam", 0.42, 0.0], ["st_patch", 0.34, 0.003]]:
		for i in 14:
			var a := i * TAU / 14
			var b := (i + 1) * TAU / 14
			var c: Vector3 = at + Vector3.UP * float(ring[2])
			_quad(ring[0], c, c, c + Vector3(cos(b), 0, sin(b)) * ring[1], c + Vector3(cos(a), 0, sin(a)) * ring[1], Rect2(0, 0, 1, 1), Vector3.UP)


# ---------------------------------------------------------------- building blocks

func _begin() -> void:
	_kit = SurfaceTool.new()
	_kit.begin(Mesh.PRIMITIVE_TRIANGLES)
	_flat = {}


func _tool(paint: String) -> SurfaceTool:
	if not _flat.has(paint):
		_flat[paint] = SurfaceTool.new()
		_flat[paint].begin(Mesh.PRIMITIVE_TRIANGLES)
	return _flat[paint]


func _quad(paint: String, a: Vector3, b: Vector3, c: Vector3, d: Vector3, uv := Rect2(0, 0, 1, 1), n := Vector3.ZERO) -> void:
	var st := _tool(paint)
	if n == Vector3.ZERO:
		n = (c - a).cross(b - a).normalized()
	var v := [a, b, c, d]
	var u := [uv.position, uv.position + Vector2(uv.size.x, 0), uv.end, uv.position + Vector2(0, uv.size.y)]
	for i: int in [0, 1, 2, 0, 2, 3]:
		st.set_normal(n)
		st.set_uv(u[i])
		st.add_vertex(v[i])


func _floor(paint: String, x0: float, x1: float, z0: float, z1: float, y: float) -> void:
	_quad(paint, Vector3(x0, y, z1), Vector3(x1, y, z1), Vector3(x1, y, z0), Vector3(x0, y, z0))


func _box(at: Vector3, size: Vector3, colour: Vector2, turn := Basis()) -> void:
	var b := BoxMesh.new()
	b.size = size
	var a := b.surface_get_arrays(0)
	var uv: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]
	for i in uv.size():
		uv[i] = Vector2((colour.x + 0.5) / 8.0, (colour.y + 0.3) / 4.0)
	a[Mesh.ARRAY_TEX_UV] = uv
	a[Mesh.ARRAY_TANGENT] = null
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	_kit.append_from(m, 0, Transform3D(turn, at))


func _put(file: String, at: Vector3, turn: float, size := Vector3.ONE * K, clinic := false) -> void:
	var m := _piece(file)
	if file.begins_with("building"):
		m = _windows(m, clinic)
	_kit.append_from(m, 0, Transform3D(Basis(Vector3.UP, turn) * Basis.from_scale(size), at))


func _piece(file: String) -> ArrayMesh:
	if not _pieces.has(file):
		var d := GLTFDocument.new()
		var st := GLTFState.new()
		if d.append_from_file(ProjectSettings.globalize_path(FROM + file + ".gltf"), st) != OK:
			push_error("missing " + file)
			quit(1)
		_pieces[file] = (st.get_meshes()[0] as GLTFMesh).mesh.get_mesh()
	return _pieces[file]


## Lights some of the windows, and paints the clinic mint.
func _windows(from: ArrayMesh, clinic: bool) -> ArrayMesh:
	var a := from.surface_get_arrays(0)
	var pos: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var uv: PackedVector2Array = a[Mesh.ARRAY_TEX_UV]
	var lit := {}
	for i in uv.size():
		var cell := Vector2i(int(uv[i].x * 7.999), int(uv[i].y * 3.999))
		if uv[i].y > 0.7505 and uv[i].x < 0.2505:
			var home := Vector2i(roundi(pos[i].x / 0.4), roundi(pos[i].y / 0.6))
			if not lit.has(home):
				lit[home] = _rng.randf() < 0.38
			if lit[home]:
				uv[i] = Vector2((LIT.x + 0.04 + uv[i].x * 4.0 * 0.92) / 8.0, clampf(uv[i].y, 0.76, 0.99))
		elif clinic and cell in [Vector2i(5, 0), Vector2i(3, 1)]:
			uv[i] = Vector2((MINT.x + 0.5) / 8.0, 0.76 + fmod(uv[i].y, 0.25) * 0.92)
		elif clinic and cell == Vector2i(6, 2):
			uv[i] = Vector2((GREEN.x + 0.5) / 8.0, 0.80)
	a[Mesh.ARRAY_TEX_UV] = uv
	var m := ArrayMesh.new()
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	return m


func _save(file: String) -> void:
	_kit.index()
	var m := _kit.commit()
	m.surface_set_name(0, "st_kit")
	_ink(m)
	for paint: String in _flat:
		_flat[paint].index()
		_flat[paint].commit(m)
		m.surface_set_name(m.get_surface_count() - 1, paint)
	var err := ResourceSaver.save(m, TO + file + ".res", ResourceSaver.FLAG_COMPRESS)
	print(file, " ", m.get_aabb(), " surfaces ", m.get_surface_count(), " ", error_string(err))


## The ink line: a second copy whose corners are closed, because its normals are averaged by place.
func _ink(m: ArrayMesh) -> void:
	var a := m.surface_get_arrays(0)
	var pos: PackedVector3Array = a[Mesh.ARRAY_VERTEX]
	var nor: PackedVector3Array = a[Mesh.ARRAY_NORMAL]
	var sum := {}
	for i in pos.size():
		var l: Array = sum.get_or_add(Vector3i((pos[i] * 500.0).round()), [])
		var seen := false
		for o: Vector3 in l:
			seen = seen or o.dot(nor[i]) > 0.98
		if not seen:
			l.append(nor[i])
	for i in pos.size():
		var t := Vector3.ZERO
		for o: Vector3 in sum[Vector3i((pos[i] * 500.0).round())]:
			t += o
		if t.length() > 0.05:
			nor[i] = t.normalized()
	a[Mesh.ARRAY_NORMAL] = nor
	a[Mesh.ARRAY_TEX_UV] = null
	a[Mesh.ARRAY_TANGENT] = null
	m.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, a)
	m.surface_set_name(m.get_surface_count() - 1, "st_ink")
