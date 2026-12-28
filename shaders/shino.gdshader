shader_type spatial;
render_mode ambient_light_disabled, specular_disabled, cull_disabled;
// Shino: painted colours with one sharp edge between light and shade.
// Vertex colour: red = skin, green = always lit (the face, as it is drawn in anime).
uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic;
uniform vec3 cloth_shade : source_color = vec3(0.64, 0.58, 0.86);
uniform vec3 skin_shade : source_color = vec3(0.90, 0.66, 0.72);
uniform float edge = 0.10;
uniform float rim = 0.0;
uniform float shine = 0.0;      // the bright ring on anime hair
uniform float bright = 1.0;
uniform float cut = 0.45;
uniform vec3 head_at = vec3(0.0);

varying vec3 ball;

void vertex() {
	ball = (MODELVIEW_MATRIX * vec4(VERTEX - head_at, 0.0)).xyz;
}

void fragment() {
	vec4 p = texture(paint, UV);
	if (p.a < cut) discard;
	if (!FRONT_FACING) NORMAL = -NORMAL;
	vec3 c = p.rgb * bright;
	vec3 shade = mix(mix(cloth_shade, skin_shade, COLOR.r), vec3(1.0), COLOR.g);
	vec3 up = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	if (shine > 0.0) {
		float h = dot(normalize(ball), up);
		float zig = 0.035 * abs(fract(UV.x * 34.0) - 0.5);
		c += shine * vec3(0.30, 0.36, 0.55) * step(abs(h - 0.50 + zig), 0.045) * step(0.25, dot(NORMAL, VIEW));
	}
	ALBEDO = c * (vec3(1.0) - shade);
	EMISSION = c * shade;
	float f = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	EMISSION += rim * (1.0 - COLOR.g) * step(0.62, f * (0.55 + 0.6 * clamp(dot(NORMAL, up) + 0.3, 0.0, 1.0))) * mix(c, vec3(1.0, 0.85, 0.75), 0.5) * 0.45;
}

void light() {
	vec3 from = normalize(LIGHT * 0.45 + vec3(-0.45, 0.65, 0.75));   // like every character: from the viewer's upper left
	float n = dot(NORMAL, from), w = fwidth(n) + 0.015;
	DIFFUSE_LIGHT += smoothstep(edge - w, edge + w, n);
}
