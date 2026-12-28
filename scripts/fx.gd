extends CanvasLayer
## Drawn effects over the picture: ink lines around the scenery, speed lines, impact frames, sweat drops.

const Burst = preload("res://scripts/burst.gd")
const Models = preload("res://scripts/models.gd")

var speed := 0.0             # steady speed lines, 0..1
var clear := 0.85            # how much of the middle stays free of lines
var centre := Vector2(0.5, 0.42)
var sweat: Burst
var _boost := 0.0
var _boost_clear := 0.6
var _impact := 0.0
var _clock := 0.0
var _lines: ColorRect
var _flash: ColorRect


func setup(cam: Camera3D, world: Node3D) -> void:
	layer = 0
	var q := MeshInstance3D.new()
	q.mesh = QuadMesh.new()
	(q.mesh as QuadMesh).size = Vector2(2, 2)
	q.extra_cull_margin = 16000.0
	var ink := ShaderMaterial.new()
	ink.shader = load("res://shaders/lines.gdshader")
	ink.render_priority = -100
	q.material_override = ink
	q.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	cam.add_child(q)
	q.position.z = -1.0
	_flash = _sheet("impact")
	_flash.visible = false
	_lines = _sheet("speed_lines")
	sweat = Burst.new()
	sweat.setup(Models._square("drop"))
	sweat.gravity = 9.0
	sweat.floor_y = -99.0
	world.add_child(sweat)


func _sheet(shader: String) -> ColorRect:
	var r := ColorRect.new()
	r.set_anchors_preset(Control.PRESET_FULL_RECT)
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/%s.gdshader" % shader)
	r.material = m
	add_child(r)
	return r


## Many lines for a moment, for a big feeling.
func rush(amount: float, free := 0.6) -> void:
	_boost = maxf(_boost, amount)
	_boost_clear = free


## Ink and paper only, for a few frames.
func impact(seconds := 0.08) -> void:
	_impact = seconds


func sweat_from(pos: Vector3, along: float, count := 5) -> void:
	for i in count:
		var a := lerpf(-1.2, 1.2, float(i) / maxi(count - 1, 1))
		sweat.throw(pos, Vector3(sin(a) * 2.6, 2.6 + cos(a) * 1.2, along), 0.26, 0.55)


func update(dt: float) -> void:
	_clock += dt
	sweat.update(dt)
	_boost = move_toward(_boost, 0.0, dt * 1.6)
	_impact = maxf(0.0, _impact - dt)
	_flash.visible = _impact > 0.0
	var m: ShaderMaterial = _lines.material
	var total := maxf(speed, _boost)
	_lines.visible = total > 0.02
	m.set_shader_parameter("amount", total)
	m.set_shader_parameter("free", lerpf(clear, _boost_clear, clampf(_boost * 1.5, 0.0, 1.0)))
	m.set_shader_parameter("centre", centre)
	m.set_shader_parameter("frame", floorf(_clock * 14.0))
	m.set_shader_parameter("ink", Color(0.10, 0.03, 0.14) if _impact > 0.0 else Color(1.0, 0.98, 0.95))
