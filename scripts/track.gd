extends RefCounted
## Builds the random alley. One "safe" lane can always be survived, and it
## moves by one lane at most between rows.

const Rules = preload("res://scripts/rules.gd")
const T = Rules.Type

const FIRST_OBSTACLE := 62.0
const EASY_END := 122.0
const VAN_LEN := 6.2

var rng := RandomNumberGenerator.new()
var obstacles: Array[Rules.Obstacle] = []
var fish: Array[Rules.Fish] = []
var head := 0.0
var safe := 0
var _next_id := 1
var _last_kind := ""


func _init(p_seed: int) -> void:
	rng.seed = p_seed
	_easy_start()


func ensure(to_s: float) -> void:
	while head < to_s:
		_segment()


func forget_before(s: float) -> void:
	while not obstacles.is_empty() and obstacles[0].s1 < s:
		obstacles.pop_front()
	while not fish.is_empty() and fish[0].s < s:
		fish.pop_front()


## Seconds between rows: 0.95 at the start, never below 0.62.
static func row_time(s: float) -> float:
	return lerpf(0.95, 0.62, clampf((s - EASY_END) / 4000.0, 0.0, 1.0))


func _gap() -> float:
	return Rules.speed_at(head) * row_time(head)


func _chance(p: float) -> bool:
	return rng.randf() < p


func _add(type: int, lane: int, s: float, length := 0.0) -> Rules.Obstacle:
	var o := Rules.Obstacle.new()
	o.id = _next_id
	_next_id += 1
	o.type = type
	o.lane = lane
	o.variant = rng.randi_range(0, 99)
	match type:
		T.LOW:
			o.s0 = s - 0.4
			o.s1 = s + 0.4
			o.top = 0.9
			o.half_w = 0.9
		T.HIGH:
			o.s0 = s - 0.25
			o.s1 = s + 0.25
			o.y0 = 0.8
			o.top = 2.9
			o.half_w = 0.95
		T.BLOCK:
			o.s0 = s - 0.8
			o.s1 = s + 0.8
			o.top = 2.6
			o.half_w = 0.95
		T.VAN:
			o.s0 = s
			o.s1 = s + length
			o.top = Rules.VAN_TOP
			o.half_w = 0.95
		T.CUCUMBER:
			o.s0 = s - 0.3
			o.s1 = s + 0.3
			o.top = 0.35
			o.half_w = 0.3
	obstacles.append(o)
	return o


func _fish_at(lane: int, s: float, y: float) -> void:
	var f := Rules.Fish.new()
	f.s = s
	f.x = lane * Rules.LANE
	f.y = y
	fish.append(f)


func _fish_line(lane: int, a: float, b: float, y := 0.55) -> void:
	var gap := 1.7 + Rules.speed_at(a) * 0.03
	var n := int((b - a) / gap)
	for i in n + 1:
		_fish_at(lane, a + i * gap, y)


## Fish that follow the path of a jump over something at s.
func _fish_arc(lane: int, s: float) -> void:
	var v := Rules.speed_at(s)
	for k in range(-2, 3):
		var t := k * 0.1
		_fish_at(lane, s + t * v, 0.6 + Rules.JUMP_HEIGHT - 0.5 * Rules.GRAVITY * t * t)


func _safe_obstacle(s: float) -> void:
	if _chance(0.5):
		_add(T.LOW, safe, s)
		if _chance(0.6):
			_fish_arc(safe, s)
	else:
		_add(T.HIGH, safe, s)
		if _chance(0.6):
			_fish_line(safe, s - 1.8, s + 2.0, 0.35)


## Dodge, then jump, then slide, one at a time.
func _easy_start() -> void:
	_fish_line(0, 26.0, 40.0)
	_add(T.BLOCK, 0, FIRST_OBSTACLE)
	_fish_line(-1, 54.0, 66.0)
	for lane in range(-1, 2):
		_add(T.LOW, lane, 86.0)
	_fish_arc(-1, 86.0)
	for lane in range(-1, 2):
		_add(T.HIGH, lane, 110.0)
	_fish_line(-1, 107.0, 113.0, 0.35)
	safe = -1
	head = EASY_END


func _segment() -> void:
	var weights := {
		"rows": 40.0,
		"vans": 30.0,
		"wall": 11.0,
		"cucumbers": 11.0,
		"roofs": 8.0 if head > 350.0 else 0.0,
	}
	weights[_last_kind] = weights.get(_last_kind, 0.0) * 0.45
	var total := 0.0
	for k: String in weights:
		total += weights[k]
	var pick := rng.randf() * total
	var kind := "rows"
	for k: String in weights:
		pick -= weights[k]
		if pick <= 0.0:
			kind = k
			break
	_last_kind = kind
	match kind:
		"vans": _vans()
		"wall": _wall()
		"cucumbers": _cucumbers()
		"roofs": _roofs()
		_: _rows()
	_sort_tail()


## Obstacles are added lane by lane, so put the newest ones back in order.
func _sort_tail() -> void:
	obstacles.sort_custom(func(a: Rules.Obstacle, b: Rules.Obstacle) -> bool: return a.s1 < b.s1)
	fish.sort_custom(func(a: Rules.Fish, b: Rules.Fish) -> bool: return a.s < b.s)


func _move_safe(p: float) -> void:
	if _chance(p):
		safe = clampi(safe + (1 if _chance(0.5) else -1), -1, 1)


func _rows() -> void:
	var hard := clampf(head / 3000.0, 0.0, 1.0)
	for i in rng.randi_range(3, 5):
		var from := head
		var s := head + _gap()
		_move_safe(0.7)
		var filled := 0
		for lane in range(-1, 2):
			if lane == safe:
				continue
			var r := rng.randf()
			if r < 0.42 + 0.2 * hard:
				_add(T.BLOCK, lane, s)
				filled += 1
			elif r < 0.62 + 0.15 * hard:
				_add(T.LOW, lane, s)
				filled += 1
			elif r < 0.8 + 0.12 * hard:
				_add(T.HIGH, lane, s)
				filled += 1
		if filled == 0 or _chance(0.35 + 0.3 * hard):
			_safe_obstacle(s)
		elif _chance(0.65):
			_fish_line(safe, from + (s - from) * 0.45, s + 2.0)
		head = s


func _vans() -> void:
	var start := head + _gap()
	var v := Rules.speed_at(start)
	var end := start
	var lanes: Array[int] = []
	for lane in range(-1, 2):
		if lane != safe:
			lanes.append(lane)
	if _chance(0.35):
		var drop := rng.randi_range(0, 1)
		_add(T.BLOCK, lanes[drop], start + rng.randf_range(0.0, 0.4) * v)
		lanes.remove_at(drop)
	for lane in lanes:
		var count := clampi(roundi(v * rng.randf_range(0.9, 1.7) / VAN_LEN), 2, 7)
		var s0 := start + rng.randf_range(0.0, 0.35) * v
		var o := _add(T.VAN, lane, s0, count * VAN_LEN)
		if _chance(0.5):
			o.ramp = Rules.RAMP_LEN
			_fish_line(lane, s0 + 1.5, o.s1 - 1.5, Rules.VAN_TOP + 0.55)
		end = maxf(end, o.s1)
	var length := end - start
	var s := start + length * 0.35
	_safe_obstacle(s)
	if length > v * 1.35:
		_safe_obstacle(s + v * maxf(row_time(s), 0.7))
	head = end + v * 0.35


## Vans in every lane: the ramp is the only way.
func _roofs() -> void:
	var start := head + _gap() + Rules.RAMP_LEN
	var v := Rules.speed_at(start)
	var end := start
	for lane in range(-1, 2):
		var count := clampi(roundi(v * rng.randf_range(1.2, 1.9) / VAN_LEN), 3, 8)
		var o := _add(T.VAN, lane, start, count * VAN_LEN)
		if lane == safe:
			o.ramp = Rules.RAMP_LEN
			_fish_line(lane, start - 3.0, start - 3.0, 1.4)
		if lane == safe or _chance(0.4):
			_fish_line(lane, start + 2.0, o.s1 - 1.5, Rules.VAN_TOP + 0.55)
		end = maxf(end, o.s1)
	head = end + v * 0.4


func _wall() -> void:
	var s := head + _gap()
	var all := T.LOW if _chance(0.5) else T.HIGH
	var mixed := _chance(0.4)
	for lane in range(-1, 2):
		var type := all
		if mixed and lane != safe:
			type = T.HIGH if all == T.LOW else T.LOW
		_add(type, lane, s)
	if all == T.LOW:
		_fish_arc(safe, s)
	else:
		_fish_line(safe, s - 1.8, s + 2.0, 0.35)
	head = s


func _cucumbers() -> void:
	for i in rng.randi_range(3, 5):
		var from := head
		var s := head + _gap()
		_move_safe(0.9)
		for lane in range(-1, 2):
			if lane != safe and _chance(0.8):
				_add(T.CUCUMBER, lane, s + rng.randf_range(-0.6, 0.6))
		_fish_line(safe, from + (s - from) * 0.45, s + 1.0)
		head = s
