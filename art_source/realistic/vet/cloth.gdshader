shader_type spatial;
render_mode cull_disabled;
// White coat: folds from the picture, a fine weave on top, soft light on the edges like real cotton,
// and sunlight that shines through the loose part below the belt.

uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D orm_map : filter_linear_mipmap;
uniform sampler2D weave_map : hint_normal, filter_linear_mipmap;
uniform float weave_scale = 16.0;
uniform float weave = 0.35;
uniform float fold = 1.2;

void fragment() {
	vec3 c = texture(albedo_map, UV).rgb;
	vec3 orm = texture(orm_map, UV).rgb;
	vec3 n = texture(normal_map, UV).xyz;
	n.xy = n.xy * 2.0 - 1.0;
	n.xy *= fold;
	n.xy += (texture(weave_map, UV * weave_scale).xy * 2.0 - 1.0) * weave;
	NORMAL_MAP = vec3(n.xy * 0.5 + 0.5, n.z);
	// the part that hangs free: front and back below the belt
	float middle = step(0.34, UV.x) * step(UV.x, 0.66);
	float loose = middle * max(smoothstep(0.17, 0.06, UV.y), smoothstep(0.74, 0.86, UV.y));
	float rim = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	if (!FRONT_FACING) {
		c *= 0.72;
	}
	ALBEDO = c + rim * 0.06;
	AO = orm.r;
	AO_LIGHT_AFFECT = 0.25;
	ROUGHNESS = 0.92;
	SPECULAR = 0.25;
	BACKLIGHT = c * vec3(0.42, 0.36, 0.30) * loose;
}
