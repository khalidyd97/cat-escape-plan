extends RefCounted
## Movement and collision rules. No graphics here, so tests can run them fast.
## Distance along the alley is "s" (metres). Lanes are -1, 0, 1.

const LANE := 2.2
const TICK := 1.0 / 120.0

const SPEED_START := 14.0
const SPEED_TOP := 28.0
const SPEED_RAMP := 3500.0

const LANE_TIME := 0.16
const JUMP_HEIGHT := 2.0
const JUMP_TIME := 0.62
const GRAVITY := 8.0 * JUMP_HEIGHT / (JUMP_TIME * JUMP_TIME)
const JUMP_SPEED := 4.0 * JUMP_HEIGHT / JUMP_TIME
const FAST_DROP := 24.0
const SLIDE_TIME := 0.62
const JUMP_BUFFER := 0.16

const STAND_H := 1.1
const SLIDE_H := 0.5
const HALF_LEN := 0.4
const HALF_W := 0.32

const VAN_TOP := 2.4
const RAMP_LEN := 4.5
const STEP_UP := 0.35

enum Type { LOW, HIGH, BLOCK, VAN, CUCUMBER }
enum Action { NONE, LEFT, RIGHT, JUMP, SLIDE }
enum Hit { NONE, CRASH, SIDE, SCARE }


class Obstacle:
	var id := 0
	var type := 0
	var lane := 0
	var s0 := 0.0
	var s1 := 0.0
	var y0 := 0.0
	var top := 0.0
	var half_w := 0.0
	var ramp := 0.0
	var variant := 0
	var gone := false
	var checked := false


class Fish:
	var s := 0.0
	var x := 0.0
	var y := 0.0
	var taken := false


class Runner:
	var s := 0.0
	var x := 0.0
	var y := 0.0
	var vy := 0.0
	var lane := 0
	var grounded := true
	var slide := 0.0
	var jump_buffer := 0.0
	var slide_queued := false
	var landed := false
	var hit: Obstacle = null

	func copy() -> Runner:
		var r := Runner.new()
		r.s = s
		r.x = x
		r.y = y
		r.vy = vy
		r.lane = lane
		r.grounded = grounded
		r.slide = slide
		r.jump_buffer = jump_buffer
		r.slide_queued = slide_queued
		return r


static func speed_at(s: float) -> float:
	return SPEED_START + (SPEED_TOP - SPEED_START) * (1.0 - exp(-maxf(s, 0.0) / SPEED_RAMP))


## Returns true if the action did something visible right away.
static func act(r: Runner, action: int) -> bool:
	match action:
		Action.LEFT:
			if r.lane > -1:
				r.lane -= 1
				return true
		Action.RIGHT:
			if r.lane < 1:
				r.lane += 1
				return true
		Action.JUMP:
			if r.grounded:
				_jump(r)
				return true
			r.jump_buffer = JUMP_BUFFER
		Action.SLIDE:
			if r.grounded:
				r.slide = SLIDE_TIME
			else:
				r.vy = -FAST_DROP
				r.slide_queued = true
				r.jump_buffer = 0.0
			return true
	return false


static func _jump(r: Runner) -> void:
	r.grounded = false
	r.vy = JUMP_SPEED
	r.slide = 0.0
	r.jump_buffer = 0.0
	r.slide_queued = false


## Height of the surface under the runner: the road, a ramp, or a van roof.
static func ground_at(x: float, s: float, y: float, near: Array[Obstacle]) -> float:
	var g := 0.0
	for o in near:
		if o.type != Type.VAN or o.gone:
			continue
		if s < o.s0 - o.ramp or s > o.s1 or absf(x - o.lane * LANE) > o.half_w + 0.15:
			continue
		var t := surface_top(o, s)
		if y >= t - STEP_UP:
			g = maxf(g, t)
	return g


static func surface_top(o: Obstacle, s: float) -> float:
	if o.ramp > 0.0 and s < o.s0:
		return o.top * maxf(0.0, s - (o.s0 - o.ramp)) / o.ramp
	return o.top


## Moves the runner by one tick. Returns a Hit value; the obstacle is in r.hit.
static func step(r: Runner, near: Array[Obstacle], dt: float) -> int:
	var old_s := r.s
	var old_x := r.x
	var old_y := r.y
	r.landed = false
	r.hit = null
	r.s += speed_at(r.s) * dt
	r.x = move_toward(r.x, r.lane * LANE, LANE / LANE_TIME * dt)
	r.jump_buffer = maxf(0.0, r.jump_buffer - dt)
	r.slide = maxf(0.0, r.slide - dt)

	var g := ground_at(r.x, r.s, old_y, near)
	if r.grounded:
		if g < r.y - 0.3:
			r.grounded = false
			r.vy = 0.0
		else:
			r.y = g
	if not r.grounded:
		r.vy -= GRAVITY * dt
		r.y += r.vy * dt
		if r.vy <= 0.0 and r.y <= g:
			r.y = g
			r.vy = 0.0
			r.grounded = true
			r.landed = true
			if r.jump_buffer > 0.0:
				_jump(r)
			elif r.slide_queued:
				r.slide = SLIDE_TIME
			r.slide_queued = false

	var h := SLIDE_H if r.slide > 0.0 else STAND_H
	for o in near:
		if o.gone:
			continue
		var front := o.s0 - o.ramp
		if r.s + HALF_LEN <= front or r.s - HALF_LEN >= o.s1:
			continue
		var ox := o.lane * LANE
		var reach := o.half_w + HALF_W
		var dx := absf(r.x - ox)
		if dx >= reach:
			continue
		var clearance := STEP_UP if o.type == Type.VAN else 0.08
		if r.y >= surface_top(o, r.s) - clearance or r.y + h <= o.y0:
			continue
		r.hit = o
		if o.type == Type.CUCUMBER:
			return Hit.SCARE
		if old_s + HALF_LEN > front and absf(old_x - ox) >= reach:
			# Bumped into the side: bounce back to the lane we came from.
			r.x = old_x
			r.lane = clampi(o.lane + (1 if old_x > ox else -1), -1, 1)
			return Hit.SIDE
		if r.lane != o.lane and dx > reach - 0.35:
			# Almost out of the way already. Forgive the corner.
			r.hit = null
			continue
		return Hit.CRASH
	return Hit.NONE
