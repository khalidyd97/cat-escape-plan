shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled;
// A drawn sweat drop, always upright.
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]) * mat4(vec4(length(MODEL_MATRIX[0]), 0, 0, 0), vec4(0, length(MODEL_MATRIX[1]), 0, 0), vec4(0, 0, 1, 0), vec4(0, 0, 0, 1));
}
void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float t = clamp((p.y + 0.9) / 1.3, 0.0, 1.0);
	float d = p.y < 0.4 ? abs(p.x) - 0.45 * t * t * (1.6 - 0.6 * t) : length((p - vec2(0.0, 0.4)) / vec2(0.45, 0.45)) * 0.45 - 0.45;
	if (d > 0.0 || p.y < -0.9) discard;
	vec3 c = mix(vec3(0.55, 0.85, 1.0), vec3(1.0), step(length(p - vec2(-0.14, 0.42)), 0.13));
	ALBEDO = mix(c, vec3(0.12, 0.10, 0.35), smoothstep(-0.12, -0.10, d));
}
