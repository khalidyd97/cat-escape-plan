shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
// Glass the way it is drawn: a pale tint and two hard streaks.
uniform float streaks = 1.0;
uniform float tint = 0.14;
void fragment() {
	float a = fract((UV.x * 0.9 - UV.y * 0.5) * streaks + 0.35);
	float s = step(0.10, a) - step(0.22, a) + step(0.26, a) - step(0.30, a);
	ALBEDO = mix(vec3(0.62, 0.88, 1.0), vec3(1.0), s);
	ALPHA = mix(tint, 0.55, s);
}
