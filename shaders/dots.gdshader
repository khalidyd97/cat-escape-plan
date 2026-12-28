shader_type canvas_item;
// Printed manga dots, bigger towards the lower right.
uniform vec4 ink : source_color = vec4(1.0, 0.56, 0.69, 1.0);
uniform vec2 size = vec2(100.0);
uniform float strong = 0.8;
void fragment() {
	vec2 p = UV * size;
	vec2 q = mat2(vec2(0.707, 0.707), vec2(-0.707, 0.707)) * p / 13.0;
	float far = clamp(UV.x * 0.45 + UV.y * 0.75 - 0.42, 0.0, 1.0);
	float d = length(fract(q) - 0.5), r = far * 0.62, w = fwidth(q.x);
	COLOR = vec4(ink.rgb, ink.a * strong * (1.0 - smoothstep(r - w, r + w, d)) * step(0.02, r));
}
