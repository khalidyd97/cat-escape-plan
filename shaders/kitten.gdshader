shader_type spatial;
render_mode ambient_light_disabled, specular_disabled;
// Biscuit: every colour, stripe and line of the face is drawn here, so it stays sharp at any size.
// UV.xy and UV2.x = place on the resting cat (head: from the middle of the head). See tools/build_kitten.py for COLOR.
uniform vec3 fur : source_color = vec3(1.0, 0.62, 0.22);
uniform vec3 stripe : source_color = vec3(0.90, 0.38, 0.10);
uniform vec3 cream : source_color = vec3(1.0, 0.96, 0.88);
uniform vec3 pink : source_color = vec3(1.0, 0.62, 0.64);
uniform vec3 shade : source_color = vec3(0.88, 0.66, 0.76);
uniform float shock = 0.0;
uniform float fierce = 0.0;
uniform float sad = 0.0;
uniform float shut = 0.0;
uniform float dizzy = 0.0;
uniform float open = 0.0;       // mouth
uniform float clock = 0.0;
uniform vec2 gaze = vec2(0.0);

const vec3 INK = vec3(0.10, 0.025, 0.035);
varying float edge;

float egg(vec2 p, vec2 r) { return (length(p / r) - 1.0) * min(r.x, r.y); }
float over(float d, float w) { return 1.0 - smoothstep(-w, w, d); }
// a brush mark from a to b, thick in the middle
float mark(vec2 p, vec2 a, vec2 b, float r) {
	vec2 d = b - a;
	float t = clamp(dot(p - a, d) / dot(d, d), 0.0, 1.0);
	return length(p - a - d * t) - r * sqrt(max(1.0 - abs(t * 2.0 - 1.0) * 0.92, 0.0));
}

void fragment() {
	vec3 q = vec3(UV - 0.5, UV2.x - 0.5);
	vec3 c = fur;
	float w = fwidth(q.y) * 0.75 + 0.0003;
	float flat_ = 0.0;
	if (COLOR.b > 0.5) {
		vec2 p = vec2(abs(q.x), q.y);
		float s = sign(q.x);
		float front = step(q.z, -0.045);
		// stripes: three on the forehead, two on each cheek, bars behind
		float m = min(mark(p, vec2(0.0, 0.075), vec2(0.0, 0.155), 0.0125), mark(p, vec2(0.040, 0.090), vec2(0.052, 0.150), 0.0105));
		m = min(m, min(mark(p, vec2(0.150, -0.018), vec2(0.225, -0.010), 0.0105), mark(p, vec2(0.148, -0.056), vec2(0.220, -0.066), 0.0095)));
		float back = min(mark(vec2(p.x, q.y), vec2(-0.12, 0.085), vec2(0.12, 0.085), 0.018), mark(vec2(p.x, q.y), vec2(-0.13, 0.020), vec2(0.13, 0.020), 0.018));
		c = mix(c, stripe, over(q.z < 0.03 ? m : back, w));
		// cream muzzle and chin
		float mz = min(egg(p - vec2(0.040, -0.082), vec2(0.056, 0.042)), egg(p - vec2(0.0, -0.112), vec2(0.105, 0.052)));
		mz = min(mz, mark(p, vec2(0.0, -0.05), vec2(0.0, 0.020), 0.015));
		c = mix(c, cream, over(mz, w) * front);
		// inside of the ears
		c = mix(c, pink, smoothstep(0.46, 0.54, COLOR.r));
		if (q.z < -0.03) {
			// rosy cheeks
			c = mix(c, vec3(1.0, 0.46, 0.42), over(egg(p - vec2(0.128, -0.058), vec2(0.026, 0.014)), 0.006) * 0.6);
			// --- eyes: x grows away from the nose
			vec2 e = p - vec2(0.080, -0.004);
			vec2 r = vec2(0.047, 0.054) * (1.0 + shock * 0.10);
			float shape = egg(e, r);
			float slant = fierce * 0.55 - sad * 0.50;
			float lid = e.y - (r.y * (1.02 - 0.34 * fierce * 0.8 - 0.30 * sad) + e.x * slant);
			float eye = max(shape, lid);
			float closed = step(0.55, shut);
			if (dizzy > 0.5) {
				float ring = fract(length(e) * 52.0 - atan(e.y, e.x * s) / 6.28318 + clock * 1.3);
				float sw = over(abs(ring - 0.5) - 0.17, fwidth(length(e) * 52.0)) * over(egg(e, vec2(0.046)), w);
				c = mix(c, INK, sw);
				flat_ = max(flat_, sw);
			} else if (closed > 0.5) {
				float line = max(abs(egg(e - vec2(0.0, 0.022), vec2(0.043, 0.040))) - 0.0042, e.y + 0.004);
				c = mix(c, INK, over(line, w));
				flat_ = max(flat_, over(line, w));
			} else {
				vec3 k = mix(vec3(0.78, 0.82, 0.96), vec3(1.0), 1.0 - smoothstep(0.018, 0.022, lid + 0.030));
				vec2 i = vec2(q.x - s * 0.077, q.y + 0.006) - gaze * vec2(0.010, 0.012);
				i.x += shock * 0.0012 * sin(clock * 60.0);
				vec2 ir = mix(vec2(0.0385, 0.0470), vec2(0.0225, 0.0265), shock);
				float iris = egg(i, ir);
				float up = i.y / ir.y;
				vec3 ic = mix(vec3(0.70, 1.0, 0.36), vec3(0.08, 0.60, 0.36), smoothstep(-0.85, 0.35, up));
				ic = mix(ic, vec3(0.02, 0.26, 0.24), smoothstep(0.30, 0.42, up));
				ic = mix(ic, vec3(0.92, 1.0, 0.62), over(egg(i - vec2(0.0, -0.60) * ir, ir * vec2(0.50, 0.22)), w * 1.5) * 0.85);
				ic = mix(ic, vec3(0.02, 0.05, 0.08), over(egg(i - vec2(0.0, 0.06) * ir, ir * mix(vec2(0.46, 0.60), vec2(0.42, 0.46), shock)), w));
				ic = mix(vec3(0.02, 0.12, 0.12), ic, over(iris + 0.0035, w));
				k = mix(k, ic, over(iris, w));
				k = mix(k, vec3(1.0), over(egg(i - vec2(-0.36, 0.42) * ir, ir * vec2(0.34, 0.31)), w));
				k = mix(k, vec3(1.0), over(egg(i - vec2(0.42, -0.40) * ir, ir * vec2(0.17, 0.16)), w));
				// tears stand in the lower half
				float water = e.y + 0.024 - sin(e.x * 130.0 + clock * 5.0) * 0.0025;
				k = mix(k, mix(vec3(0.66, 0.90, 1.0), vec3(1.0), over(abs(water) - 0.0022, w)), over(water, w) * 0.8 * step(0.5, sad));
				float inside = over(eye, w);
				c = mix(c, k, inside);
				// thick upper line that ends in a point, thin line below
				float top = max(max(egg(e - vec2(0.002, 0.002), r + vec2(0.006, 0.0075)), lid - 0.0085), -eye);
				top = max(top, -e.y + 0.004 - e.x * 0.35);
				float tip = max(mark(e, vec2(0.034, 0.022 - fierce * 0.004), vec2(0.066, 0.034 + slant * 0.03), 0.0060), -eye);
				float low = max(abs(shape) - 0.0014, e.y + 0.010);
				float line = max(over(min(top, tip), w), over(low, w));
				c = mix(c, INK, line * (1.0 - inside * step(0.0, -shape - 0.002)));
				flat_ = max(flat_, max(inside, line));
			}
			// small brows show the mood
			vec2 b = p - vec2(0.078, 0.074 + shock * 0.012);
			b.y -= b.x * (fierce * 0.45 - sad * 0.65 - shock * 0.35);
			float brow = over(mark(b, vec2(-0.016, 0.0), vec2(0.016, 0.0), 0.0052), w) * max(max(shock, sad), smoothstep(0.35, 0.7, fierce));
			c = mix(c, stripe * 0.62, brow);
			// nose and mouth
			vec2 n = p - vec2(0.0, -0.046);
			float nose = max(egg(n, vec2(0.0165, 0.0105)), n.x * 0.75 - n.y * 0.6 - 0.0125);
			c = mix(c, vec3(0.96, 0.36, 0.42), over(nose, w));
			c = mix(c, vec3(1.0, 0.80, 0.82), over(egg(q.xy - vec2(-0.005, -0.0415), vec2(0.0045, 0.0022)), w));
			vec2 u = p - vec2(0.0165, -0.066);
			float smile = max(abs(length(u) - 0.0165) - 0.0019, u.y);
			smile = min(smile, max(p.x - 0.0017, max(-q.y - 0.068, q.y + 0.054)));
			float o = clamp(open, 0.0, 1.0);
			vec2 t = p - vec2(0.0, -0.0775);
			float hole = max(egg(t, vec2(0.0205 + shock * 0.006, 0.004 + o * 0.036)), t.y - 0.002);
			vec3 mc = mix(vec3(0.50, 0.07, 0.12), vec3(1.0, 0.50, 0.52), over(egg(t - vec2(0.0, -0.012 - o * 0.022), vec2(0.015, 0.012)), w));
			mc = mix(mc, vec3(1.0), over(max(abs(p.x - 0.0125) * 2.2 + (-0.077 - q.y) - 0.0085, -0.09 - q.y), w));
			float has = step(0.08, o);
			c = mix(c, mc, over(hole, w) * has);
			c = mix(c, INK, over(abs(hole) - 0.0014, w) * has);
			c = mix(c, INK, over(smile, w));
			flat_ = max(flat_, max(over(smile, w), over(hole, w) * has));
		}
	} else if (COLOR.g > 0.02) {
		// tail: rings and a cream tip
		float g = COLOR.g;
		float a = 0.008 * sin(q.x * 160.0);
		c = mix(c, stripe, step(0.18, g) * step(abs(fract((g + a) * 6.2) - 0.5), 0.20) * step(g, 0.80));
		c = mix(c, cream, smoothstep(0.835, 0.845, g + 0.018 * sin(atan(q.x, q.z - 0.68) * 5.0)));
	} else {
		// back stripes: wedges that get thin on the way down
		float down = clamp((0.575 - q.y) / 0.19, 0.0, 1.0);
		float z = q.z + 0.02 * abs(q.x) / 0.1;
		float band = abs(fract(z * 9.2 + 0.25) - 0.5) / 9.2;
		float leg = step(q.y, 0.36);
		c = mix(c, stripe, over(band - 0.0170 * (1.0 - down), w) * (1.0 - leg) * step(-0.27, q.z));
		c = mix(c, stripe, over(abs(q.x) - 0.012, w) * step(0.5, q.y) * step(-0.27, q.z));
		// bars on the outside of the legs
		float outer = smoothstep(0.085, 0.10, abs(q.x));
		c = mix(c, stripe, outer * over(abs(fract(q.y * 15.0 + 0.2) - 0.5) / 15.0 - 0.0085, w) * step(0.13, q.y) * leg);
		// cream chest, belly and socks
		float bib = min(egg(vec2(q.x, q.y - 0.385), vec2(0.074, 0.115)) + max(q.z + 0.20, 0.0), max(egg(vec2(q.x, q.y - 0.30), vec2(0.075, 0.085)), q.z - 0.30));
		c = mix(c, cream, over(bib, w));
		float zig = 0.006 * abs(fract((q.x + q.z) * 30.0) - 0.5) * 4.0;
		c = mix(c, cream, over(q.y - 0.082 - zig, w));
		// toes
		float cx = abs(q.x) - (q.z < 0.0 ? 0.069 : 0.119);
		float zf = q.z < 0.0 ? -0.318 : 0.212;
		c = mix(c, INK, over(abs(abs(cx) - 0.0145) - 0.0016, w) * step(q.z, zf) * step(q.y, 0.040));
	}
	// the face and the inside of the ears stay clear of shade, as in a drawing
	edge = COLOR.b > 0.5 ? mix(0.10, -0.42, smoothstep(0.0, -0.10, q.z)) : 0.10;
	edge = mix(edge, -1.2, step(0.5, COLOR.r));
	ALBEDO = c * (vec3(1.0) - shade) * (1.0 - flat_);
	EMISSION = mix(c * shade, c, flat_);
	vec3 upv = (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz;
	float f = 1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0);
	EMISSION += (1.0 - flat_) * step(0.64, f * (0.55 + 0.6 * clamp(dot(NORMAL, upv) + 0.3, 0.0, 1.0))) * mix(c, vec3(1.0, 0.92, 0.75), 0.6) * 0.18;
}

void light() {
	vec3 from = normalize(LIGHT * 0.45 + vec3(-0.45, 0.65, 0.75));
	float n = dot(NORMAL, from), w = fwidth(n) + 0.012;
	DIFFUSE_LIGHT += smoothstep(edge - w, edge + w, n);
}
