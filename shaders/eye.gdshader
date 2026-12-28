shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled;
// Biscuit's drawn eye, on a small patch that follows the face. UV 0..1, x = towards the nose at 0.
uniform float shock : hint_range(0.0, 1.0) = 0.0;   // tiny pupil in a wide white eye
uniform float fierce : hint_range(0.0, 1.0) = 0.6;  // slanted upper lid
uniform float sad : hint_range(0.0, 1.0) = 0.0;     // lids hang outside, tears gather
uniform float shut : hint_range(0.0, 1.0) = 0.0;    // blink
uniform float dizzy : hint_range(0.0, 1.0) = 0.0;   // spiral
uniform float clock = 0.0;
uniform vec2 gaze = vec2(0.0);
uniform float day = 1.0;

float blob(vec2 p, vec2 r) { return length(p / r) - 1.0; }

void fragment() {
	vec2 p = (UV - 0.5) * 2.0;                    // x: nose -1 .. ear +1, y: up -1
	float slant = fierce * 0.42 - sad * 0.26;
	float lid = -0.66 - shock * 0.20 + (-p.x * 0.62 + 0.30) * slant * 1.5 - sad * 0.06;
	lid = mix(lid, 0.62, shut);
	float shape = blob(p - vec2(0.0, 0.02), vec2(0.72, 0.82));
	float open = max(shape, (lid - p.y) * 1.6);
	float lash = max(blob(p - vec2(0.03, -0.03), vec2(0.86, 0.93)), -open);
	lash = max(lash, p.y - 0.30 - 0.25 * p.x);
	float wing = max(max(blob(p - vec2(0.70, -0.42), vec2(0.30, 0.24)), p.y + 0.30 - 0.0), -open);
	float w = fwidth(p.x) * 1.5;
	vec3 c = mix(vec3(0.80, 0.82, 0.95), vec3(1.0), smoothstep(-0.52, -0.46, p.y - lid * 0.35));
	vec2 q = p - vec2(-0.10, 0.06) - gaze * 0.22;
	float iris = blob(q, mix(vec2(0.50, 0.68), vec2(0.20, 0.23), shock));
	vec3 ic = mix(vec3(0.05, 0.36, 0.22), vec3(0.62, 0.95, 0.25), smoothstep(-0.35, 0.55, q.y));
	ic = mix(ic, vec3(0.03, 0.14, 0.12), smoothstep(-0.16, -0.12, iris) * (1.0 - shock));
	float pupil = blob(q, mix(vec2(0.15, 0.46), vec2(0.10, 0.12), shock));
	ic = mix(vec3(0.03, 0.03, 0.07), ic, smoothstep(-0.05, 0.08, pupil));
	c = mix(ic, c, smoothstep(0.0, w * 2.0, iris));
	float g1 = blob(q - vec2(-0.20, -0.26) * (1.0 - shock * 0.5), vec2(0.15, 0.19) * (1.0 - shock * 0.45));
	float g2 = blob(q - vec2(0.20, 0.30) * (1.0 - shock * 0.5), vec2(0.08, 0.10) * (1.0 - shock * 0.4));
	c = mix(vec3(1.0), c, smoothstep(-0.08, 0.08, min(g1, g2)));
	// tears: a wobbling line of water with a bright edge
	float water = p.y - 0.36 - sin(p.x * 6.0 + clock * 5.0) * 0.05 - (1.0 - sad) * 2.0;
	c = mix(c, mix(vec3(0.62, 0.86, 1.0), vec3(1.0), step(abs(water), 0.05)), step(0.0, water + 0.05) * 0.85);
	float turn = fract(length(p) * 2.6 - atan(p.y, p.x) / 6.28318 + clock * 1.3);
	c = mix(c, mix(vec3(0.10, 0.04, 0.10), vec3(1.0), smoothstep(0.30, 0.36, turn) - smoothstep(0.92, 0.98, turn)), step(0.5, dizzy));
	float line = blob(p - vec2(0.0, 0.03), vec2(0.78, 0.89));
	c = mix(c, vec3(0.10, 0.04, 0.10), smoothstep(-w, w, open));
	float inside = min(min(open, max(lash, (lid - 0.27 - p.y))), max(line, lid - p.y));
	if (min(inside, max(wing, lid - 0.40 - p.y)) > 0.0) discard;
	ALBEDO = c * day;
}
