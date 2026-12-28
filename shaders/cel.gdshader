shader_type spatial;
render_mode ambient_light_disabled, specular_disabled, cull_disabled;
// Flat anime shading: a lit tone and a cool shade tone with a sharp edge between them.

uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic, hint_default_white;
uniform sampler2D glow_paint : source_color, hint_default_black, filter_linear_mipmap;
uniform vec3 tint : source_color = vec3(1.0);
uniform vec3 shade : source_color = vec3(0.60, 0.50, 0.80);
uniform float edge = 0.12;          // where light turns into shade
uniform float rim = 0.0;            // thin bright edge
uniform float shine = 0.0;          // hard highlight
uniform float glow = 0.0;
uniform float round_face = 0.0;     // shade the head like a ball, so noses and wrinkles make no dirty shadows
uniform vec3 head_at = vec3(0.0);
uniform float actor = 0.0;           // characters: lit from the viewer's upper left and free of street shadows
uniform float uv_scale = 1.0;
uniform vec3 chest_at = vec3(0.0);
uniform vec3 hips_at = vec3(0.0);
uniform float plump = 0.0;           // metres of extra body around chest and hips
uniform float haze = 1.0;
uniform vec3 haze_near : source_color = vec3(0.93, 0.66, 0.78);

uniform vec4 thin = vec4(9.0);         // the patch of paint used by cables: u from, v from, u to, v to

varying vec3 ball;

void vertex() {
	// Cables are thinner than a dot of the shadow map. Thicker in the shadow only, they draw a clean line.
	if (IN_SHADOW_PASS && UV.x > thin.x && UV.y > thin.y && UV.x < thin.z && UV.y < thin.w) VERTEX += NORMAL * 0.028;
	VERTEX += NORMAL * plump * smoothstep(0.30, 0.16, min(distance(VERTEX, chest_at), distance(VERTEX, hips_at)));
	ball = normalize(VERTEX - head_at + vec3(1e-5));
	NORMAL = normalize(mix(NORMAL, ball, round_face));
}

void fragment() {
	vec4 p = texture(paint, UV * uv_scale);
	vec3 c = p.rgb * tint;
	if (!FRONT_FACING) NORMAL = -NORMAL;
	float far = clamp((-VERTEX.z - 22.0) / 95.0, 0.0, 1.0) * 0.85 * haze;
	ALBEDO = c * (1.0 - far);
	vec3 g = texture(glow_paint, UV).rgb * glow;
	EMISSION = mix(c * shade + g, haze_near, far);
	// a rim where the shape turns away, only on its sunny upper side
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	float f = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	EMISSION += rim * step(0.62, f * (0.55 + 0.6 * clamp(dot(NORMAL, up) + 0.3, 0.0, 1.0))) * mix(c, vec3(1.0, 0.9, 0.75), 0.6) * 0.5;
}

void light() {
	vec3 from = normalize(mix(LIGHT, LIGHT * 0.45 + vec3(-0.45, 0.65, 0.75), actor));
	float n = dot(NORMAL, from);
	float w = fwidth(n) + 0.015;
	float lit = smoothstep(edge - w, edge + w, n) * max(smoothstep(0.42, 0.58, ATTENUATION), actor);
	vec3 h = normalize(from + VIEW);
	float s = step(0.965, dot(NORMAL, h)) * shine;
	DIFFUSE_LIGHT += lit * (vec3(1.0) - shade + s * vec3(0.8));
}
