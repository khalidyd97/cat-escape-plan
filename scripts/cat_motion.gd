extends Node3D
## Biscuit the cat: a skeleton with the size of a real cat, posed in code. Faces -z, feet at y = 0.
## Set `mode` and call animate() every frame.
##
## A pose is a small dictionary (see _rest_pose). The spine, neck and tail are turned bone by bone.
## The legs are solved backwards from the place of each paw, so paws stay where they should be.

const MODEL := preload("res://assets/models/kitten.glb")

## Seconds it takes to blend from any pose into this one.
const BLEND := {"run": 0.10, "slide": 0.09, "up": 0.08, "down": 0.14, "leap": 0.10, "crouch": 0.14, "dizzy": 0.16}
## Order of the legs everywhere: front left, front right, back left, back right.
const TAGS: Array[String] = ["L", "R", "L", "R"]
const TAIL := 9
const FUR_LENGTH := 0.013
const CONE_SIZE := 0.74 # big enough to keep the ears inside

## The gallop. A cat lands hind-hind, flies stretched, lands front-front, flies gathered.
const TOUCH: Array[float] = [0.53, 0.43, 0.0, 0.08]
## One step of a front paw: time since touching the ground, forward of the shoulder, height, angle of the paw.
const FRONT_STEP := [
	[0.00, 0.270, 0.000, 0.15], [0.09, 0.040, 0.000, 0.00], [0.18, -0.190, 0.004, -0.55], [0.27, -0.250, 0.060, -1.45],
	[0.40, -0.130, 0.130, -2.00], [0.56, 0.050, 0.150, -1.70], [0.72, 0.260, 0.160, -0.60], [0.87, 0.370, 0.105, 0.25],
]
## The same for a hind paw, forward of the hip.
const HIND_STEP := [
	[0.00, 0.350, 0.000, 0.25], [0.11, 0.050, 0.000, 0.00], [0.22, -0.270, 0.006, -0.85], [0.31, -0.440, 0.070, -1.60],
	[0.44, -0.330, 0.115, -1.90], [0.60, -0.040, 0.095, -1.65], [0.76, 0.260, 0.065, -0.55], [0.89, 0.400, 0.045, 0.20],
]

var mode := "sit"        # sit, crouch, leap, run, slide, up, down, dizzy, sad
var speed := 14.0
var side_speed := 0.0
var fear := 0.0          # 0 calm, 1 terrified: round pupils, flat ears, puffed tail
var look := Vector2.ZERO # extra head turn (x) and tilt (y)
var glance := Vector2.ZERO # where the pupils point

var _skel: Skeleton3D
var _body: MeshInstance3D
var _shells: MeshInstance3D
var _shell_mats: Array[ShaderMaterial] = []
var _eye_mat: ShaderMaterial
var cone_size := CONE_SIZE       # the same cone that the chaser carries
var _cone: Node3D
var _bone := {}                       # name -> index
var _parent := PackedInt32Array()
var _rest: Array[Transform3D] = []    # rest places of the bones, seen from the skeleton
var _now: Array[Transform3D] = []     # turn away from rest (basis) and place (origin) of each bone in this frame
var _phase := 0.0
var _clock := 0.0
var _blink := 2.0
var _pose := {}
var _from := {}
var _since := 0.0
var _posed_mode := ""
var _fear_now := 0.0
var _dazed := false


func _ready() -> void:
	_build()


func _build() -> void:
	var model: Node3D = MODEL.instantiate()
	add_child(model)
	_skel = model.find_children("*", "Skeleton3D", true, false)[0]
	for i in _skel.get_bone_count():
		_bone[_skel.get_bone_name(i)] = i
		_parent.append(_skel.get_bone_parent(i))
		_rest.append(_skel.get_bone_global_rest(i))
		_now.append(Transform3D(Basis(), _rest[i].origin))
	for m: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		m.custom_aabb = AABB(Vector3(-0.9, -0.3, -1.3), Vector3(1.8, 1.9, 2.6))
		if m.name == "Body":
			_body = m
	_cone = Node3D.new()
	_cone.add_child(make_cone())
	_hang("head", _cone, Transform3D(_pitch(0.20), Vector3(0, 0.500, -0.360)))
	_cone.visible = false


## Fixes a thing to a bone. `at` is its place on the standing cat.
func _hang(bone: String, thing: Node3D, at: Transform3D) -> void:
	var hook := BoneAttachment3D.new()
	hook.bone_name = bone
	_skel.add_child(hook)
	hook.add_child(thing)
	thing.transform = _rest[_bone[bone]].affine_inverse() * at


## The Cone of Shame. Narrow end at the neck, open end towards -z.
static func make_cone() -> MeshInstance3D:
	return load("res://scripts/cone.gd").make()


func wear_cone(on: bool) -> void:
	_cone.visible = on
	if on:
		_cone.scale = Vector3.ONE * cone_size * 2.16
		var t := create_tween()
		t.tween_property(_cone, "scale", Vector3.ONE * cone_size, 0.45).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)


## Dazed after a crash: the head wobbles and the eyes swim. (No cartoon stars any more.)
func show_stars(on: bool) -> void:
	_dazed = on


## Jump straight to the current mode without blending.
func snap() -> void:
	_pose.clear()
	_from.clear()
	_fear_now = fear


# ---------------------------------------------------------------- poses
# Angles in radians. Positive "pitch" lifts the front end of a thing.

func _rest_pose() -> Dictionary:
	return {
		"at": Vector3.ZERO,                  # the whole trunk moves
		"turn": Vector3.ZERO,                # the whole trunk turns: pitch, yaw, roll
		"rear": 0.0, "fore": 0.0,            # bend of the back towards the hips and towards the chest
		"twist": 0.0,                        # sideways bend of the back
		"neck": 0.0,                         # neck up or down
		"head": 0.0, "yaw": 0.0, "tilt": 0.0, # the head keeps its own direction, whatever the back does
		"jaw": 0.0, "ear": 0.0, "lid": -0.08, "sorry": 0.35, # sorry: upper lids hang at the outer corners
		"p0": Vector3(-0.066, 0.0, -0.279), "p1": Vector3(0.066, 0.0, -0.279),  # paws
		"p2": Vector3(-0.119, 0.0, 0.261), "p3": Vector3(0.119, 0.0, 0.261),
		"a0": 0.0, "a1": 0.0, "a2": 0.0, "a3": 0.0,     # angle of hand or foot
		"t0": 0.0, "t1": 0.0, "t2": 0.0, "t3": 0.0,     # angle of the toes against the ground
		"long": 1.0,                         # arms and legs drawn longer than they are
		"splay": 0.0,                        # straight legs fan out: paws turn with them
		"out": 0.0,                          # elbows and knees point outwards
		"tail": 0.0, "curl": 0.0, "wave": 0.0, "lag": 0.0, "sway": 0.0, "side": 0.0,
	}


## A smooth closed curve through [time, a, b, c] keys with time 0..1.
static func _loop(keys: Array, t: float) -> Vector3:
	var n := keys.size()
	t = fposmod(t, 1.0)
	var i := n - 1
	while i > 0 and keys[i][0] > t:
		i -= 1
	var k: Array = [keys[(i + n - 1) % n], keys[i], keys[(i + 1) % n], keys[(i + 2) % n]]
	var t0: float = k[0][0] - (1.0 if i == 0 else 0.0)
	var t1: float = k[1][0]
	var t2: float = k[2][0] + (1.0 if i + 1 >= n else 0.0)
	var t3: float = k[3][0] + (1.0 if i + 2 >= n else 0.0)
	var a := Vector3(k[1][1], k[1][2], k[1][3])
	var b := Vector3(k[2][1], k[2][2], k[2][3])
	var va := (b - Vector3(k[0][1], k[0][2], k[0][3])) / (t2 - t0)
	var vb := (Vector3(k[3][1], k[3][2], k[3][3]) - a) / (t3 - t1)
	var w := t2 - t1
	var u := (t - t1) / w
	var u2 := u * u
	var u3 := u2 * u
	return a * (2 * u3 - 3 * u2 + 1) + va * w * (u3 - 2 * u2 + u) + b * (3 * u2 - 2 * u3) + vb * w * (u3 - u2)


func _gallop(p: Dictionary) -> void:
	var f := _phase
	var fast := clampf((speed - 14.0) / 14.0, 0.0, 1.0)
	# +1 when gathered (all paws under the belly), -1 when stretched out.
	var round_ := cos(TAU * (f - 0.88))
	var bend := 0.10 + (0.32 + 0.05 * fast) * round_ + 0.08 * round_ * round_
	p.rear = bend * 1.25
	p.fore = -bend * 0.75
	# A rounded back lifts its middle, so that hips and shoulders stay at their height.
	var lift := 0.17 * sin(p.rear)
	p.at = Vector3(0, -0.045 + lift + 0.022 * cos(2.0 * TAU * (f - 0.38)) + 0.012 * cos(TAU * (f - 0.30)), 0.015 * round_)
	p.turn = Vector3(0.02 - 0.22 * bend + 0.10 * cos(TAU * (f - 0.20)), -side_speed * 0.035, -side_speed * 0.028)
	p.neck = -0.28 - 0.10 * round_
	p.head = -0.03 + 0.05 * cos(TAU * (f - 0.35))
	p.ear = 0.35 + 0.25 * fast
	for i in 4:
		var front := i < 2
		var s := _loop(FRONT_STEP if front else HIND_STEP, f - TOUCH[i])
		var side := -1.0 if i % 2 == 0 else 1.0
		var x := side * ((0.050 if front else 0.072) + 0.10 * s.y)
		p["p%d" % i] = Vector3(x, s.y + 0.002, (-0.333 if front else 0.323) - s.x * (1.0 + 0.08 * fast))
		p["a%d" % i] = s.z
		p["t%d" % i] = s.z * 0.9
	p.tail = 0.54 + 0.10 * sin(TAU * f)
	p.curl = 0.035
	p.wave = 0.11
	p.lag = f * TAU
	p.sway = sin(f * TAU) * 0.05 + side_speed * 0.02


func _target(dt: float) -> Dictionary:
	var p := _rest_pose()
	match mode:
		"run":
			var rate := minf(3.1 + (speed - 14.0) * 0.09, 4.3)
			_phase = fposmod(_phase + dt * rate, 1.0)
			_gallop(p)
		"up": # just pushed off: hind legs stretched behind, front paws folded
			p.at = Vector3(0, 0.03, 0)
			p.turn = Vector3(0.46, 0, -side_speed * 0.03)
			p.rear = -0.12; p.fore = 0.02
			p.neck = -0.25; p.head = 0.08
			p.p0 = Vector3(-0.07, 0.36, -0.48); p.p1 = Vector3(0.07, 0.30, -0.44)
			p.a0 = -1.1; p.a1 = -1.3; p.t0 = -1.2; p.t1 = -1.4
			p.p2 = Vector3(-0.08, -0.03, 0.66); p.p3 = Vector3(0.08, 0.01, 0.72)
			p.a2 = -1.35; p.a3 = -1.45; p.t2 = -1.5; p.t3 = -1.6
			p.tail = 0.55; p.curl = 0.05; p.wave = 0.03
			p.ear = 0.3
		"down": # front paws reach for the ground, hind legs come under
			p.at = Vector3(0, 0.03, 0)
			p.turn = Vector3(-0.26, 0, -side_speed * 0.03)
			p.rear = 0.22; p.fore = 0.05
			p.neck = 0.10; p.head = -0.18
			p.p0 = Vector3(-0.06, -0.01, -0.50); p.p1 = Vector3(0.06, 0.03, -0.45)
			p.a0 = 0.25; p.a1 = 0.15; p.t0 = 0.3; p.t1 = 0.2
			p.p2 = Vector3(-0.09, 0.24, 0.24); p.p3 = Vector3(0.09, 0.27, 0.30)
			p.a2 = -0.45; p.a3 = -0.6; p.t2 = -0.6; p.t3 = -0.7
			p.tail = 0.0; p.curl = 0.07; p.wave = 0.03
			p.ear = 0.2
		"slide": # flat on the belly, arms and legs stretched out as far as they go
			p.at = Vector3(0, -0.244, 0.02)
			p.turn = Vector3(0.0, -side_speed * 0.05, 0)
			p.rear = -0.05; p.fore = 0.02
			p.neck = -0.62; p.head = 0.0
			p.p0 = Vector3(-0.33, -0.015, -0.84); p.p1 = Vector3(0.33, -0.015, -0.84)
			p.a0 = 0.75; p.a1 = 0.75; p.t0 = 0.0; p.t1 = 0.0
			p.p2 = Vector3(-0.31, -0.01, 0.98); p.p3 = Vector3(0.31, -0.01, 0.98)
			p.a2 = -2.15; p.a3 = -2.15; p.t2 = -2.6; p.t3 = -2.6
			p.splay = 0.50; p.long = 1.22
			p.tail = 0.82; p.curl = 0.02; p.wave = 0.02
			p.sway = sin(_clock * 18.0) * 0.06
			p.ear = 0.95
		"leap": # long flat jump, everything stretched
			p.at = Vector3(0, 0.03, 0)
			p.turn = Vector3(0.12, 0, 0)
			p.rear = -0.10; p.fore = 0.06
			p.neck = -0.18; p.head = 0.02
			p.p0 = Vector3(-0.065, 0.26, -0.74); p.p1 = Vector3(0.065, 0.20, -0.70)
			p.a0 = 0.35; p.a1 = 0.25; p.t0 = 0.1; p.t1 = 0.0
			p.p2 = Vector3(-0.08, 0.10, 0.74); p.p3 = Vector3(0.08, 0.15, 0.78)
			p.a2 = -1.7; p.a3 = -1.8; p.t2 = -1.8; p.t3 = -1.9
			p.tail = 0.40; p.curl = 0.05; p.wave = 0.03
			p.sway = sin(_clock * 14.0) * 0.05
		"crouch": # low and loaded, about to jump
			p.at = Vector3(0, -0.150, 0.03)
			p.turn = Vector3(-0.04, 0, 0)
			p.rear = 0.10; p.fore = 0.10
			p.neck = -0.20; p.head = 0.0
			p.p0 = Vector3(-0.075, 0, -0.33); p.p1 = Vector3(0.075, 0, -0.30)
			p.p2 = Vector3(-0.12, 0, 0.13); p.p3 = Vector3(0.12, 0, 0.17)
			p.a2 = 0.45; p.a3 = 0.45
			p.out = 0.25
			p.tail = 0.5; p.curl = 0.02; p.wave = 0.05
			p.sway = sin(_clock * 9.0) * 0.10
			p.ear = 0.2
		"dizzy": # flung down flat, legs in all directions, trying to lift the head
			p.at = Vector3(0, -0.25, 0.0)
			p.turn = Vector3(-0.02, 0.12, 0.16)
			p.rear = 0.10; p.fore = 0.04
			p.twist = 0.16
			p.neck = -0.38; p.head = -0.05 + sin(_clock * 5.0) * 0.08
			p.yaw = sin(_clock * 3.6) * 0.20
			p.tilt = 0.12 + cos(_clock * 5.0) * 0.12
			p.p0 = Vector3(-0.27, 0.0, -0.50); p.p1 = Vector3(0.20, 0.0, -0.60)
			p.a0 = 0.7; p.a1 = 0.75
			p.p2 = Vector3(-0.27, 0.0, 0.12); p.p3 = Vector3(0.24, 0.0, 0.20)
			p.a2 = 0.76; p.a3 = 0.76
			p.out = 0.9
			p.tail = 0.72; p.curl = 0.02
			p.side = -0.10
			p.lid = 0.25; p.ear = 0.45
			p.jaw = 0.08
		"sit", "sad":
			var sad := mode == "sad"
			var breathe := sin(_clock * 2.2)
			p.at = Vector3(0, -0.172 + breathe * 0.0015, 0.055)
			p.turn = Vector3(0.65, 0, 0)
			p.rear = 0.34; p.fore = -0.30 + breathe * 0.006
			p.neck = 0.10; p.head = -0.03
			p.p0 = Vector3(-0.052, 0, -0.175); p.p1 = Vector3(0.052, 0, -0.175)
			p.p2 = Vector3(-0.135, 0, -0.02); p.p3 = Vector3(0.135, 0, -0.02)
			p.a2 = 0.76; p.a3 = 0.76
			p.out = 0.35
			p.tail = 0.46; p.curl = 0.02
			p.side = 0.19
			p.sway = 0.0 if sad else sin(_clock * 1.7) * 0.05
			if sad:
				p.neck = -0.25; p.head = -0.26
				p.ear = 0.55; p.lid = 0.30
				p.fore = -0.38
				p.tilt = 0.10
				p.sorry = 1.0
	return p


# ---------------------------------------------------------------- the skeleton

## Turns one bone (away from its rest direction) and puts it at the end of its parent.
func _joint(bone: String, turn: Basis) -> void:
	var i: int = _bone[bone]
	var q := _parent[i]
	var at := _now[q].origin + _now[q].basis * (_rest[i].origin - _rest[q].origin)
	_now[i] = Transform3D(turn, at)


func _place(bone: String) -> Vector3:
	return _rest[_bone[bone]].origin


static func _pitch(a: float) -> Basis:
	return Basis(Vector3.RIGHT, a)


## Turn that brings the direction `from` (with side axis +x) to `to` (with side axis `side`).
static func _aim(from: Vector3, to: Vector3, side: Vector3) -> Basis:
	var a := from.normalized()
	var ax := (Vector3.RIGHT - a * a.x).normalized()
	var b := to.normalized()
	var bx := (side - b * side.dot(b)).normalized()
	return Basis(bx, b, bx.cross(b)) * Basis(ax, a, ax.cross(a)).transposed()


## Two bones from the place of the first one to `goal`. The joint between them bends towards `pole`.
func _reach(first: String, second: String, last: String, goal: Vector3, pole: Vector3, long: float) -> Vector3:
	var i: int = _bone[first]
	var j: int = _bone[second]
	var rest_a := _place(second) - _place(first)
	var rest_b := _place(last) - _place(second)
	var la := rest_a.length() * long
	var lb := rest_b.length() * long
	var from := _now[i].origin
	var way := goal - from
	var far := clampf(way.length(), (la + lb) * 0.45, (la + lb) * 0.995)
	var dir := way.normalized()
	var bow := (pole - dir * pole.dot(dir)).normalized()
	var c := clampf((la * la + far * far - lb * lb) / (2.0 * la * far), -1.0, 1.0)
	var knee := from + dir * (la * c) + bow * (la * sqrt(1.0 - c * c))
	var end := from + dir * far
	# +x stays the side axis, whether the joint bends forward or back.
	var side := dir.cross(bow)
	if side.x < 0.0:
		side = -side
	_now[i].basis = _aim(rest_a, knee - from, side)
	_now[j] = Transform3D(_aim(rest_b, end - knee, side), knee)
	return end


func _apply(p: Dictionary) -> void:
	# --- trunk: starts in the middle of the back and goes to both ends
	var turn: Vector3 = p.turn
	var trunk := Basis.from_euler(Vector3(turn.x, turn.y, turn.z))
	var mid: int = _bone["spine2"]
	var hub := _rest[mid].origin
	_now[mid] = Transform3D(trunk, hub + (p.at as Vector3))
	var bend := func(a: float, b: float) -> Basis:
		return trunk * Basis(Vector3.UP, a) * _pitch(b)
	var far_look := clampf(look.x, -2.2, 2.2)
	var tw: float = p.twist
	_joint("spine3", bend.call(tw * 0.4 + far_look * 0.05, p.fore * 0.45))
	_joint("chest", bend.call(tw + far_look * 0.12, p.fore))
	for step: Array in [["spine1", "spine2", 0.5], ["pelvis", "spine1", 1.0]]:
		var i: int = _bone[step[0]]
		var j: int = _bone[step[1]]
		var b: Basis = bend.call(-tw * step[2], p.rear * step[2])
		_now[i] = Transform3D(b, _now[j].origin - b * (_rest[j].origin - _rest[i].origin))
	_now[_bone["root"]] = Transform3D(Basis(), _place("root"))

	# --- neck and head: the head keeps looking where it should
	var yaw: float = turn.y + p.yaw + far_look
	var wobble := Vector3(sin(_clock * 6.1), sin(_clock * 4.3), cos(_clock * 5.2)) * (0.09 if _dazed else 0.0)
	var head := Basis.from_euler(Vector3(p.head + look.y + wobble.x, yaw + wobble.y, p.tilt + turn.z * 0.35 + wobble.z))
	var chest := _now[_bone["chest"]].basis
	var chest_q := chest.get_rotation_quaternion()
	var head_q := head.get_rotation_quaternion()
	_joint("neck1", Basis(chest_q.slerp(head_q, 0.35)) * _pitch(p.neck))
	_joint("neck2", Basis(chest_q.slerp(head_q, 0.72)) * _pitch(p.neck))
	_joint("head", head)
	_joint("jaw", head * _pitch(-p.jaw))
	var swing := sin(_phase * TAU + 1.0) * 0.5 if mode == "run" else sin(_clock * 3.0) * 0.04
	_joint("bell", Basis(Vector3.UP, yaw) * _pitch(swing))
	for s: float in [-1.0, 1.0]:
		var tag := "L" if s < 0.0 else "R"
		var e := head * Basis(Vector3.BACK, -s * (0.85 * p.ear + 0.02)) * _pitch(0.70 * p.ear) * Basis(Vector3.UP, s * 0.55 * p.ear)
		_joint("ear_" + tag, e)
		_joint("eartip_" + tag, e * Basis(Vector3.BACK, -s * 0.25 * p.ear))
		var daze := Vector2(sin(_clock * 3.1), cos(_clock * 3.1)) * 0.5 if _dazed else Vector2.ZERO
		_joint("eye_" + tag, head * Basis(Vector3.UP, -(glance.x + daze.x) * 0.26) * _pitch((glance.y + daze.y) * 0.20))
		_joint("lidup_" + tag, head * Basis(Vector3.BACK, s * p.sorry * -0.30) * _pitch(-p.lid * 0.80 + glance.y * 0.08))
		_joint("liddn_" + tag, head * _pitch(p.lid * 0.28))

	# --- legs
	for i in 4:
		var t := TAGS[i]
		var paw: Vector3 = p["p%d" % i]
		paw.y += _place(("fingers_" if i < 2 else "toes_") + t).y # the joint lies a little above the sole
		var side := -1.0 if i % 2 == 0 else 1.0
		var foot := Basis(Vector3.UP, turn.y - side * (p.out * 0.25 + p.splay * (1.0 if i < 2 else -0.8))) * _pitch(p["a%d" % i])
		var toes := Basis(Vector3.UP, turn.y - side * (p.out * 0.25 + p.splay * (1.0 if i < 2 else -0.8))) * _pitch(p["t%d" % i])
		if i < 2:
			# The shoulder blade slides and turns with the arm.
			var ahead := _now[_bone["chest"]].basis.inverse() * (paw - _now[_bone["chest"]].origin)
			var blade := clampf((-ahead.z - 0.17) * 0.95, -0.42, 0.50)
			_joint("scapula_" + t, chest * _pitch(blade))
			_joint("upperarm_" + t, chest)
			var wrist := paw - foot * (_place("fingers_" + t) - _place("hand_" + t))
			var end := _reach("upperarm_" + t, "forearm_" + t, "hand_" + t, wrist, chest * Vector3(side * p.out, -0.15, 1.0), p.long)
			_joint("hand_" + t, foot)
			_now[_bone["hand_" + t]].origin = end
			_joint("fingers_" + t, toes)
		else:
			var hips := _now[_bone["pelvis"]].basis
			_joint("thigh_" + t, hips)
			var hock := paw - foot * (_place("toes_" + t) - _place("foot_" + t))
			var end := _reach("thigh_" + t, "shin_" + t, "foot_" + t, hock, hips * Vector3(side * p.out, 0.25, -1.0), p.long)
			_joint("foot_" + t, foot)
			_now[_bone["foot_" + t]].origin = end
			_joint("toes_" + t, toes)

	# --- tail: a chain that starts at the hips. A wave runs down to its tip.
	var b := _now[_bone["pelvis"]].basis
	b = Basis(Vector3.UP, Basis(b).get_euler().y) * _pitch(lerpf(0.0, b.get_euler().x, 0.5) + p.tail)
	for i in TAIL:
		if i > 0:
			b = b * _pitch(-p.curl - sin(p.lag - i * 0.65) * p.wave) * Basis(Vector3.UP, p.sway * (0.5 + 0.15 * i) + p.side)
		_joint("tail%d" % (i + 1), b)

	# --- hand it to the engine
	var puffed := 1.0 + _fear_now * 0.45
	for i in _skel.get_bone_count():
		var q := _parent[i]
		var own := Transform3D(_now[i].basis * _rest[i].basis, _now[i].origin)
		if q >= 0:
			own = Transform3D(_now[q].basis * _rest[q].basis, _now[q].origin).affine_inverse() * own
		_skel.set_bone_pose_position(i, own.origin)
		_skel.set_bone_pose_rotation(i, own.basis.get_rotation_quaternion())
	# Bone length is +y in the model, so a thick tail grows in x and z.
	_skel.set_bone_pose_scale(_bone["tail2"], Vector3(puffed, 1.0, puffed))


func animate(dt: float) -> void:
	_clock += dt
	if mode != _posed_mode:
		_from = _pose.duplicate()
		_since = 0.0
		_posed_mode = mode
	_since += dt
	var p := _target(dt)
	_fear_now = lerpf(_fear_now, fear, 1.0 - exp(-dt * 14.0))
	if not _from.is_empty():
		var u := clampf(_since / BLEND.get(mode, 0.22), 0.0, 1.0)
		if u >= 1.0:
			_from.clear()
		else:
			u = u * u * (3.0 - 2.0 * u)
			for key: String in p:
				p[key] = lerp(_from[key], p[key], u)
	_pose = p.duplicate()

	# Fear and blinking come on top of the pose.
	p.ear = lerpf(p.ear, 1.0, _fear_now)
	if _cone.visible:
		p.ear = minf(p.ear, 0.25) # no room for ears that stick out
	p.jaw = maxf(p.jaw, _fear_now * 0.30)
	_blink -= dt
	if _blink < 0.0:
		_blink = randf_range(1.8, 4.5)
	var wide := 1.0 - _fear_now
	if _blink < 0.16:
		p.lid = lerpf(p.lid, 1.0, sin(_blink / 0.16 * PI) * (1.0 if _fear_now < 0.3 else 0.0))
	p.lid = p.lid * wide - 0.12 * _fear_now
	_apply(p)
