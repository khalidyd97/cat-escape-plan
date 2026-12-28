extends "res://scripts/vet_motion.gd"
## Shino, the clinic's helper: long dark hair, blue bow. She only wants to help Biscuit.
## The motion is made on Dr. Cone's skeleton, stretched to her size, and copied to her own bones every frame.
## Her hair and skirt swing on small springs. The model is a CC0 sample character of VRoid (tools/build_shino.py).

const Look = preload("res://scripts/look.gd")
const GIRL := "res://assets/models/shino.glb"
const NAME := "Shino"
const CLOSE := "Shino is close!"
const WORN := 0.66               # size of the cone on Biscuit
const VOICE := 1.55              # pitch of the shouts

## Which of his joints moves which of hers.
const SAME := {
	"Spine": "J_Bip_C_Hips", "Spine1": "J_Bip_C_Chest", "Spine2": "J_Bip_C_UpperChest", "Neck": "J_Bip_C_Neck", "Head": "J_Bip_C_Head",
	"L_Clavicle": "J_Bip_L_Shoulder", "L_UpperArm": "J_Bip_L_UpperArm", "L_Forearm": "J_Bip_L_LowerArm", "L_Hand": "J_Bip_L_Hand",
	"R_Clavicle": "J_Bip_R_Shoulder", "R_UpperArm": "J_Bip_R_UpperArm", "R_Forearm": "J_Bip_R_LowerArm", "R_Hand": "J_Bip_R_Hand",
	"L_Thigh": "J_Bip_L_UpperLeg", "L_Calf": "J_Bip_L_LowerLeg", "L_Foot": "J_Bip_L_Foot", "L_Toe0": "J_Bip_L_ToeBase",
	"R_Thigh": "J_Bip_R_UpperLeg", "R_Calf": "J_Bip_R_LowerLeg", "R_Foot": "J_Bip_R_Foot", "R_Toe0": "J_Bip_R_ToeBase",
}
const FINGERS := ["Thumb", "Index", "Middle", "Ring", "Little"]

## What she does differently.
const OWN := {
	"idle": {"face": {"smile": 0.6}},
	"busy": {"cone": [0.95, 0.3, 0.2], "face": {"smile": 0.4}},
	"show": {"cone": [1.06, 0.34, 0.25], "grip": 1.75, "lean": -0.02, "head": [0.0, 0.0], "face": {"happy_eyes": 1.0, "laugh": 1.0, "happy_brows": 1.0}},
	"lunge": {"cone": [0.86, 0.66, 0.0], "face": {"wide_eyes": 0.7, "high_brows": 1.0, "open": 0.8}},
	"run": {"cone": [0.80, 0.38, 0.35], "lean": -0.24, "head": [0.0, 0.0], "face": {"angry_brows": 0.8, "angry_eyes": 0.3, "open": 0.55}},
	"proud": {"lean": 0.04, "head": [0.02, 0.0], "hips_at": Vector3(0.200, 0.030, 0.030), "face": {"happy_eyes": 1.0, "laugh": 1.0, "happy_brows": 1.0}},
}

var _girl: Skeleton3D
var _her := {}                         # her bone name -> number
var _her_up: PackedInt32Array
var _her_at: Array[Vector3] = []       # resting places; all her bones rest without a turn
var _her_step: Array[Vector3] = []     # from the parent
var _her_now: Array[Transform3D] = []
var _from: PackedInt32Array            # his bone for each of hers, or -1
var _fit: Array[Quaternion] = []       # what turns her resting bone into his resting pose
var _now_at: Array[Transform3D] = []   # all of his bones, this frame
var _springs: Array[Dictionary] = []
var _gust := 0.0                      # how hard the wind blows, 0 to 1
var _poses := {}
var _shapes := {}                      # face name -> number


func _ready() -> void:
	for m: String in POSES:
		var p: Dictionary = POSES[m].duplicate()
		p.merge(OWN[m], true)
		_poses[m] = p
	_cone_size = 0.60
	_palm = Vector2(0.098, 0.026)
	super()
	Look.clear_cone(_cone.get_child(0))


func _pose() -> Dictionary:
	return _poses[mode]


# ---------------------------------------------------------------- two skeletons, one body

func _reshape() -> void:
	var model := (load(GIRL) as PackedScene).instantiate() as Node3D
	add_child(model)
	_girl = model.find_children("*", "Skeleton3D", true, false)[0]
	for b in _girl.get_bone_count():
		_her[_girl.get_bone_name(b)] = b
		_her_up.append(_girl.get_bone_parent(b))
		_her_at.append(_girl.get_bone_global_rest(b).origin)
		_her_step.append(_girl.get_bone_rest(b).origin)
		_her_now.append(Transform3D(Basis(), _her_at[b]))
		_from.append(-1)
		_fit.append(Quaternion.IDENTITY)
	# his joints move to the places of hers; arms and legs keep his directions
	var was := {}
	for b in _sk.get_bone_count():
		was[_sk.get_bone_name(b)] = _sk.get_bone_global_rest(b)
	var goal := {}
	for his: String in SAME:
		goal[his] = _her_at[_her[SAME[his]]]
	goal.erase("Spine")
	for h: String in ["L_", "R_"]:
		for limb: Array in [["UpperArm", "Forearm", "Hand"], ["Thigh", "Calf", "Foot", "Toe0"]]:
			for i in range(1, limb.size()):
				var a: String = h + limb[i - 1]
				var c: String = h + limb[i]
				var len: float = _her_at[_her[SAME[a]]].distance_to(_her_at[_her[SAME[c]]])
				goal[c] = goal[a] + (was[c].origin - was[a].origin).normalized() * len
		var palm: Vector3 = (goal[h + "Hand"] as Vector3) - was[h + "Hand"].origin
		for f in 5:
			for j: String in ["", "1", "2"]:
				var n := "%sFinger%d%s" % [h, f, j]
				goal[n] = was[n].origin + palm
	for b in _sk.get_bone_count():          # parents come first in the list
		var n := _sk.get_bone_name(b)
		var g: Transform3D = was[n]
		if goal.has(n):
			g.origin = goal[n]
		was[n] = g
		var up := _sk.get_bone_parent(b)
		_sk.set_bone_rest(b, g if up < 0 else (was[_sk.get_bone_name(up)] as Transform3D).affine_inverse() * g)


func _read_skeleton() -> void:
	super()
	for his: String in SAME:
		var b: int = _her[SAME[his]]
		_from[b] = _bone[his]
	for s in 2:
		var h := _side(s)
		var g := "J_Bip_%s" % h
		for limb: Array in [["UpperArm", "Forearm"], ["Forearm", "Hand"], ["Thigh", "Calf"], ["Calf", "Foot"]]:
			var b: int = _her[SAME[h + limb[0]]]
			_fit[b] = Quaternion((_her_at[_her[SAME[h + limb[1]]]] - _her_at[b]).normalized(), (_rest[_bone[h + limb[1]]].origin - _rest[_bone[h + limb[0]]].origin).normalized())
		# hands and fingers: the palms must look the same way too
		var dirs := _hand_dirs(s)
		var wrist := _her_at[_her[g + "Hand"]]
		var a := _her_at[_her[g + "Index1"]]
		var c := _her_at[_her[g + "Little1"]]
		var along := ((a + c) * 0.5 - wrist).normalized()
		var palm := along.cross((a - c).normalized()).normalized() * (-1.0 if s == 1 else 1.0)
		_fit[_her[g + "Hand"]] = _turn_between(along, palm, dirs[0], dirs[1])
		for f in 5:
			for j in 3:
				var b: int = _her[g + FINGERS[f] + str(j + 1)]
				var tip: int = _her[g + FINGERS[f] + (str(j + 2) if j < 2 else "3_end")]
				var hb: int = _bone["%sFinger%d%s" % [h, f, "" if j == 0 else str(j)]]
				var way := _rest[_bone["%sFinger%d%s" % [h, f, str(mini(j + 1, 2))]]].origin - _rest[_bone["%sFinger%d%s" % [h, f, "" if j == 0 else "1"]]].origin
				_from[b] = hb
				_fit[b] = _turn_between(_her_at[tip] - _her_at[b], palm, way, dirs[1])


func _dress(model: Node) -> void:
	for old: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		old.get_parent().remove_child(old)
		old.free()
	var shader := load("res://shaders/shino.gdshader") as Shader
	for m: MeshInstance3D in _girl.find_children("*", "MeshInstance3D", true, false):
		m.custom_aabb = AABB(Vector3(-1.2, -0.4, -1.4), Vector3(2.4, 2.8, 2.8))
		for i in m.mesh.get_surface_count():
			var n := m.mesh.surface_get_material(i).resource_name
			var mat := ShaderMaterial.new()
			mat.shader = shader
			mat.set_shader_parameter("paint", load("res://assets/art/%s.png" % ("shino_face" if n == "shino_lines" else n)))
			mat.set_shader_parameter("head_at", _her_at[_her["J_Bip_C_Head"]] + Vector3(0, 0.07, 0.0))
			match n:
				"shino_lines":
					mat.set_shader_parameter("cut", 0.35)
				"shino_body":
					mat.set_shader_parameter("rim", 0.5)
					mat.set_shader_parameter("bright", 1.32)
				"shino_hair":
					mat.set_shader_parameter("rim", 0.6)
					mat.set_shader_parameter("shine", 1.0)
					mat.set_shader_parameter("bright", 1.15)
			if n != "shino_lines":
				var ink := ShaderMaterial.new()
				ink.shader = Look.INK
				ink.set_shader_parameter("width", 2.4)
				mat.next_pass = ink
			m.set_surface_override_material(i, mat)
		if m.get_blend_shape_count() > 0:
			_head = m
			for i in m.get_blend_shape_count():
				_shapes[String(m.mesh.get_blend_shape_name(i))] = i


func animate(dt: float) -> void:
	var fresh := _fresh or _now == ""
	super(dt)
	_copy()
	_swing(dt, fresh)
	for b in _girl.get_bone_count():
		var up := _her_up[b]
		if _from[b] >= 0 or up < 0:
			_girl.set_bone_pose_rotation(b, _her_now[b].basis.get_rotation_quaternion() if up < 0 else (_her_now[up].basis.inverse() * _her_now[b].basis).get_rotation_quaternion())


## From his bones to hers: the same turn away from rest, on her own lengths.
func _copy() -> void:
	_now_at.resize(_up.size())
	for b in _body_bones:
		var t := Transform3D(Basis(_q[b]), _hip if _up[b] < 0 else _rest_p[b])
		_now_at[b] = t if _up[b] < 0 else _now_at[_up[b]] * t
	for b in _her_at.size():
		var up := _her_up[b]
		var t := Transform3D(Basis(), _her_at[b]) if up < 0 else _her_now[up] * Transform3D(Basis(), _her_step[b])
		var h := _from[b]
		if h >= 0:
			t.basis = _now_at[h].basis * _rest[h].basis.inverse() * Basis(_fit[b])
			if h == _bone.Spine:
				t.origin = _now_at[h] * (_rest[h].affine_inverse() * _her_at[b])
				_girl.set_bone_pose_position(b, _her_now[up].affine_inverse() * t.origin)
		_her_now[b] = t


# ---------------------------------------------------------------- hair and skirt

const STEP := 1.0 / 120.0

## Every strand is a chain of points. Each point is pulled softly to its place in the hairstyle, or towards the wind.
## "blow": how far the wind may turn it (1 = all the way), "quick": how fast it follows, "most": how far it may ever be off.
func _setup_coat() -> void:
	var a := 0
	while _her.has("hair_%d_0" % a):
		var list := PackedInt32Array()
		while _her.has("hair_%d_%d" % [a, list.size()]):
			list.append(_her["hair_%d_%d" % [a, list.size()]])
		var front := _her_at[list[0]].z < -0.02
		_add_spring(list, 0.10 if front else 0.80, 16.0 if front else 10.0, 0.25 if front else 0.45)
		a += 1
	for h: String in ["L", "R"]:
		for part: String in ["Back", "Front", "Side"]:
			_add_spring(PackedInt32Array([_her["J_Sec_%s_Skirt%s" % [h, part]]]), 0.12 if part == "Front" else 0.34, 14.0, 0.3)


func _add_spring(list: PackedInt32Array, blow: float, quick: float, most: float) -> void:
	var ends := PackedVector3Array()     # the end of each bone, from its start, at rest
	var at := PackedVector3Array()
	var still := PackedVector3Array()
	for i in list.size():
		var b := list[i]
		var end := Vector3.ZERO
		if i + 1 < list.size():
			end = _her_step[list[i + 1]]
		elif _her.has(String(_girl.get_bone_name(b)) + "_end"):
			end = _her_step[_her[String(_girl.get_bone_name(b)) + "_end"]]
		else:
			end = _her_step[b]
		ends.append(end)
		at.append(_her_at[b] + end)
		still.append(Vector3.ZERO)
	# hair that hangs in front of the shoulders stays in front, the rest stays behind
	var behind := 1.0 if at[at.size() - 1].z > _her_at[_her["J_Bip_C_UpperChest"]].z else -1.0
	_springs.append({"bones": list, "ends": ends, "at": at, "speed": still, "blow": blow, "quick": quick, "most": most, "behind": behind})


func _swing_coat(_dt: float) -> void:
	_fresh = false


## Moves a point out of head, neck and back: only backwards or forwards, never sideways, so no strand can flip over.
static func _outside(p: Vector3, balls: Array, behind: float) -> Vector3:
	for ball: Array in balls:
		var c: Vector3 = ball[0]
		var r: float = ball[1]
		var room := r * r - (p.x - c.x) * (p.x - c.x) - (p.y - c.y) * (p.y - c.y)
		if room > 0.0:
			var edge := c.z + behind * sqrt(room)
			p.z = maxf(p.z, edge) if behind > 0.0 else minf(p.z, edge)
	return p


func _swing(dt: float, fresh: bool) -> void:
	var turned := angle_difference(_yaw, rotation.y)
	_yaw = rotation.y
	var loose := Basis(Vector3.UP, -clampf(turned, -0.3, 0.3) * 0.5)
	var want := 0.0
	match mode:
		"run": want = clampf(0.72 + (speed - 14.0) * 0.012, 0.72, 0.95)
		"lunge": want = 0.5
	_gust = want if fresh else lerpf(_gust, want, 1.0 - exp(-dt * 5.0))
	dt = clampf(dt, 0.0001, 0.05)
	var steps := ceili(dt / STEP)
	var h := dt / steps                      # small steps: the same movement at every frame rate
	var head := _her_now[_her["J_Bip_C_Head"]]
	var chest := _her_now[_her["J_Bip_C_UpperChest"]]
	var low := _her_now[_her["J_Bip_C_Chest"]]
	var balls := [[head * Vector3(0, 0.085, -0.010), 0.100], [head * Vector3(0, -0.03, 0.012), 0.055], [chest * Vector3(0.055, 0.04, 0.012), 0.092],
		[chest * Vector3(-0.055, 0.04, 0.012), 0.092], [low * Vector3(0, 0.05, 0.006), 0.118]]
	for n in _springs.size():
		var s := _springs[n]
		var list: PackedInt32Array = s.bones
		var ends: PackedVector3Array = s.ends
		var at: PackedVector3Array = s.at
		var moving: PackedVector3Array = s.speed
		var hair := n < _springs.size() - 6
		var shape := _her_now[_her_up[list[0]]].basis     # the strand at rest, turned with the head: bends do not add up
		var tilt := shape.get_rotation_quaternion()
		var upright := Quaternion(Vector3.UP, shape.get_euler().y)
		var weight := (0.9 if float(s.blow) > 0.5 else 0.35) if hair else 0.0
		var pull: float = s.quick * s.quick
		var calm := exp(-1.7 * float(s.quick) * h)
		var most: float = s.most
		var place := _her_at[list[0]].x * 9.0             # neighbours sway together, as one head of hair
		for step in steps:
			for i in list.size():
				var b := list[i]
				var up := _her_now[_her_up[b]]
				var from := up * _her_step[b]
				var len := ends[i].length()
				# where this piece should point: its place in the hairstyle, turned into the wind towards the tip
				# (it hangs down by its weight when she tilts her head)
				var way := (tilt.slerp(upright, weight * sqrt((i + 1.0) / list.size())) * ends[i]).normalized()
				var sway := sin(_clock * 7.5 - i * 0.7 + place)
				var air := Vector3(0.10 * sin(_clock * 4.3 - i * 0.5 + place), -0.42 + 0.13 * sway, 1.0).normalized()
				way = way.lerp(air, _gust * float(s.blow) * sqrt((i + 1.0) / list.size())).normalized()
				var goal := from + way * len
				if hair:
					goal = from + (_outside(goal, balls, s.behind) - from).normalized() * len
				var p := goal
				if not fresh:
					var was := loose * at[i] if step == 0 else at[i]
					var v := (moving[i] + (goal - was) * pull * h) * calm
					p = was + v * h
					var dir := (p - from).normalized()
					var aim := (goal - from).normalized()
					var off := dir.angle_to(aim)
					if off > most:
						dir = aim.slerp(dir, most / off).normalized()
					p = from + dir * len
					moving[i] = ((p - was) / h).limit_length(3.0)
				at[i] = p
				var turn := Quaternion((up.basis * ends[i]).normalized(), (p - from).normalized())
				_her_now[b] = Transform3D(Basis(turn) * up.basis, from)
		s.at = at                                # packed arrays are copies
		s.speed = moving
		for b in list:
			_girl.set_bone_pose_rotation(b, (_her_now[_her_up[b]].basis.inverse() * _her_now[b].basis).get_rotation_quaternion())


# ---------------------------------------------------------------- the face

func _look_alive(p: Dictionary, dt: float) -> void:
	var k := 1.0 if _fresh else 1.0 - exp(-dt * 13.0)
	_blink -= dt
	if _blink < -0.15:
		_blink = randf_range(1.6, 4.2)
	for name: String in _shapes:
		var goal: float = p.face.get(name, 0.0)
		if name == "open" and mode == "run":      # out of breath
			goal += sin(_clock * 9.0) * 0.25
		_face[name] = lerpf(_face.get(name, goal), goal, k)
		var v: float = _face[name]
		if name == "blink" and _blink < 0.0:
			v = (1.0 - absf(_blink + 0.075) / 0.075) * (1.0 - _face.get("happy_eyes", 0.0))
		_head.set_blend_shape_value(_shapes[name], v)
