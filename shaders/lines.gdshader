shader_type spatial;
render_mode unshaded, depth_test_disabled, depth_draw_never, fog_disabled, shadows_disabled;
// Ink lines for the scenery: dark where the distance jumps from one pixel to the next.
uniform sampler2D depth : hint_depth_texture, filter_nearest, repeat_disable;
uniform vec3 ink : source_color = vec3(0.16, 0.08, 0.20);
uniform float strength = 0.85;

void vertex() { POSITION = vec4(VERTEX.xy, 1.0, 1.0); }

float dist(vec2 uv, mat4 inv) {
	vec4 v = inv * vec4(uv * 2.0 - 1.0, texture(depth, uv).r, 1.0);
	return -v.z / v.w;
}

void fragment() {
	vec2 px = max(1.0, VIEWPORT_SIZE.y / 1000.0) / VIEWPORT_SIZE;
	float c = dist(SCREEN_UV, INV_PROJECTION_MATRIX);
	float l = dist(SCREEN_UV - vec2(px.x, 0.0), INV_PROJECTION_MATRIX);
	float r = dist(SCREEN_UV + vec2(px.x, 0.0), INV_PROJECTION_MATRIX);
	float u = dist(SCREEN_UV - vec2(0.0, px.y), INV_PROJECTION_MATRIX);
	float d = dist(SCREEN_UV + vec2(0.0, px.y), INV_PROJECTION_MATRIX);
	// 1/distance is straight on flat surfaces, so only real edges and folds are left.
	float e = abs(1.0 / l + 1.0 / r - 2.0 / c) + abs(1.0 / u + 1.0 / d - 2.0 / c);
	e *= c;
	ALBEDO = ink;
	ALPHA = smoothstep(0.012, 0.035, e) * strength * clamp(1.15 - c / 62.0, 0.0, 1.0);
}
