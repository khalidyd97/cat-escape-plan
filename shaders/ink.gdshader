shader_type spatial;
render_mode unshaded, cull_front, shadows_disabled;
// Ink line around a shape: a slightly fatter dark copy, seen from inside.
uniform vec3 ink : source_color = vec3(0.10, 0.05, 0.14);
uniform vec3 chest_at = vec3(0.0);
uniform vec3 hips_at = vec3(0.0);
uniform float plump = 0.0;
uniform float width = 3.2;          // pixels on a 1280 high picture

void vertex() {
	VERTEX += NORMAL * plump * smoothstep(0.30, 0.16, min(distance(VERTEX, chest_at), distance(VERTEX, hips_at)));
	vec4 p = PROJECTION_MATRIX * MODELVIEW_MATRIX * vec4(VERTEX, 1.0);
	vec3 n = normalize(MODELVIEW_NORMAL_MATRIX * NORMAL);
	vec2 d = (PROJECTION_MATRIX * vec4(n, 0.0)).xy * VIEWPORT_SIZE;
	d = normalize(d + vec2(1e-6));
	float near = clamp(5.5 / p.w, 0.25, 1.7);
	p.xy += d * length(n.xy) * width * near * (VIEWPORT_SIZE.y / 1280.0) * 2.0 / VIEWPORT_SIZE * p.w;
	POSITION = p;
}

void fragment() { ALBEDO = ink; }
