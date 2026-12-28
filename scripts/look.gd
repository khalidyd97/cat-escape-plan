extends RefCounted
## The anime look: painted textures, two-tone shading and ink lines.

const CEL := preload("res://shaders/cel.gdshader")
const INK := preload("res://shaders/ink.gdshader")


## A flat-shaded material. `paint` is a picture in res://art, ink = line width (0 = none).
static func cel(paint := "", ink := 0.0, extra := {}) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = CEL
	if paint != "":
		m.set_shader_parameter("paint", load("res://assets/art/%s.png" % paint))
	for k: String in extra:
		m.set_shader_parameter(k, extra[k])
	if ink > 0.0:
		var i := ShaderMaterial.new()
		i.shader = INK
		i.set_shader_parameter("width", ink)
		m.next_pass = i
	return m


## A loose mesh made of simple tapered shapes: spikes, locks of hair, ears.
## Each spike: [from, to, radius, bend]
static func spikes(list: Array, sides := 7) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := 0
	for s: Array in list:
		var a: Vector3 = s[0]
		var b: Vector3 = s[1]
		var along := (b - a).normalized()
		var side := along.cross(Vector3.UP if absf(along.y) < 0.9 else Vector3.RIGHT).normalized()
		var up := side.cross(along)
		const STEPS := 6
		for i in STEPS + 1:
			var t := float(i) / STEPS
			var mid := a.lerp(b, t) + (s[3] as Vector3) * sin(t * PI)
			var r: float = s[2] * (1.0 - t * t) * (1.0 if i > 0 else 0.8) + 0.0004
			for k in sides:
				var d := side * cos(k * TAU / sides) + up * sin(k * TAU / sides) * 0.6
				st.set_normal((d + along * 0.35).normalized())
				st.set_uv(Vector2(0.5, 0.5))
				st.add_vertex(mid + d * r)
		for i in STEPS:
			for k in sides:
				var p := n + i * sides + k
				var q := n + i * sides + (k + 1) % sides
				for x: int in [p, q, p + sides, q, q + sides, p + sides]:
					st.add_index(x)
		n += (STEPS + 1) * sides
	return st.commit()


## Paints a Cone of Shame made by cone.gd.
static func clear_cone(c: MeshInstance3D) -> void:
	c.set_surface_override_material(0, _plastic())
	for i in range(1, c.mesh.get_surface_count()):
		c.set_surface_override_material(i, cel("", 2.4, {"tint": Color(0.93, 0.98, 1.0) if i != 2 else Color(0.10, 0.35, 0.85)}))


## Clear plastic the way it is drawn: a pale tint and hard streaks of light.
static func _plastic() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = Shader.new()
	m.shader.code = "shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
void fragment() {
	float a = fract(UV.x * 3.0 + UV.y * 0.05);
	float streak = step(0.10, a) - step(0.17, a) + step(0.20, a) - step(0.225, a);
	ALBEDO = mix(vec3(0.62, 0.88, 1.0), vec3(1.0), streak);
	ALPHA = mix(0.20, 0.75, streak);
}"
	return m
