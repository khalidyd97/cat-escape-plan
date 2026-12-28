shader_type canvas_item;
// Drawn speed lines that shoot out from a point and change 14 times a second.
uniform float amount = 0.5;
uniform vec2 centre = vec2(0.5, 0.42);
uniform float free = 0.62;     // how much of the middle stays clear
uniform vec4 ink : source_color = vec4(1.0, 0.98, 0.95, 1.0);
uniform float frame = 0.0;     // set from code, so pictures are repeatable
float h(float n) { return fract(sin(n * 127.1) * 43758.5453); }
void fragment() {
	vec2 p = (UV - centre) * vec2(0.8, 1.0) * 2.0;
	float a = atan(p.y, p.x) / 6.28318 * 150.0, r = length(p);
	float id = floor(a), f = abs(fract(a) - 0.5);
	float k = h(id + frame * 13.0);
	float start = free + h(id * 3.1 + frame) * 0.55;
	float thick = 0.42 * clamp((r - start) * 1.6, 0.0, 1.0) * k;
	COLOR = vec4(ink.rgb, step(0.60, k) * smoothstep(0.0, 0.06, thick - f) * amount);
}
