shader_type canvas_item;
// Red ink spikes that push in from the edges when Dr. Cone is close.
uniform float amount = 0.0;
uniform float frame = 0.0;
float h(float n) { return fract(sin(n * 91.7) * 43758.5453); }
void fragment() {
	vec2 p = (UV - 0.5) * 2.0;
	float a = atan(p.y, p.x) / 6.28318 * 64.0, id = floor(a), f = abs(fract(a) - 0.5) * 2.0;
	float edge = pow(pow(abs(p.x), 5.0) + pow(abs(p.y), 5.0), 0.2);
	float start = 1.06 - amount * (0.16 + 0.22 * h(id + frame * 7.0));
	float d = edge - start - f * 0.12;
	vec3 c = mix(vec3(0.89, 0.09, 0.23), vec3(0.09, 0.04, 0.13), smoothstep(0.07, 0.08, d));
	COLOR = vec4(c, smoothstep(0.0, 0.01, d) * step(0.02, amount));
}
