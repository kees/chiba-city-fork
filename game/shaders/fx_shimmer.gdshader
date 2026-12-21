// SPDX-License-Identifier: Apache-2.0
// Wet ground: what is already drawn inside a quad (corners c0..c3 in
// pixels of the rect, top left first, clockwise) wobbles sideways a few
// pixels, more toward the near (bottom) edge, so reflections in puddles
// ripple. Reads the screen copy a BackBufferCopy makes of just this rect.
shader_type canvas_item;

uniform sampler2D screen : hint_screen_texture, filter_linear;
uniform vec2 rect_size = vec2(100.0);
uniform vec2 c0;
uniform vec2 c1;
uniform vec2 c2;
uniform vec2 c3;
uniform float amplitude = 3.0;   // pixels at the near edge
uniform float time = 0.0;

float cross2(vec2 a, vec2 b) {
	return a.x * b.y - a.y * b.x;
}

vec2 quad_uv(vec2 p) {
	vec2 e = c1 - c0;
	vec2 f = c3 - c0;
	vec2 g = c0 - c1 + c2 - c3;
	vec2 h = p - c0;
	float k2 = cross2(g, f);
	float k1 = cross2(e, f) + cross2(h, g);
	float k0 = cross2(h, e);
	float v;
	if (abs(k2) < 0.001 * max(abs(k1), 1.0)) {
		v = -k0 / k1;
	} else {
		float w = k1 * k1 - 4.0 * k0 * k2;
		if (w < 0.0) {
			return vec2(-1.0);
		}
		w = sqrt(w);
		v = (-k1 - w) / (2.0 * k2);
		if (v < 0.0 || v > 1.0) {
			v = (-k1 + w) / (2.0 * k2);
		}
	}
	vec2 den = e + g * v;
	float u = abs(den.x) > abs(den.y) ? (h.x - f.x * v) / den.x : (h.y - f.y * v) / den.y;
	return vec2(u, v);
}

void fragment() {
	vec2 uv = quad_uv(UV * rect_size);
	// Feathered edges, so the moving area has no outline.
	vec2 edge = smoothstep(vec2(0.0), vec2(0.15, 0.25), uv)
		* smoothstep(vec2(0.0), vec2(0.15, 0.1), 1.0 - uv);
	float mask = edge.x * edge.y;
	// Ripples are finer far away: work in roughly ground-scale units.
	float depth = mix(0.25, 1.0, clamp(uv.y, 0.0, 1.0));
	float y = uv.y / depth;
	float wobble = sin(y * 38.0 + time * 1.7 + sin(uv.x * 9.0 + time * 0.6) * 1.5)
		+ 0.5 * sin(y * 71.0 - time * 2.3 + uv.x * 23.0);
	vec2 off = vec2(wobble * amplitude * depth * mask, 0.0) * SCREEN_PIXEL_SIZE;
	vec3 c = texture(screen, SCREEN_UV + off).rgb;
	COLOR = vec4(c, mask);
}
