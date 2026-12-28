shader_type canvas_item;
// Impact frame: for a moment the whole picture is only ink and paper.
uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform float amount = 1.0;
uniform vec3 paper : source_color = vec3(1.0, 0.97, 0.90);
uniform vec3 ink : source_color = vec3(0.10, 0.03, 0.14);
void fragment() {
	vec3 c = texture(screen, SCREEN_UV).rgb;
	float l = dot(c, vec3(0.35, 0.50, 0.15));
	COLOR = vec4(mix(ink, paper, smoothstep(0.50, 0.53, l)), amount);
}
