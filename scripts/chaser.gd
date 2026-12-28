extends "res://scripts/vet_motion.gd"
## Dr. Cone, drawn as an anime mad scientist: wild hair, glaring round glasses, sharp white coat.

const Look = preload("res://scripts/look.gd")
const NAME := "Dr. Cone"
const CLOSE := "The vet is close!"
const WORN := 0.74
const VOICE := 1.0
const HEAD := 1.30

var _face_mat: ShaderMaterial


func _ready() -> void:
	super()
	var cloth := Look.cel("vet_body", 3.4, {"rim": 0.35, "actor": 1.0, "edge": 0.22, "shade": Color(0.60, 0.60, 0.90)})
	_face_mat = Look.cel("vet_head", 3.0, {"round_face": 0.8, "actor": 1.0, "shade": Color(0.80, 0.55, 0.66), "edge": 0.10})
	for m: MeshInstance3D in _sk.find_children("*", "MeshInstance3D", true, false):
		for i in m.mesh.get_surface_count():
			var mat: ShaderMaterial = cloth
			match m.mesh.surface_get_material(i).resource_name:
				"vet_head":
					mat = _face_mat
				"vet_mouth":
					mat = Look.cel("", 0.0, {"actor": 1.0, "tint": Color(1, 1, 1), "shade": Color(0.85, 0.85, 0.95)})
				"vet_eye":
					mat = Look.cel("", 0.0, {"tint": Color(1, 1, 1)})
				"vet_hand":
					mat = Look.cel("", 2.2, {"actor": 1.0, "tint": Color(1.0, 0.78, 0.65), "shade": Color(0.80, 0.55, 0.66)})
				"vet_steth":
					mat = Look.cel("", 1.6, {"tint": Color(0.25, 0.28, 0.45), "shine": 1.0})
				"vet_shoe":
					mat = Look.cel("", 3.0, {"tint": Color(0.16, 0.13, 0.24), "shine": 1.0})
			m.set_surface_override_material(i, mat)
	_sk.set_bone_pose_scale(_bone.Head, Vector3.ONE * HEAD)
	for h: String in ["L_Hand", "R_Hand", "L Hand", "R Hand"]:
		if _bone.has(h):
			_sk.set_bone_pose_scale(_bone[h], Vector3.ONE * 1.15)
	_wear(_hair(), Look.cel("", 3.0, {"actor": 1.0, "tint": Color(0.37, 0.31, 0.58), "rim": 0.0, "shade": Color(0.55, 0.45, 0.75)}))
	_glasses()
	Look.clear_cone(_cone.get_child(0))


func _wear(mesh: Mesh, mat: Material, at := Transform3D()) -> void:
	var hook := BoneAttachment3D.new()
	hook.bone_name = _sk.get_bone_name(_bone.Head)
	_sk.add_child(hook)
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.material_override = mat
	hook.add_child(m)
	m.transform = _sk.get_bone_global_rest(_bone.Head).affine_inverse() * at


## Bald on top, wild at the sides and back.
func _hair() -> ArrayMesh:
	var list := []
	var r := RandomNumberGenerator.new()
	r.seed = 6
	for i in 26:
		var a := lerpf(-2.25, 2.25, i / 25.0) + r.randf_range(-0.06, 0.06)   # 0 = back of the head
		for row in 2:
			var y := 1.700 + row * 0.034 + r.randf_range(-0.012, 0.012)
			var out := Vector3(sin(a), 0, cos(a))
			var from := Vector3(0, y, -0.030) + out * Vector3(0.062, 0, 0.074)
			var len := r.randf_range(0.065, 0.115) * (1.0 if row else 0.8)
			var to := from + (out + Vector3(0, r.randf_range(0.15, 0.95) if row else r.randf_range(-0.5, 0.2), 0.35)).normalized() * len
			list.append([from, to, 0.021, Vector3(0, -0.010, 0)])
	# three stubborn hairs on top
	for x: float in [-0.012, 0.0, 0.014]:
		list.append([Vector3(x, 1.795, -0.045), Vector3(x * 4.0, 1.875, -0.01), 0.005, Vector3(0, 0.01, -0.02)])
	return Look.spikes(list)


func _glasses() -> void:
	var glare := ShaderMaterial.new()
	glare.shader = Shader.new()
	glare.shader.code = "shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
void fragment() {
	float d = UV.x + UV.y * 0.6;
	ALBEDO = mix(vec3(0.80, 0.93, 1.0), vec3(1.0), step(0.55, d) - step(0.72, d) + step(0.80, d));
}"
	var frame := Look.cel("", 1.5, {"tint": Color(0.14, 0.10, 0.22), "shine": 1.0})
	for side: float in [-1.0, 1.0]:
		var face := Basis(Vector3.UP, -side * 0.16)
		var mid := Vector3(side * 0.035, 1.683, -0.137)
		var ring := TorusMesh.new()
		ring.inner_radius = 0.0275
		ring.outer_radius = 0.0325
		_wear(ring, frame, Transform3D(face * Basis(Vector3.RIGHT, PI / 2), mid))
		var pane := CylinderMesh.new()
		pane.top_radius = 0.029
		pane.bottom_radius = 0.029
		pane.height = 0.002
		_wear(pane, glare, Transform3D(face * Basis(Vector3.RIGHT, PI / 2), mid))
		var arm := BoxMesh.new()
		arm.size = Vector3(0.004, 0.005, 0.10)
		_wear(arm, frame, Transform3D(Basis(Vector3.UP, side * 0.10), Vector3(side * 0.071, 1.688, -0.082)))
	var bridge := BoxMesh.new()
	bridge.size = Vector3(0.016, 0.005, 0.005)
	_wear(bridge, frame, Transform3D(Basis(), Vector3(0, 1.688, -0.141)))


func animate(dt: float) -> void:
	super(dt)
	_face_mat.set_shader_parameter("head_at", _sk.get_bone_global_pose(_bone.Head) * Vector3(0, 0, 0))
