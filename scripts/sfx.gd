extends Node
## All sounds are made by code when the game starts. No audio files.

const RATE := 22050

var enabled := true
var _bank := {}
var _voices: Array[AudioStreamPlayer] = []
var _next := 0
var _noise := RandomNumberGenerator.new()


func _ready() -> void:
	_noise.seed = 5
	for i in 10:
		var p := AudioStreamPlayer.new()
		add_child(p)
		_voices.append(p)
	_bank.jump = _wav(_sweep(0.17, 320.0, 760.0, 0.4))
	_bank.lane = _wav(_swish(0.09, 0.16))
	_bank.slide = _wav(_swish(0.32, 0.32))
	_bank.land = _wav(_sweep(0.1, 150.0, 60.0, 0.5))
	_bank.fish = _wav(_pluck([880.0, 1320.0], 0.05, 0.22, 0.34))
	_bank.whisker = _wav(_pluck([1046.5, 1568.0, 2093.0], 0.055, 0.3, 0.34))
	_bank.record = _wav(_pluck([523.3, 659.3, 784.0, 1046.5, 1318.5], 0.1, 0.5, 0.36))
	_bank.click = _wav(_sweep(0.06, 520.0, 340.0, 0.35))
	_bank.stumble = _wav(_mix(_sweep(0.3, 300.0, 90.0, 0.5), _swish(0.2, 0.3)))
	_bank.crash = _wav(_clang(0.6))
	_bank.glass = _wav(_glass(1.0))
	_bank.pop = _wav(_sweep(0.12, 900.0, 180.0, 0.55))
	_bank.meow = _wav(_voice(0.55, [430.0, 720.0, 690.0, 420.0], [[320, 2100], [800, 1900], [850, 1300], [420, 900]], 0.6, 0.0))
	_bank.yowl = _wav(_voice(0.8, [600.0, 980.0, 900.0, 860.0, 480.0], [[500, 2300], [950, 2000], [1000, 1700], [900, 1400], [450, 900]], 0.75, 0.05))
	_bank.scare = _wav(_mix(_voice(0.32, [700.0, 1250.0, 980.0], [[600, 2300], [1000, 2400], [900, 1900]], 0.7, 0.1), _swish(0.32, 0.35)))
	_bank.shout = _wav(_voice(0.85, [170.0, 235.0, 190.0, 260.0, 215.0, 150.0], [[420, 1000], [720, 1250], [380, 1900], [760, 1200], [500, 900], [400, 800]], 0.7, 0.04, 5.0))
	_bank.fail = _wav(_trombone())


func play(what: String, pitch := 1.0, volume := 0.0) -> void:
	if not enabled or not _bank.has(what):
		return
	var p := _voices[_next]
	_next = (_next + 1) % _voices.size()
	p.stream = _bank[what]
	p.pitch_scale = pitch
	p.volume_db = volume
	p.play()


func _wav(samples: PackedFloat32Array) -> AudioStreamWAV:
	var bytes := PackedByteArray()
	bytes.resize(samples.size() * 2)
	for i in samples.size():
		bytes.encode_s16(i * 2, int(clampf(samples[i], -1.0, 1.0) * 32000.0))
	var w := AudioStreamWAV.new()
	w.format = AudioStreamWAV.FORMAT_16_BITS
	w.mix_rate = RATE
	w.data = bytes
	return w


func _blank(seconds: float) -> PackedFloat32Array:
	var a := PackedFloat32Array()
	a.resize(int(seconds * RATE))
	return a


func _mix(a: PackedFloat32Array, b: PackedFloat32Array) -> PackedFloat32Array:
	var out := a if a.size() >= b.size() else b
	var other := b if a.size() >= b.size() else a
	for i in other.size():
		out[i] += other[i]
	return out


func _sweep(seconds: float, from: float, to: float, volume: float) -> PackedFloat32Array:
	var a := _blank(seconds)
	var phase := 0.0
	for i in a.size():
		var t := float(i) / a.size()
		phase += TAU * lerpf(from, to, t) / RATE
		a[i] = (sin(phase) + 0.25 * sin(phase * 2.0)) * volume * sin(PI * sqrt(t))
	return a


func _swish(seconds: float, volume: float) -> PackedFloat32Array:
	var a := _blank(seconds)
	var low := 0.0
	var low2 := 0.0
	for i in a.size():
		var t := float(i) / a.size()
		var k := 0.12 + 0.3 * sin(PI * t)
		low += (_noise.randf_range(-1.0, 1.0) - low) * k
		low2 += (low - low2) * 0.1
		a[i] = (low - low2) * volume * sin(PI * t) * 1.6
	return a


func _pluck(notes: Array, gap: float, tail: float, volume: float) -> PackedFloat32Array:
	var a := _blank(gap * (notes.size() - 1) + tail)
	for n in notes.size():
		var start := int(n * gap * RATE)
		var f: float = notes[n]
		for i in range(start, mini(a.size(), start + int(tail * RATE))):
			var t := float(i - start) / RATE
			var fade := exp(-t * 16.0) * minf(1.0, t * 400.0)
			a[i] += (sin(TAU * f * t) + 0.35 * sin(TAU * f * 2.0 * t) + 0.12 * sin(TAU * f * 3.0 * t)) * fade * volume
	return a


func _clang(seconds: float) -> PackedFloat32Array:
	var a := _blank(seconds)
	var parts := [[212.0, 1.0, 9.0], [347.0, 0.7, 8.0], [531.0, 0.6, 7.0], [823.0, 0.45, 10.0], [1287.0, 0.3, 13.0], [2011.0, 0.2, 18.0]]
	for i in a.size():
		var t := float(i) / RATE
		var v := _noise.randf_range(-1.0, 1.0) * exp(-t * 40.0) * 0.8
		for p: Array in parts:
			v += sin(TAU * p[0] * t) * p[1] * exp(-t * p[2])
		a[i] = v * 0.3
	return a


func _glass(seconds: float) -> PackedFloat32Array:
	var a := _blank(seconds)
	for i in mini(a.size(), int(0.16 * RATE)):
		var t := float(i) / RATE
		a[i] = _noise.randf_range(-1.0, 1.0) * exp(-t * 26.0) * 0.55
	for n in 26:
		var start := int(_noise.randf() * _noise.randf() * (seconds - 0.2) * RATE)
		var f := _noise.randf_range(1900.0, 6200.0)
		var v := _noise.randf_range(0.05, 0.16)
		for i in range(start, mini(a.size(), start + int(0.2 * RATE))):
			var t := float(i - start) / RATE
			a[i] += sin(TAU * f * t) * exp(-t * 28.0) * v
	return a


## A buzzing throat sound pushed through two moving mouth shapes.
func _voice(seconds: float, notes: Array, mouths: Array, volume: float, rough: float, syllables := 0.0) -> PackedFloat32Array:
	var a := _blank(seconds)
	var phase := 0.0
	var l1 := 0.0
	var b1 := 0.0
	var l2 := 0.0
	var b2 := 0.0
	for i in a.size():
		var t := float(i) / a.size()
		var at := t * (notes.size() - 1)
		var j := mini(int(at), notes.size() - 2)
		var k := smoothstep(0.0, 1.0, at - j)
		var f: float = lerpf(notes[j], notes[j + 1], k) * (1.0 + 0.015 * sin(TAU * 6.0 * t * seconds))
		phase = fmod(phase + f / RATE, 1.0)
		var src := (phase * 2.0 - 1.0) * 0.6 + _noise.randf_range(-1.0, 1.0) * rough
		var f1: float = lerpf(mouths[j][0], mouths[j + 1][0], k)
		var f2: float = lerpf(mouths[j][1], mouths[j + 1][1], k)
		var c1 := 2.0 * sin(PI * f1 / RATE)
		l1 += c1 * b1
		b1 += c1 * (src - l1 - 0.22 * b1)
		var c2 := 2.0 * sin(PI * f2 / RATE)
		l2 += c2 * b2
		b2 += c2 * (src - l2 - 0.18 * b2)
		var env := minf(1.0, t * 12.0) * minf(1.0, (1.0 - t) * 5.0)
		if syllables > 0.0:
			env *= 0.35 + 0.65 * absf(sin(PI * syllables * t))
		a[i] = tanh((b1 * 0.5 + b2 * 0.3) * 1.2) * env * volume
	return a


func _trombone() -> PackedFloat32Array:
	var notes := [[0.0, 0.26, 311.1], [0.3, 0.26, 293.7], [0.6, 0.26, 277.2], [0.9, 0.85, 261.6]]
	var a := _blank(1.8)
	for n: Array in notes:
		var phase := 0.0
		var low := 0.0
		var count := int(n[1] * RATE)
		var start := int(n[0] * RATE)
		for i in count:
			var t := float(i) / count
			var wob := 1.0 + (0.02 * sin(TAU * 5.5 * i / RATE) if n[1] > 0.5 else 0.0)
			phase = fmod(phase + n[2] * wob / RATE, 1.0)
			low += ((phase * 2.0 - 1.0) - low) * (0.08 + 0.12 * sin(PI * t))
			a[start + i] = low * 0.5 * minf(1.0, t * 14.0) * minf(1.0, (1.0 - t) * 6.0)
	return a
