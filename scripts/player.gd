extends "res://scripts/cat_motion.gd"
## Biscuit, drawn as an anime kitten: round head, big shiny eyes, flat fur with ink lines.
## Shape: tools/build_kitten.py. Colours and face: shaders/kitten.gdshader.

const Look = preload("res://scripts/look.gd")
const SIZE := 1.2
const POSES := 18.0                       # drawings per second: each pose is held, like in hand-drawn anime

var _coat: ShaderMaterial
var _collar: MeshInstance3D
var _bell: MeshInstance3D
var _held := 1.0
var _old_y := 0.0
var _stretch := Vector3.ONE
var _pull := Vector3.ZERO
var _last_mode := ""
var _feel := {"shock": 0.0, "fierce": 0.2, "sad": 0.0, "open": 0.0}


func _ready() -> void:
	super()
	_coat = ShaderMaterial.new()
	_coat.shader = load("res://shaders/kitten.gdshader")
	_coat.next_pass = ShaderMaterial.new()
	(_coat.next_pass as ShaderMaterial).shader = Look.INK
	(_coat.next_pass as ShaderMaterial).set_shader_parameter("width", 3.0)
	_body.material_override = _coat
	_eye_mat = _coat                      # the face is drawn on the fur
	# whiskers
	var hairs := []
	for side: float in [-1.0, 1.0]:
		for i in 2:
			hairs.append([Vector3(side * 0.082, 0.533 - i * 0.018, -0.660), Vector3(side * 0.268, 0.552 - i * 0.050, -0.640), 0.0024, Vector3(0, 0.008, 0)])
	var w := _part("head", Look.spikes(hairs, 5), Color.WHITE, 0.0, Transform3D())
	w.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	# red collar with a gold bell
	var ring := TorusMesh.new()
	ring.inner_radius = 0.080
	ring.outer_radius = 0.108
	ring.rings = 28
	ring.ring_segments = 10
	_collar = _part("neck1", ring, Color(0.93, 0.10, 0.20), 2.4, Transform3D(_pitch(-0.95) * Basis.from_scale(Vector3(1, 1.25, 1)), Vector3(0, 0.460, -0.330)))
	var bell := SphereMesh.new()
	bell.radius = 0.030
	bell.height = 0.060
	bell.radial_segments = 16
	bell.rings = 8
	_bell = _part("bell", bell, Color(1.0, 0.80, 0.16), 2.4, Transform3D(Basis(), Vector3(0, 0.368, -0.385)))
	Look.clear_cone(_cone.get_child(0))
	scale = Vector3.ONE * SIZE


func _part(bone: String, mesh: Mesh, col: Color, ink: float, at: Transform3D) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.material_override = Look.cel("", ink, {"tint": col, "actor": 1.0, "shine": 1.0 if bone == "bell" else 0.0, "shade": Color(0.80, 0.60, 0.75)})
	_hang(bone, m, at)
	return m


## The cone has its own blue band, so the collar comes off.
func wear_cone(on: bool) -> void:
	super(on)
	_collar.visible = not on
	_bell.visible = not on


func snap() -> void:
	super()
	_held = 1.0
	_stretch = Vector3.ONE
	_pull = Vector3.ZERO
	_old_y = position.y
	_last_mode = mode


func animate(dt: float) -> void:
	_held += dt
	if _held >= 1.0 / POSES or mode != _posed_mode:
		super(minf(_held, 0.1))
		_held = 0.0
		var bushy := 1.0 + _fear_now * 0.7
		_skel.set_bone_pose_scale(_bone["tail2"], Vector3(bushy, 1.0, bushy))
	_squash(dt)
	_look_alive(dt)


## Stretched in a jump or a dodge, squashed on landing. The volume stays about the same.
func _squash(dt: float) -> void:
	var rise := (position.y - _old_y) / maxf(dt, 0.001)
	_old_y = position.y
	var want := Vector3.ONE
	match mode:
		"up": want = Vector3(0.88, 0.96 + clampf(rise, 0.0, 14.0) * 0.012, 1.26)
		"down": want = Vector3(0.94, 1.12, 1.02)
		"leap": want = Vector3(0.88, 0.94, 1.30)
		"slide": want = Vector3(1.04, 0.90, 1.24)
		"crouch": want = Vector3(1.10, 0.84, 0.94)
	var side := clampf(absf(side_speed) / 13.0, 0.0, 1.0)
	want *= Vector3(1.0 + side * 0.30, 1.0 - side * 0.10, 1.0 - side * 0.06)
	if mode != _last_mode:
		if _last_mode in ["up", "down", "leap"] and mode in ["run", "slide", "dizzy"]:
			_stretch = Vector3(1.24, 0.70, 1.08)
			_pull = Vector3.ZERO
		_last_mode = mode
	# A spring, so every change goes a little too far and comes back.
	var left := minf(dt, 0.05)
	while left > 0.0:
		var h := minf(left, 0.008)
		_pull += ((want - _stretch) * 700.0 - _pull * 30.0) * h
		_stretch += _pull * h
		left -= h
	scale = _stretch * SIZE


func _look_alive(dt: float) -> void:
	var sad := 1.0 if mode == "sad" else 0.0
	var shock := smoothstep(0.82, 0.98, fear) if mode != "dizzy" else 0.0
	var fierce := 0.75 if mode in ["run", "up", "down", "slide", "leap", "crouch"] else 0.15
	var goal := {"shock": shock, "fierce": fierce * (1.0 - shock) * (1.0 - sad), "sad": sad}
	for k: String in goal:
		_feel[k] = move_toward(_feel[k], goal[k], dt * 9.0)
		_eye_mat.set_shader_parameter(k, _feel[k])
	_eye_mat.set_shader_parameter("dizzy", 1.0 if mode == "dizzy" else 0.0)
	_eye_mat.set_shader_parameter("shut", sin(clampf(_blink / 0.16, 0.0, 1.0) * PI) if shock < 0.5 else 0.0)
	_eye_mat.set_shader_parameter("clock", _clock)
	_eye_mat.set_shader_parameter("gaze", glance)
	# a happy open mouth on the run, a wide one in a fright
	var mouth := maxf(shock, 0.55 if mode in ["run", "up", "down", "leap", "slide"] else (0.35 if mode == "dizzy" else 0.0))
	_feel.open = move_toward(_feel.open, mouth, dt * 7.0)
	_eye_mat.set_shader_parameter("open", _feel.open)
