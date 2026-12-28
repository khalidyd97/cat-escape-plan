shader_type canvas_item;
// Title letters: two colours with a hard edge and a bright band.
uniform vec4 top : source_color = vec4(1.0);
uniform vec4 low : source_color = vec4(1.0);
uniform float tall = 100.0;
varying vec2 at;
void vertex() { at = VERTEX / tall; }
void fragment() {
	float y = at.y + at.x * 0.10;
	vec3 c = mix(top.rgb, low.rgb, smoothstep(0.60, 0.61, y));
	c = mix(c, mix(top.rgb, low.rgb, 0.5), smoothstep(0.50, 0.51, y) - smoothstep(0.60, 0.61, y));
	COLOR = vec4(c, COLOR.a);
}
