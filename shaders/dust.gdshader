shader_type spatial;
render_mode unshaded, depth_draw_never, shadows_disabled, cull_disabled;
// A drawn puff of dust: a few round lumps with an ink edge, breaking up as it gets old.
varying flat vec2 own;      // age 0..1 and a random number, from burst.gd

void vertex() {
	own = INSTANCE_CUSTOM.xy;
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]) * mat4(vec4(length(MODEL_MATRIX[0]), 0, 0, 0), vec4(0, length(MODEL_MATRIX[1]), 0, 0), vec4(0, 0, 1, 0), vec4(0, 0, 0, 1));
}

void fragment() {
	float age = own.x, seed = own.y;
	vec2 p = (UV - 0.5) * 2.0;
	float d = 9.0, hole = 9.0;
	for (int i = 0; i < 7; i++) {
		float k = float(i) + seed * 7.0;
		vec2 c = vec2(sin(k * 2.4), cos(k * 2.4)) * (0.30 + 0.18 * fract(k * 0.37));
		c.y = c.y * 0.6 + 0.12;
		d = min(d, length(p - c) - (0.24 + 0.14 * fract(k * 0.71)));
	}
	// it breaks up from the top until only a thin sickle is left
	hole = length(p - vec2(0.12 * sin(seed * 40.0), -0.55 + 0.35 * age)) - 1.25 * smoothstep(0.35, 1.0, age);
	if (age > 0.35) d = max(d, -hole);
	float w = fwidth(p.x);
	if (d > 0.0) discard;
	vec3 lit = vec3(1.0, 0.95, 0.88), sh = vec3(0.86, 0.72, 0.84);
	vec3 c = mix(lit, sh, smoothstep(-0.02, 0.02, p.y - 0.12 + p.x * 0.3));
	ALBEDO = mix(c, vec3(0.32, 0.18, 0.34), smoothstep(-0.055, -0.045, d));
}
