extends RefCounted
## Finds a way to survive a track, using the real game rules.
## Used by the fairness test and by the automatic player in the other tests.

const Rules = preload("res://scripts/rules.gd")
const ORDER: Array[int] = [Rules.Action.RIGHT, Rules.Action.LEFT, Rules.Action.SLIDE, Rules.Action.JUMP, Rules.Action.NONE]

var explored := 0
var furthest := 0.0
var _buckets := {}
const BUCKET := 6.0


## `pad` makes obstacles longer, so the plan keeps a safe distance.
func load_track(obstacles: Array[Rules.Obstacle], pad := 0.0) -> void:
	_buckets.clear()
	for real in obstacles:
		if real.gone:
			continue
		var o := real
		if pad > 0.0 and real.type != Rules.Type.VAN:
			o = Rules.Obstacle.new()
			for key: String in ["type", "lane", "y0", "top", "half_w"]:
				o.set(key, real.get(key))
			o.s0 = real.s0 - pad
			o.s1 = real.s1 + pad
		for b in range(int((o.s0 - o.ramp - 2.0) / BUCKET), int((o.s1 + 2.0) / BUCKET) + 1):
			if not _buckets.has(b):
				var list: Array[Rules.Obstacle] = []
				_buckets[b] = list
			_buckets[b].append(o)


func _near(s: float) -> Array[Rules.Obstacle]:
	var b := int(s / BUCKET)
	if _buckets.has(b):
		return _buckets[b]
	var none: Array[Rules.Obstacle] = []
	return none


## Returns the list of actions (one per decision), or [-1] if there is no way.
func search(start: Rules.Runner, goal_s: float, ticks: int, max_nodes := 4000000) -> Array[int]:
	explored = 0
	furthest = start.s
	var seen := {}
	var stack: Array = []
	var path: Array[int] = []
	for a in ORDER:
		stack.append([start, a, 0])
	while not stack.is_empty():
		var item: Array = stack.pop_back()
		var from: Rules.Runner = item[0]
		var action: int = item[1]
		var depth: int = item[2]
		path.resize(depth)
		var r := from.copy()
		if action != Rules.Action.NONE:
			var lane := r.lane
			Rules.act(r, action)
			if (action == Rules.Action.LEFT or action == Rules.Action.RIGHT) and lane == r.lane:
				continue
		explored += 1
		if explored > max_nodes:
			break
		var ok := true
		for i in ticks:
			if Rules.step(r, _near(r.s), Rules.TICK) != Rules.Hit.NONE:
				ok = false
				break
		if not ok:
			continue
		path.append(action)
		furthest = maxf(furthest, r.s)
		if r.s >= goal_s:
			return path
		var key := depth
		key = key * 3 + r.lane + 1
		key = key * 32 + int((r.x + 2.3) * 6.0)
		key = key * 64 + int((r.y + 0.1) * 10.0)
		key = key * 64 + int((r.vy + 26.0) * 0.8)
		key = key * 16 + int(r.slide * 20.0)
		key = key * 2 + int(r.slide_queued)
		if seen.has(key):
			continue
		seen[key] = true
		for a in ORDER:
			stack.append([r, a, depth + 1])
	return [-1]
