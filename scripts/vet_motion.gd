extends Node3D
## Dr. Cone, the vet. Faces -z and holds the Cone of Shame. The origin is between his feet.
## Set `mode` and `speed`, call animate(dt) every frame. snap() jumps to the pose without blending.
##
## How a frame is made: a motion clip gives the body, then the script leans the back, puts the hands on the cone
## (or on the hips) with inverse kinematics, closes the fingers, moves the face, and lets the coat swing.

const Cone = preload("res://scripts/cone.gd")
const MODEL := "res://assets/models/vet.glb"

const FADE := 0.22               # seconds to blend from one mode to the next
const COLS := 14                 # coat bones: around the hips and down (see tools/build_vet.py)
const ROWS := 3
const THIGH_R := 0.108           # how thick the legs are for the coat
const CALF_R := 0.078

## What each mode looks like. Angles in radians.
##   clip, rate (loops per second, 0 = stand still at "at"), lean (back, minus = forward), pelvis (whole body, minus = forward),
##   head [up/down, turn], cone [height, distance in front, tilt up], grip (where the hands are on the rim, 0 = top), hands
const POSES := {
	"idle": {"clip": "idle", "rate": 0.2, "lean": 0.0, "head": [0.0, 0.0], "hands": "clip",
		"cone": [1.0, 0.3, 0.0], "face": {}},
	"busy": {"clip": "busy", "rate": 0.17, "lean": -0.08, "head": [-0.32, 0.0], "hands": "work",
		"cone": [1.05, 0.3, 0.2], "face": {"angry": 0.15}},
	"show": {"clip": "stand", "rate": 0.55, "lean": -0.18, "head": [0.04, 0.0], "hands": "cone", "grip": 2.05,
		"cone": [1.97, 0.20, 0.6], "face": {"smile": 1.5, "open": 0.3, "teeth": 0.3, "brows": 0.9, "wide": 0.3}},
	"lunge": {"clip": "run", "rate": 0.0, "at": 0.13, "pelvis": -0.95, "lean": -0.12, "head": [0.05, 0.0], "hands": "cone", "grip": 1.75,
		"cone": [0.98, 0.70, 0.0], "face": {"wide": 0.8, "open": 0.75, "teeth": 0.4}},
	"run": {"clip": "run", "rate": 2.2, "lean": -0.30, "head": [-0.04, 0.0], "hands": "cone", "grip": 1.8,
		"cone": [0.60, 0.44, 0.50], "face": {"angry": 1.6, "teeth": 0.8, "open": 0.12}},
	"proud": {"clip": "stand", "rate": 0.37, "lean": 0.10, "head": [0.06, 0.0], "hands": "hips",
		"cone": [1.0, 0.3, 0.0], "face": {"smirk": 1.4, "smile": 1.0, "brows": 0.2, "blink": 0.22}},
}
## Finger bends: first joint, second, last; then the thumb.
const CURL := {
	"cone": [0.15, 1.15, 0.75, 0.25],
	"hips": [0.10, 0.25, 0.15, -0.25],
	"loose": [0.25, 0.35, 0.2, 0.1],
}


var mode := "idle"   # idle, busy, show, lunge, run, proud
var speed := 14.0

var _sk: Skeleton3D
var _head: MeshInstance3D
var _cone: Node3D
var _clips := {}                     # name -> {"anim", "rot": track per bone, "pos": track of the hips}
var _bone := {}                      # bone name -> number
var _up: PackedInt32Array            # parent of each bone
var _rest: Array[Transform3D] = []   # resting place of each bone, in the space of the man
var _rest_q: Array[Quaternion] = []  # resting turn, against the parent
var _rest_p: Array[Vector3] = []
var _q: Array[Quaternion] = []       # the pose being made, against the parent
var _hip := Vector3.ZERO
var _fingers := [[], []]             # left, right: [bone, bend axis, joint 0..2, thumb?]
var _body_bones: PackedInt32Array

var _now := ""                       # the mode of the last frame
var _fade := 1.0
var _from_q: Array[Quaternion] = []
var _from_hip := Vector3.ZERO
var _from_cone := Transform3D()
var _time := 0.0
var _clock := 0.0
var _face := {}
var _blink := 1.5
var _gaze := Vector2.ZERO
var _gaze_to := Vector2.ZERO
var _gaze_left := 1.0

var _coat: Array[PackedInt32Array] = []  # bone numbers, one list per column
var _pts: PackedVector3Array         # the coat: (ROWS + 1) points per column
var _old: PackedVector3Array
var _pts_rest: PackedVector3Array    # in the space of the spine
var _hang: PackedFloat32Array        # distance to the point above
var _beside: PackedFloat32Array      # distance to the point in the column before
var _outward: PackedVector3Array     # which way is out, per column
var _yaw := 0.0
var _cone_size := 1.0
var _palm := Vector2(0.128, 0.032)   # from the wrist to the rim: along the hand, and out of it
var _fresh := true


func _ready() -> void:
	var model := (load(MODEL) as PackedScene).instantiate() as Node3D
	add_child(model)
	_sk = model.find_children("*", "Skeleton3D", true, false)[0]
	_reshape()
	_read_skeleton()
	_read_clips(model)
	_dress(model)
	_setup_fingers()
	_setup_coat()
	_cone = Node3D.new()
	var plastic := Cone.make()
	plastic.scale = Vector3.ONE * _cone_size
	_cone.add_child(plastic)
	add_child(_cone)
	snap()


## Other characters change the proportions of the bones here.
func _reshape() -> void:
	pass


func hold_cone(on: bool) -> void:
	_cone.visible = on


## Jump straight to the current mode without blending.
func snap() -> void:
	_now = ""


func animate(dt: float) -> void:
	_clock += dt
	if _now != mode:
		_fade = 0.0 if _now != "" else 1.0
		if _now == "":
			_fresh = true
		_from_q = _q.duplicate()
		_from_hip = _hip
		_from_cone = _cone.transform
		if POSES[mode].clip != POSES.get(_now, {}).get("clip", ""):
			_time = 0.0
		_now = mode
	_fade = minf(_fade + dt / FADE, 1.0)
	var p := _pose()
	_play(p, dt)
	_bend_back(p)
	var cone := _place_cone(p)
	if p.hands == "cone":
		cone = _reach(p, cone)
	var w := smoothstep(0.0, 1.0, _fade)
	_cone.transform = _from_cone.interpolate_with(cone, w) if w < 1.0 else cone
	_place_hands(p, cone)
	if mode == "lunge":
		_lunge_legs()
	if w < 1.0:
		_hip = _from_hip.lerp(_hip, w)
		for b in _body_bones:
			_q[b] = _from_q[b].slerp(_q[b], w)
	_look_alive(p, dt)
	for b in _body_bones:
		_sk.set_bone_pose_rotation(b, _q[b])
	_sk.set_bone_pose_position(_bone.Pelvis, _hip)
	_swing_coat(dt)


# ---------------------------------------------------------------- setting up

func _pose() -> Dictionary:
	return POSES[mode]


func _read_skeleton() -> void:
	for b in _sk.get_bone_count():
		_bone[_sk.get_bone_name(b)] = b
		_up.append(_sk.get_bone_parent(b))
		_rest.append(_sk.get_bone_global_rest(b))
		var r := _sk.get_bone_rest(b)
		_rest_q.append(r.basis.get_rotation_quaternion())
		_rest_p.append(r.origin)
		_q.append(_rest_q[b])
		if not _sk.get_bone_name(b).begins_with("coat_"):
			_body_bones.append(b)
	_hip = _rest_p[_bone.Pelvis]


func _read_clips(model: Node) -> void:
	var player: AnimationPlayer = model.find_children("*", "AnimationPlayer", true, false)[0]
	for name in player.get_animation_list():
		var anim := player.get_animation(name)
		var rot := PackedInt32Array()
		rot.resize(_up.size())
		rot.fill(-1)
		var pos := -1
		for t in anim.get_track_count():
			var path := anim.track_get_path(t)
			var b: int = _bone.get(String(path.get_concatenated_subnames()), -1)
			if b < 0:
				continue
			if anim.track_get_type(t) == Animation.TYPE_ROTATION_3D:
				rot[b] = t
			elif anim.track_get_type(t) == Animation.TYPE_POSITION_3D and b == _bone.Pelvis:
				pos = t
		_clips[String(name)] = {"anim": anim, "rot": rot, "pos": pos}
	player.queue_free() # only its clips are needed


func _dress(model: Node) -> void:
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		if mi.get_blend_shape_count() > 0:
			_head = mi


func _side(s: int) -> String:
	return "L_" if s == 0 else "R_"


## Directions of the resting hand: where the fingers point (x) and where the palm looks (y).
func _hand_dirs(s: int) -> Array[Vector3]:
	var h := _side(s)
	var wrist := _rest[_bone[h + "Hand"]].origin
	var a := _rest[_bone[h + "Finger1"]].origin
	var b := _rest[_bone[h + "Finger4"]].origin
	var along := ((a + b) * 0.5 - wrist).normalized()
	var across := (a - b).normalized()              # from the little finger to the first finger
	var palm := along.cross(across).normalized() * (-1.0 if s == 1 else 1.0)
	return [along, palm]


func _setup_fingers() -> void:
	for s in 2:
		var palm := _hand_dirs(s)[1]
		for f in 5:
			for j in 3:
				var b: int = _bone[_side(s) + "Finger%d%s" % [f, "" if j == 0 else str(j)]]
				var here := _rest[b].origin
				var next := here
				if j < 2:
					next = _rest[_bone[_side(s) + "Finger%d%d" % [f, j + 1]]].origin
				else:
					next = here + here - _rest[_up[b]].origin
				var to := palm
				if f == 0: # the thumb closes towards the other fingers
					to = (palm + (_rest[_bone[_side(s) + "Finger3"]].origin - here).normalized()).normalized()
				var axis := (next - here).normalized().cross(to).normalized()
				_fingers[s].append([b, _rest[b].basis.get_rotation_quaternion().inverse() * axis, j, f == 0])


# ---------------------------------------------------------------- the pose

## Place and turn of a bone in the space of the man, from the pose made so far.
func _where(b: int) -> Transform3D:
	var t := Transform3D(Basis(_q[b]), _hip if _up[b] < 0 else _rest_p[b])
	b = _up[b]
	while b >= 0:
		t = Transform3D(Basis(_q[b]), _hip if _up[b] < 0 else _rest_p[b]) * t
		b = _up[b]
	return t


func _set_turn(b: int, q: Quaternion) -> void:
	_q[b] = q if _up[b] < 0 else (_where(_up[b]).basis.get_rotation_quaternion().inverse() * q).normalized()


## Turn a bone around an axis of the man.
func _turn(name: String, axis: Vector3, angle: float) -> void:
	var b: int = _bone[name]
	_set_turn(b, Quaternion(axis, angle) * _where(b).basis.get_rotation_quaternion())


func _play(p: Dictionary, dt: float) -> void:
	var clip: Dictionary = _clips[p.clip]
	var anim: Animation = clip.anim
	var rate: float = p.rate
	if mode == "run": # faster feet and longer steps at a higher speed
		rate = lerpf(2.2, 2.9, clampf((speed - 14.0) / 14.0, 0.0, 1.0))
	_time = fposmod(_time + dt * rate, 1.0) if rate > 0.0 else float(p.at)
	var t := _time * anim.length
	var rot: PackedInt32Array = clip.rot
	for b in _body_bones:
		_q[b] = anim.rotation_track_interpolate(rot[b], t) if rot[b] >= 0 else _rest_q[b]
	_hip = anim.position_track_interpolate(clip.pos, t)


func _bend_back(p: Dictionary) -> void:
	if p.has("pelvis"):
		_turn("Pelvis", Vector3.RIGHT, p.pelvis)
		_hip += Vector3(0, -0.28, 0)
	var breath := sin(_clock * 2.2) * 0.012
	_turn("Spine", Vector3.RIGHT, p.lean * 0.45)
	_turn("Spine1", Vector3.RIGHT, p.lean * 0.35)
	_turn("Spine2", Vector3.RIGHT, p.lean * 0.2 + breath)
	# the head keeps looking where he goes, with a little of the clip's own movement left in
	for step: Array in [["Neck", 0.5], ["Head", 0.85]]:
		var b: int = _bone[step[0]]
		var goal := Quaternion(Vector3.UP, p.head[1]) * Quaternion(Vector3.RIGHT, p.head[0]) * _rest[b].basis.get_rotation_quaternion()
		_set_turn(b, _where(b).basis.get_rotation_quaternion().slerp(goal, step[1]))


func _place_cone(p: Dictionary) -> Transform3D:
	var c: Array = p.cone
	var at := Vector3(0, c[0], -c[1])
	var turn := Basis(Vector3.RIGHT, c[2])
	match mode:
		"run", "lunge": # carried by the shoulders, but calmer than they are
			var chest := _where(_bone.Spine2)
			var calm := _rest[_bone.Spine2].origin
			at.y += (chest.origin.y - calm.y + (0.0 if mode == "run" else 0.35)) * 0.6 * (1.0 if mode == "run" else 0.0)
			at.x += chest.origin.x * 0.6
			var sway := sin(_time * TAU)
			turn = Basis(Vector3.UP, sway * 0.07) * Basis(Vector3.BACK, sway * 0.05) * turn
		"show":
			at.y += sin(_clock * 6.0) * 0.015
			turn = Basis(Vector3.BACK, sin(_clock * 3.1) * 0.05) * turn
	return Transform3D(turn, at)


## Where a hand holds the rim: the wrist, where the fingers point, where the palm looks.
## The hand comes from behind, lies flat on the outside, and the fingers hook over the edge.
func _grip(s: int, a: float, cone: Transform3D) -> Array[Vector3]:
	var ray := Vector3(sin(a) * (-1.0 if s == 0 else 1.0), cos(a), 0)
	var small := _cone_size
	var along := (ray * (Cone.RIM - Cone.NECK) + Vector3(0, 0, -Cone.LENGTH)).normalized()
	var out := (ray * Cone.LENGTH + Vector3(0, 0, Cone.RIM - Cone.NECK)).normalized()
	var rim := (ray * Cone.RIM + Vector3(0, 0, -Cone.LENGTH)) * small
	return [cone * (rim - along * _palm.x + out * _palm.y), cone.basis * along, cone.basis * -out]


## Shoulders forward (or up), and the cone moved closer if an arm is too short for it.
func _reach(p: Dictionary, cone: Transform3D) -> Transform3D:
	var arms := []
	for s in 2:
		var x := -1.0 if s == 0 else 1.0
		var h := _side(s)
		if mode == "show":
			_turn(h + "Clavicle", Vector3.FORWARD, -x * 0.5)
		else:
			_turn(h + "Clavicle", Vector3.UP, x * 0.22)
		arms.append(_where(_bone[h + "UpperArm"]).origin)
	var a := _rest[_bone.L_UpperArm].origin
	var b := _rest[_bone.L_Forearm].origin
	var far := a.distance_to(b) + b.distance_to(_rest[_bone.L_Hand].origin) - 0.012
	for i in 4:
		for s in 2:
			var d: Vector3 = arms[s] - _grip(s, p.grip, cone)[0]
			if d.length() > far:
				cone.origin += d.normalized() * (d.length() - far)
	return cone


func _place_hands(p: Dictionary, cone: Transform3D) -> void:
	for s in 2:
		var x := -1.0 if s == 0 else 1.0
		var h := _side(s)
		match p.hands:
			"cone":
				var g := _grip(s, p.grip, cone)
				_limb(h + "UpperArm", h + "Forearm", h + "Hand", g[0], Vector3(x * 0.75, -1.0, 0.25))
				_set_hand(s, g[1], g[2])
				_curl(s, CURL.cone)
			"hips":
				_turn(h + "Clavicle", Vector3.UP, -x * 0.1)
				var hips := _where(_bone.Spine)
				var wrist := hips.origin + Vector3(x, 1, 1) * (p.get("hips_at", Vector3(0.262, 0.045, 0.045)) as Vector3)
				_limb(h + "UpperArm", h + "Forearm", h + "Hand", wrist, Vector3(x, 0.0, 0.75))
				_set_hand(s, Vector3(-x * 0.28, -0.42, -0.86).normalized(), Vector3(-x * 0.8, -0.55, 0.05).normalized())
				_curl(s, CURL.hips)
			"work": # the hands of the clip, but lower: at the counter
				var b: int = _bone[h + "Hand"]
				var was := _where(b)
				_limb(h + "UpperArm", h + "Forearm", h + "Hand", was.origin + Vector3(0, -0.22, -0.02), Vector3(x * 0.6, -1.0, 0.4))
				_set_turn(b, was.basis.get_rotation_quaternion())


func _lunge_legs() -> void:
	_limb("R_Thigh", "R_Calf", "R_Foot", Vector3(0.13, 0.12, -0.42), Vector3(0.25, 0.3, -1))
	_limb("L_Thigh", "L_Calf", "L_Foot", Vector3(-0.12, 0.20, 0.66), Vector3(-0.15, -0.6, -1))
	_set_turn(_bone.R_Foot, _rest[_bone.R_Foot].basis.get_rotation_quaternion())
	_set_turn(_bone.L_Foot, Quaternion(Vector3.RIGHT, -0.95) * _rest[_bone.L_Foot].basis.get_rotation_quaternion())


## Two-bone inverse kinematics: put `tip` at a point, with the elbow or knee towards `pole`.
func _limb(top: String, mid: String, tip: String, goal: Vector3, pole: Vector3) -> void:
	var a: int = _bone[top]
	var b: int = _bone[mid]
	var c: int = _bone[tip]
	var ra := _rest[a].origin
	var rb := _rest[b].origin
	var rc := _rest[c].origin
	var from := _where(a).origin
	var l1 := ra.distance_to(rb)
	var l2 := rb.distance_to(rc)
	var way := goal - from
	var d := clampf(way.length(), absf(l1 - l2) + 0.01, l1 + l2 - 0.004)
	way = way.normalized()
	var side := (pole - way * pole.dot(way)).normalized()
	var along := (l1 * l1 + d * d - l2 * l2) / (2.0 * d)
	var elbow := from + way * along + side * sqrt(maxf(l1 * l1 - along * along, 0.0))
	var end := from + way * d
	# The bones keep their twist against the plane in which the limb bends.
	var rest_bend := (rb - ra).cross(rc - rb).normalized()
	var bend := (elbow - from).cross(end - elbow).normalized()
	_set_turn(a, _turn_between(rb - ra, rest_bend, elbow - from, bend) * _rest[a].basis.get_rotation_quaternion())
	_set_turn(b, _turn_between(rc - rb, rest_bend, end - elbow, bend) * _rest[b].basis.get_rotation_quaternion())


## The turn that moves one pair of directions onto another.
static func _turn_between(a: Vector3, a_up: Vector3, b: Vector3, b_up: Vector3) -> Quaternion:
	return (_frame(b, b_up) * _frame(a, a_up).inverse()).get_rotation_quaternion()


static func _frame(x: Vector3, up: Vector3) -> Basis:
	x = x.normalized()
	var z := x.cross(up).normalized()
	return Basis(x, z.cross(x), z)


func _set_hand(s: int, along: Vector3, palm: Vector3) -> void:
	var dirs := _hand_dirs(s)
	var fore: int = _bone[_side(s) + "Forearm"]
	var hand: int = _bone[_side(s) + "Hand"]
	var q := _turn_between(dirs[0], dirs[1], along, palm) * _rest[hand].basis.get_rotation_quaternion()
	# Half of the twist happens in the forearm, as in a real arm.
	var now := _where(hand).basis.get_rotation_quaternion()
	var axis := (_where(hand).origin - _where(fore).origin).normalized()
	var diff := q * now.inverse()
	if diff.w < 0.0:
		diff = -diff
	var twist := 2.0 * atan2(Vector3(diff.x, diff.y, diff.z).dot(axis), diff.w)
	_set_turn(fore, Quaternion(axis, twist * 0.5) * _where(fore).basis.get_rotation_quaternion())
	_set_turn(hand, q)


func _curl(s: int, bend: Array) -> void:
	for f: Array in _fingers[s]:
		_q[f[0]] = _rest_q[f[0]] * Quaternion(f[1], bend[3] if f[3] else bend[f[2]])


# ---------------------------------------------------------------- the face

func _look_alive(p: Dictionary, dt: float) -> void:
	var k := 1.0 if _fresh else 1.0 - exp(-dt * 12.0)
	_blink -= dt
	if _blink < -0.13:
		_blink = randf_range(1.8, 4.5)
	_gaze_left -= dt
	if _gaze_left < 0.0: # the eyes never stand quite still
		_gaze_left = randf_range(0.5, 1.8)
		_gaze_to = Vector2(randf_range(-0.10, 0.10), randf_range(-0.04, 0.04))
		if mode == "run":
			_gaze_to = _gaze_to * 0.4 + Vector2(0, -0.10) # at the cat, on the ground in front
		elif mode == "proud":
			_gaze_to = _gaze_to * 0.6 + Vector2(0, -0.05)
	_gaze = _gaze.lerp(_gaze_to, 1.0 - exp(-dt * 30.0))
	for i in _head.get_blend_shape_count():
		var name: String = _head.mesh.get_blend_shape_name(i)
		var goal: float = p.face.get(name, 0.0)
		if name == "open" and mode == "run": # out of breath
			goal += maxf(0.0, sin(_clock * 9.0)) * 0.12
		_face[name] = lerpf(_face.get(name, goal), goal, k)
		var v: float = _face[name]
		if name == "blink" and _blink < 0.0:
			v = 1.0 - absf(_blink + 0.065) / 0.065 * 0.6
		_head.set_blend_shape_value(i, v)
	for eye: String in ["L_Eye", "R_Eye", "LEye", "REye"]:
		if _bone.has(eye):
			var b: int = _bone[eye]
			var head := _where(_up[b]).basis.get_rotation_quaternion() * _rest[_up[b]].basis.get_rotation_quaternion().inverse()
			_set_turn(b, head * Quaternion(Vector3.UP, _gaze.x) * Quaternion(Vector3.RIGHT, _gaze.y) * _rest[b].basis.get_rotation_quaternion())


# ---------------------------------------------------------------- the coat

func _setup_coat() -> void:
	var spine := _rest[_bone.Spine].affine_inverse()
	for c in COLS:
		var list := PackedInt32Array()
		for r in ROWS:
			list.append(_bone["coat_%d_%d" % [c, r]])
			_pts.append(_rest[list[r]].origin)
		# the hem: as far below the last bone as that one is below the bone before it
		_pts.append(_pts[-1] * 2.0 - _pts[-2])
		_coat.append(list)
	for c in COLS:
		var i := c * (ROWS + 1)
		var a := _pts[maxi(c - 1, 0) * (ROWS + 1) + 1]
		var b := _pts[mini(c + 1, COLS - 1) * (ROWS + 1) + 1]
		var n := (b - a).cross(Vector3.UP)
		n = Vector3(n.x, 0, n.z).normalized()
		_outward.append(n if n.dot(Vector3(_pts[i].x, 0, _pts[i].z)) > 0.0 else -n)
	_pts_rest = _pts.duplicate()
	for i in _pts_rest.size():
		_pts_rest[i] = spine * _pts_rest[i]
	for i in _pts.size():
		_hang.append(_pts[i].distance_to(_pts[maxi(i - 1, 0)]))
		_beside.append(_pts[i].distance_to(_pts[maxi(i - ROWS - 1, 0)]))
	_old = _pts.duplicate()


## The loose part of the coat is a small net of points that hang from the belt, blow back in the wind
## and are pushed out by the legs.
func _swing_coat(dt: float) -> void:
	var spine := _where(_bone.Spine)
	var hips := (spine.basis * _rest[_bone.Spine].basis.inverse()).orthonormalized()
	var turned := angle_difference(_yaw, rotation.y)
	_yaw = rotation.y
	var loose := Basis(Vector3.UP, -clampf(turned, -0.3, 0.3) * 0.6)
	var steps := 1
	if _fresh: # hang still first
		steps = 24
		dt = 1.0 / 60.0
		loose = Basis.IDENTITY
		for i in _pts.size():
			_pts[i] = spine * _pts_rest[i]
			_old[i] = _pts[i]
	elif dt > 0.021:
		steps = 2
	_fresh = false
	var legs := []
	for s in 2:
		var h := _side(s)
		var a := _where(_bone[h + "Thigh"]).origin
		var b := _where(_bone[h + "Calf"]).origin
		var c := _where(_bone[h + "Foot"]).origin
		legs.append([a, b, THIGH_R])
		legs.append([b, c, CALF_R])
	var wind := 0.0
	match mode:
		"run": wind = 7.5 + (speed - 14.0) * 0.25
		"lunge": wind = 5.0
	var n := ROWS + 1
	var h := minf(dt, 0.05) / steps
	for step in steps:
		for c in COLS:
			var out := hips * _outward[c]
			_pts[c * n] = spine * _pts_rest[c * n]
			for r in range(1, n):
				var i := c * n + r
				var at := loose * _pts[i] if step == 0 else _pts[i]
				var push := Vector3(0, -9.8, 0)
				if wind > 0.0:
					var flap := sin(_clock * 19.0 + c * 1.1 - r * 1.3) * 0.35 + sin(_clock * 11.0 + c * 0.6) * 0.25
					push += Vector3(0, wind * 0.25, wind) * (1.0 + flap) + out * wind * 0.25 * flap
				var v := (_pts[i] - _old[i]) * 0.955
				_old[i] = at
				at += v + push * h * h
				# a little stiffness: cotton remembers its shape
				_pts[i] = at.lerp(spine * _pts_rest[i], 0.035)
		for turn in 2:
			for c in COLS:
				for r in range(1, n):
					var i := c * n + r
					_pull(i - 1, i, _hang[i], r == 1, 1.0)
					if c > 0:
						_pull(i - n, i, _beside[i], false, 0.35)
		_push_out(legs, hips, n)
	# from points to bones
	for c in COLS:
		var left := maxi(c - 1, 0) * n
		var right := mini(c + 1, COLS - 1) * n
		var last := spine
		for r in ROWS:
			var i := c * n + r
			var b := _coat[c][r]
			var down := _pts[i + 1] - _pts[i]
			var across := _pts[right + r + 1] - _pts[left + r + 1]
			var rest_down := _pts_rest[i + 1] - _pts_rest[i]
			var rest_across := _pts_rest[right + r + 1] - _pts_rest[left + r + 1]
			var q := _turn_between(_rest[_bone.Spine].basis * rest_down, _rest[_bone.Spine].basis * rest_across, down, across) * _rest[b].basis.get_rotation_quaternion()
			var t := Transform3D(Basis(q), _pts[i])
			_sk.set_bone_pose(b, last.affine_inverse() * t)
			last = t


## Keep two points of the coat at their distance. `soft` < 1 lets the cloth fold together, but never stretch.
func _pull(a: int, b: int, want: float, fixed: bool, soft: float) -> void:
	var d := _pts[b] - _pts[a]
	var len := d.length()
	if len < 0.0001:
		return
	var fix := d * ((len - want) / len)
	if len < want:
		fix *= soft
	if fixed:
		_pts[b] -= fix
	else:
		_pts[a] += fix * 0.5
		_pts[b] -= fix * 0.5


## Points inside a leg move out of it, always away from the middle of the body.
func _push_out(legs: Array, hips: Basis, n: int) -> void:
	for c in COLS:
		var out := hips * _outward[c]
		for r in range(1, n):
			var p := _pts[c * n + r]
			for leg: Array in legs:
				var axis: Vector3 = leg[1] - leg[0]
				var u := clampf((p - leg[0]).dot(axis) / axis.length_squared(), 0.0, 1.0)
				var v: Vector3 = p - (leg[0] + axis * u)
				var rad: float = leg[2]
				if v.length_squared() < rad * rad:
					axis = axis.normalized()
					var way := out - axis * out.dot(axis)
					var len := way.length()
					way = way / len if len > 0.2 else v.normalized()
					var along := v.dot(way)
					p += way * (-along + sqrt(maxf(along * along + rad * rad - v.length_squared(), 0.0)))
			_pts[c * n + r] = p
