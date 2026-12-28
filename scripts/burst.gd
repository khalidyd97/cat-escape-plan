extends MultiMeshInstance3D
## A small pool of flying bits: glass, dust or sparkles.

const MAX := 72

var gravity := 14.0
var grow := false           # dust swells and breaks up instead of shrinking
var floor_y := 0.03
var _bits: Array[Dictionary] = []


func setup(mesh: Mesh) -> void:
	multimesh = MultiMesh.new()
	multimesh.transform_format = MultiMesh.TRANSFORM_3D
	multimesh.use_custom_data = true
	multimesh.mesh = mesh
	multimesh.instance_count = MAX
	multimesh.visible_instance_count = 0
	custom_aabb = AABB(Vector3(-200, -50, -9000), Vector3(400, 100, 18000))
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


func throw(pos: Vector3, vel: Vector3, size: float, life: float) -> void:
	if _bits.size() >= MAX:
		_bits.pop_front()
	_bits.append({"p": pos, "v": vel, "size": size, "life": life, "full": life,
		"seed": randf(), "axis": Vector3(randf() - 0.5, randf() - 0.5, randf() - 0.5).normalized(), "a": randf() * TAU, "spin": randf_range(4.0, 14.0)})


func shift(z: float) -> void:
	for b in _bits:
		b.p.z += z


func clear() -> void:
	_bits.clear()
	multimesh.visible_instance_count = 0


func update(dt: float) -> void:
	var i := 0
	while i < _bits.size():
		var b := _bits[i]
		b.life -= dt
		if b.life <= 0.0:
			_bits.remove_at(i)
			continue
		b.v.y -= gravity * dt
		b.p += b.v * dt
		if b.p.y < floor_y and gravity > 0.0:
			b.p.y = floor_y
			b.v = Vector3(b.v.x * 0.55, -b.v.y * 0.35, b.v.z * 0.55)
			b.spin *= 0.5
		b.a += b.spin * dt
		var age: float = 1.0 - b.life / b.full
		var s: float = b.size * (lerpf(0.4, 1.0, sqrt(age)) if grow else minf(1.0, b.life / (b.full * 0.45)))
		multimesh.set_instance_custom_data(i, Color(age, b.seed, 0, 0))
		multimesh.set_instance_transform(i, Transform3D(Basis(b.axis, b.a).scaled(Vector3(s, s, s)), b.p))
		i += 1
	multimesh.visible_instance_count = _bits.size()
