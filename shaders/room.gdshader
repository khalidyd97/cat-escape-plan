shader_type spatial;
render_mode unshaded, shadows_disabled, cull_disabled;
// The vet's room: the soft light baked in Blender is cut into three flat tones.
uniform sampler2D paint : source_color, filter_linear_mipmap_anisotropic, hint_default_white;
uniform sampler2D tone : filter_linear, hint_default_white;
uniform vec3 tint : source_color = vec3(1.0);
uniform vec3 shade : source_color = vec3(0.76, 0.70, 0.95);
uniform vec3 deep : source_color = vec3(0.55, 0.48, 0.80);
uniform float glow = 0.0;

void fragment() {
	float t = texture(tone, UV2).r, w = fwidth(t) + 0.006;
	vec3 k = mix(deep, shade, smoothstep(0.11 - w, 0.11 + w, t));
	k = mix(k, vec3(1.0), smoothstep(0.31 - w, 0.31 + w, t));
	ALBEDO = texture(paint, UV).rgb * tint * mix(k, vec3(1.0), glow);
}
