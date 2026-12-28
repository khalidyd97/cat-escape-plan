shader_type spatial;
// Skin: light wraps softly around it and turns red at the edge of the shadow, with an oily shine and pores.

uniform sampler2D albedo_map : source_color, filter_linear_mipmap_anisotropic;
uniform sampler2D normal_map : hint_normal, filter_linear_mipmap_anisotropic;
uniform sampler2D orm_map : filter_linear_mipmap;
uniform vec3 tint : source_color = vec3(1.0);
uniform float relief = 1.0;

void fragment() {
	vec3 orm = texture(orm_map, UV).rgb;
	ALBEDO = texture(albedo_map, UV).rgb * tint;
	NORMAL_MAP = texture(normal_map, UV).xyz;
	NORMAL_MAP_DEPTH = relief;
	AO = orm.r;
	AO_LIGHT_AFFECT = 0.3;
	ROUGHNESS = clamp(orm.g, 0.3, 1.0);
	SPECULAR = 0.42;
}

void light() {
	float d = dot(NORMAL, LIGHT);
	const vec3 wrap = vec3(0.34, 0.14, 0.08);
	vec3 soft = clamp((vec3(d) + wrap) / ((1.0 + wrap) * (1.0 + wrap)), 0.0, 1.0);
	DIFFUSE_LIGHT += soft * LIGHT_COLOR * ATTENUATION / PI;
	// shine (GGX)
	vec3 h = normalize(LIGHT + VIEW);
	float nl = clamp(d, 0.0, 1.0);
	float nv = max(dot(NORMAL, VIEW), 0.05);
	float nh = clamp(dot(NORMAL, h), 0.0, 1.0);
	float a = ROUGHNESS * ROUGHNESS;
	float k = nh * nh * (a * a - 1.0) + 1.0;
	float dist = a * a / (PI * k * k);
	float f = 0.03 + 0.97 * pow(1.0 - clamp(dot(LIGHT, h), 0.0, 1.0), 5.0);
	float vis = 0.25 / mix(nl * nv, 1.0, a * 0.5 + 0.1);
	SPECULAR_LIGHT += dist * f * vis * nl * LIGHT_COLOR * ATTENUATION * SPECULAR_AMOUNT;
}
