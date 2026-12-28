extends RefCounted
## One run: the runner, the track, stumbles, fish and score.
## The game reads `events` to play sounds and effects.

const Rules = preload("res://scripts/rules.gd")
const Track = preload("res://scripts/track.gd")

const STUMBLE_TIME := 5.0
const FISH_POINTS := 5
const WHISKER_POINTS := 25

var track: Track
var runner := Rules.Runner.new()
var time := 0.0
var fish_count := 0
var whiskers := 0
var jumps := 0
var slides := 0
var stumble_left := 0.0
var caught := false
var caught_by := -1
var events: Array[Dictionary] = []

var _near: Array[Rules.Obstacle] = []
var _near_until := -1.0
var _safe_left := 0.0


func _init(p_seed: int) -> void:
	track = Track.new(p_seed)
	track.ensure(200.0)


func score() -> int:
	return int(maxf(runner.s, 0.0)) + fish_count * FISH_POINTS + whiskers * WHISKER_POINTS


func act(action: int) -> void:
	if caught:
		return
	if Rules.act(runner, action):
		match action:
			Rules.Action.JUMP:
				jumps += 1
				events.append({"type": "jump"})
			Rules.Action.SLIDE:
				slides += 1
				events.append({"type": "slide"})
			_:
				events.append({"type": "lane"})


func step() -> void:
	if caught:
		return
	time += Rules.TICK
	stumble_left = maxf(0.0, stumble_left - Rules.TICK)
	_safe_left = maxf(0.0, _safe_left - Rules.TICK)
	if runner.s >= _near_until:
		_refresh_near()
	var hit := Rules.step(runner, _near, Rules.TICK)
	if runner.landed:
		events.append({"type": "land"})
	match hit:
		Rules.Hit.CRASH:
			_catch(runner.hit.type, "crash")
			return
		Rules.Hit.SIDE:
			_stumble(runner.hit)
		Rules.Hit.SCARE:
			runner.hit.gone = true
			_stumble(runner.hit)
	_check_whiskers()
	_collect_fish()


func _refresh_near() -> void:
	_near_until = runner.s + 4.0
	track.ensure(runner.s + 200.0)
	track.forget_before(runner.s - 14.0)
	_near.clear()
	for o in track.obstacles:
		if o.s0 - o.ramp < runner.s + 10.0 and o.s1 > runner.s - 2.0:
			_near.append(o)


func _stumble(o: Rules.Obstacle) -> void:
	if _safe_left > 0.0:
		return
	if stumble_left > 0.0:
		_catch(o.type, "stumble")
		return
	stumble_left = STUMBLE_TIME
	_safe_left = 0.5
	events.append({"type": "scare" if o.type == Rules.Type.CUCUMBER else "stumble", "obstacle": o})


func _catch(by: int, how: String) -> void:
	caught = true
	caught_by = by
	events.append({"type": "caught", "how": how, "by": by})


## A whisker is a dodge that only just worked.
func _check_whiskers() -> void:
	for o in _near:
		if o.checked or runner.s + Rules.HALF_LEN < o.s0:
			continue
		o.checked = true
		if o.gone or o.type == Rules.Type.CUCUMBER:
			continue
		var gap := absf(runner.x - o.lane * Rules.LANE) - o.half_w - Rules.HALF_W
		var close := false
		if gap >= -0.35 and gap < 0.45:
			close = runner.lane != o.lane and runner.y < o.top
		elif gap < 0.0 and o.type == Rules.Type.LOW:
			close = runner.vy > 0.0 and runner.y < o.top + 0.45
		elif gap < 0.0 and o.type == Rules.Type.HIGH:
			close = runner.slide > Rules.SLIDE_TIME - 0.1
		if close:
			whiskers += 1
			events.append({"type": "whisker"})


func _collect_fish() -> void:
	for f in track.fish:
		if f.s > runner.s + 0.8:
			break
		if f.taken or f.s < runner.s - 0.8:
			continue
		if absf(f.x - runner.x) < 0.85 and absf(f.y - runner.y - 0.45) < 0.95:
			f.taken = true
			fish_count += 1
			events.append({"type": "fish", "x": f.x, "y": f.y, "s": f.s})
