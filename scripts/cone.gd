extends RefCounted
## The Cone of Shame: clear plastic, seam, rivets and a soft blue collar edge.
## The narrow end is at the origin (the neck), the open end points to -z.

const NECK := 0.15
const RIM := 0.43
const LENGTH := 0.36

static var _mesh: ArrayMesh


static func make() -> MeshInstance3D:
	if _mesh == null:
		_mesh = ArrayMesh.new()
		_wall()
		_ring(RIM, -LENGTH, 0.007, _solid(Color(0.86, 0.93, 1.0), 0.25))
		_ring(NECK, 0.0, 0.014, _solid(Color(0.05, 0.22, 0.5), 0.75))
		for i in 3:
			_ring(0.011, -0.07 - i * 0.1, 0.006, _solid(Color(0.9, 0.9, 0.92), 0.3), Vector3(0, lerpf(NECK, RIM, (0.07 + i * 0.1) / LENGTH) + 0.004, 0))
	var mi := MeshInstance3D.new()
	mi.mesh = _mesh
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mi


static func _solid(c: Color, rough: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = rough
	return m


static func _wall() -> void:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var n := 48
	var slope := atan2(RIM - NECK, LENGTH)
	for i in n + 3: # a little overlap makes the seam
		var a := i * TAU / n
		var lift := 0.006 if i > n - 1 else 0.0
		var d := Vector3(sin(a), cos(a), 0)
		st.set_normal((d * cos(slope) + Vector3(0, 0, 1) * sin(slope)).normalized())
		st.set_uv(Vector2(float(i) / n, 0))
		st.add_vertex(d * (NECK + lift))
		st.set_normal((d * cos(slope) + Vector3(0, 0, 1) * sin(slope)).normalized())
		st.set_uv(Vector2(float(i) / n, 1))
		st.add_vertex(d * (RIM + lift) + Vector3(0, 0, -LENGTH))
	for i in n + 2:
		for k: int in [0, 1, 2, 2, 1, 3]:
			st.add_index(i * 2 + k)
	st.generate_tangents()
	st.commit(_mesh)
	var m := ShaderMaterial.new()
	m.shader = Shader.new()
	m.shader.code = "shader_type spatial;
render_mode cull_disabled, depth_draw_never, blend_mix;
// Clear plastic: nearly invisible face on, milky at the edges.
void fragment() {
	vec3 n = FRONT_FACING ? NORMAL : -NORMAL;
	NORMAL = n;
	float f = pow(1.0 - clamp(abs(dot(n, VIEW)), 0.0, 1.0), 2.2);
	ALBEDO = vec3(0.80, 0.90, 0.98);
	ROUGHNESS = 0.12;
	SPECULAR = 0.6;
	ALPHA = mix(0.17, 0.72, f);
	EMISSION = vec3(0.10, 0.13, 0.16) * (0.4 + f);
}"
	_mesh.surface_set_material(_mesh.get_surface_count() - 1, m)


static func _ring(radius: float, z: float, thick: float, mat: Material, at := Vector3.ZERO) -> void:
	var t := TorusMesh.new()
	t.inner_radius = maxf(radius - thick, 0.001)
	t.outer_radius = radius + thick
	t.rings = 40 if radius > 0.05 else 10
	t.ring_segments = 8
	var st := SurfaceTool.new()
	st.append_from(t, 0, Transform3D(Basis(Vector3.RIGHT, PI / 2), at + Vector3(0, 0, z)))
	st.commit(_mesh)
	_mesh.surface_set_material(_mesh.get_surface_count() - 1, mat)
