// SPDX-License-Identifier: Apache-2.0
// A screen in a painted scene brought to life: drawn over the rect that
// holds the screen's quad (corners c0..c3 in pixels of that rect: top
// left, top right, bottom right, bottom left), mapped back to the quad's
// own (u, v) so patterns follow its perspective. Premultiplied alpha, so
// one shader can add light (alpha 0), tint (color and alpha), or dim
// (black and alpha), and the rendered screen always shows through.
// Styles: 0 snow, 1 scan, 2 crawl, 3 flicker, 4 wipe, 5 pulse, 6 spin,
// 7 sweep, 8 rain, 9 fill, 10 picture. time is the scene's own clock,
// which stops while paused.
shader_type canvas_item;
render_mode blend_premul_alpha;

uniform vec2 rect_size = vec2(100.0);
uniform vec2 c0;
uniform vec2 c1;
uniform vec2 c2;
uniform vec2 c3;
uniform int style = 0;
uniform vec4 tint : source_color = vec4(1.0);
uniform float strength = 0.3;
uniform float time = 0.0;
uniform float seed = 0.0;
// Style-specific: rows of text (crawl), speed (scan, wipe, spin, sweep),
// and a pulse level fed from the script (pulse).
uniform float rows = 9.0;
uniform float speed = 1.0;
uniform float level = 0.0;
// The part of the screen the effect covers (u0, v0, u1, v1), leaving a
// printed title alone; and for bright screens, text in dark ink.
uniform vec4 area = vec4(0.0, 0.0, 1.0, 1.0);
uniform bool dark_ink = false;
// How much of the rendered screen to darken under the effect (rain).
uniform float dim = 0.0;
// How far past the quad to draw, in pixels (fill; the script widens the
// rect to match).
uniform float grow = 2.0;
// Picture: an image shown on the screen as a bad signal, cropped to fill
// it. aspect is the screen's own width over height; focus, where the
// crop centers down the image; zoom below 1 shows more of the image,
// black beyond its edges.
uniform sampler2D picture : source_color, filter_linear, repeat_disable;
uniform float aspect = 1.33;
uniform float focus = 0.5;
uniform float zoom = 1.0;

float cross2(vec2 a, vec2 b) {
	return a.x * b.y - a.y * b.x;
}

// Inverse bilinear map (after Inigo Quilez): where p falls in the quad.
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

float hash(vec2 p) {
	p = fract(p * vec2(123.34, 456.21) + seed);
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

void fragment() {
	vec2 uv = quad_uv(UV * rect_size);
	uv = (uv - area.xy) / (area.zw - area.xy);
	// Soft, antialiased quad edges.
	vec2 fw = max(fwidth(uv), vec2(1e-4));
	vec2 inside = smoothstep(vec2(0.0), fw, uv) * smoothstep(vec2(0.0), fw, 1.0 - uv);
	float mask = inside.x * inside.y;
	vec3 add = vec3(0.0);   // light added
	vec4 over = vec4(0.0);  // premultiplied color laid over
	if (style == 0) {
		// Snow: cells about two pixels across, a new frame 24 times a
		// second, and a darker bar rolling slowly down.
		vec2 cells = max(vec2(48.0, 36.0), 0.5 / fw);
		float n = hash(floor(uv * cells) + floor(time * 24.0) * vec2(17.0, 31.0));
		float bar = smoothstep(0.0, 0.12, abs(fract(uv.y - time * 0.23 * speed) - 0.5) - 0.32);
		vec3 c = tint.rgb * mix(0.35, 1.0, n) * mix(0.6, 1.0, bar);
		over = vec4(c * strength, strength);
	} else if (style == 1) {
		// Scan: a soft refresh band rolling down, and a faint line flicker.
		float y = fract(time * 0.12 * speed);
		float band = exp(-pow((uv.y - y) * 9.0, 2.0)) + exp(-pow((uv.y - y + 1.0) * 9.0, 2.0));
		float lines = 0.5 + 0.5 * sin(uv.y * 420.0 + time * 7.0);
		add = tint.rgb * strength * (band + 0.15 * lines);
	} else if (style == 2) {
		// Crawl: lines of text in blocks, a new line every so often, the
		// newest one typing out with a block cursor.
		float rate = 0.7 * speed;
		float step_n = floor(time * rate);
		float typed = fract(time * rate);
		float row = floor(uv.y * rows);
		float line = row + step_n;   // lines move up as new ones arrive
		float gy = fract(uv.y * rows);
		float glyph_h = step(0.28, gy) * step(gy, 0.72);
		float cols = rows * 2.6;
		float col = floor(uv.x * cols);
		float len = floor(mix(0.25, 0.95, hash(vec2(line, 3.0))) * cols);
		float in_word = step(0.18, hash(vec2(line, col)));
		float blank = step(0.82, hash(vec2(line, 9.0)));   // empty lines
		float margin = step(1.0, col) * step(col, cols - 2.0);
		float on = glyph_h * in_word * step(col, len) * margin * (1.0 - blank);
		float last = step(rows - 1.0, row);
		on *= mix(1.0, step(col, floor(typed * len)), last);
		float cursor = last * step(abs(col - floor(typed * len) - 1.0), 0.5)
			* step(0.15, gy) * step(gy, 0.85) * step(0.5, fract(time * 2.0));
		float cx = fract(uv.x * cols);
		on *= step(0.12, cx) * step(cx, 0.88);
		float ink = strength * max(on, cursor);
		if (dark_ink) {
			over = vec4(tint.rgb * ink, ink);
		} else {
			add = tint.rgb * ink;
		}
	} else if (style == 3) {
		// Flicker: now and then a quick dip, and a slow drift.
		float t = time * speed;
		float slow = 0.5 + 0.5 * sin(t * 0.7 + seed * 6.28);
		float tick = floor(t * 12.0);
		float dip = step(0.96, hash(vec2(tick, 1.0)));
		over = vec4(0.0, 0.0, 0.0, strength * (0.35 * slow + dip));
	} else if (style == 4) {
		// Wipe: a band of color sweeping across, like a lyric filling in.
		float x = fract(time * 0.08 * speed);
		float band = smoothstep(x - 0.25, x, uv.x) * (1.0 - smoothstep(x, x + 0.03, uv.x));
		float shimmer = 0.5 + 0.5 * sin(uv.x * 40.0 - time * 3.0 + uv.y * 12.0);
		add = tint.rgb * strength * band * (0.7 + 0.3 * shimmer);
	} else if (style == 5) {
		// Pulse: the script sets level on each tick and lets it decay.
		add = tint.rgb * strength * level;
	} else if (style == 6) {
		// Spin: a washer drum, laundry tumbling as a dark lump.
		vec2 p = uv - 0.5;
		float r = length(p) * 2.0;
		float drum = 1.0 - smoothstep(0.82, 0.9, r);
		float a = atan(p.y, p.x) - time * 2.2 * speed;
		float lump = smoothstep(0.35, 0.95, 0.5 + 0.5 * cos(a)) * smoothstep(0.25, 0.7, r);
		float slosh = 0.5 + 0.5 * sin(a * 3.0 + time * 1.3);
		over = vec4(0.0, 0.0, 0.0, strength * drum * (0.6 * lump + 0.15 * slosh));
	} else if (style == 7) {
		// Sweep: a bright point running back and forth.
		float x = 0.5 + 0.42 * sin(time * 1.6 * speed);
		float spot = exp(-pow((uv.x - x) * 7.0, 2.0));
		add = tint.rgb * strength * spot;
	} else if (style == 8) {
		// Rain: "rows" columns of glyphs falling, each a near-white head and
		// a tail that fades, glyphs flipping now and then, over the screen
		// dimmed by "dim" so they read on a lit panel. Cells are 3:5, so
		// the rows down follow the quad's shape on screen.
		float cols = rows;
		float down = floor(cols * (fw.x / fw.y) * 0.6 + 0.5);
		vec2 cell = vec2(floor(uv.x * cols), floor(uv.y * down));
		vec2 in_cell = fract(uv * vec2(cols, down));
		float c = cell.x;
		float rate = mix(0.5, 1.4, hash(vec2(c, 1.0))) * speed;
		// Each drop falls past the bottom, then the column waits a while.
		float trail = mix(2.0, down * 0.8 + 2.0, hash(vec2(c, 2.0)));
		float cycle = down + trail + mix(1.0, down * 1.5, hash(vec2(c, 4.0)));
		float head = fract(time * rate * 0.12 + hash(vec2(c, 3.0))) * cycle;
		float d = head - cell.y;
		float lit = step(0.0, d) * step(d, trail);
		float fade = d < 1.0 ? 1.0 : pow(1.0 - d / trail, 1.5) * 0.8;
		// A 3x5 glyph that changes at its own pace.
		float flip = floor(time * mix(1.0, 6.0, hash(cell + 7.0)) + hash(cell));
		float glyph = hash(cell * 1.7 + flip * 13.1);
		vec2 g = (in_cell - vec2(0.12, 0.1)) / vec2(0.76, 0.8);
		float inside_g = step(0.0, g.x) * step(g.x, 1.0) * step(0.0, g.y) * step(g.y, 1.0);
		float bit = floor(g.x * 3.0) + 3.0 * floor(g.y * 5.0);
		float on = inside_g * step(0.45, hash(vec2(glyph * 31.0, bit)));
		vec3 ink = mix(tint.rgb, vec3(0.85, 1.0, 0.9), d < 1.0 ? 0.7 : 0.0);
		add = ink * strength * lit * fade * on;
		over = vec4(0.0, 0.0, 0.0, dim);
	} else if (style == 9) {
		// Fill: the quad lit in another color, hottest at its middle, laid
		// over the rendered one (a lamp that changes color).
		vec2 m = min(abs(uv - 0.5) * 2.0, vec2(1.0));
		float hot = 1.0 - 0.45 * max(m.x * m.x, m.y * m.y);
		vec3 c = mix(tint.rgb, vec3(1.0), 0.35 * hot) * hot * strength;
		// It runs "grow" pixels past the quad, over the old color's rim
		// and the ends of a lamp seen at an angle.
		vec2 out_px = max(-uv, uv - 1.0) / fw;
		mask = 1.0 - smoothstep(grow - 1.0, grow, max(out_px.x, out_px.y));
		over = vec4(c, 1.0);
	} else if (style == 10) {
		// Picture: the image cropped to cover the screen, its slices jumping
		// sideways in bursts, its channels split, tinted cold, under
		// scanlines and a little snow, now and then rolling or dropping
		// out to snow for a moment.
		vec2 size = vec2(textureSize(picture, 0));
		float img = size.x / size.y;
		vec2 span = (aspect > img ? vec2(1.0, img / aspect) : vec2(aspect / img, 1.0)) / zoom;
		vec2 p = uv;
		float t = floor(time * 12.0);
		float burst = step(0.7, hash(vec2(t, 5.0)));
		float band = floor(p.y * 20.0);
		p.x += (hash(vec2(band, t)) - 0.5) * 0.1 * burst * step(0.55, hash(vec2(band * 3.1, t)));
		// A roll every so often: the frame slides up and wraps.
		float roll = step(0.985, hash(vec2(floor(time * 2.0), 9.0)));
		p.y = fract(p.y + roll * fract(time * 2.0) * 0.6);
		vec2 iuv = vec2(0.5, focus) + (p - 0.5) * span;
		float split = 0.006 * (1.0 + 3.0 * burst);
		vec3 c = vec3(texture(picture, iuv + vec2(split, 0.0)).r, texture(picture, iuv).g,
			texture(picture, iuv - vec2(split, 0.0)).b);
		c *= step(0.0, iuv.x) * step(iuv.x, 1.0) * step(0.0, iuv.y) * step(iuv.y, 1.0);
		float lum = dot(c, vec3(0.299, 0.587, 0.114));
		c = mix(c, lum * tint.rgb * 1.3, 0.75);
		c *= 0.75 + 0.25 * step(0.5, fract((uv.y + time * 0.05) * 70.0));
		vec2 cells = max(vec2(48.0, 36.0), 0.5 / fw);
		float n = hash(floor(uv * cells) + floor(time * 24.0) * vec2(17.0, 31.0));
		float drop = step(0.97, hash(vec2(floor(time * 3.0), 2.0)));
		c = mix(c + (n - 0.5) * 0.12, tint.rgb * mix(0.35, 1.0, n) * 0.8, drop);
		// The tube darkens toward its edges.
		vec2 e = abs(uv - 0.5) * 2.0;
		c *= 1.0 - 0.35 * pow(max(e.x, e.y), 3.0);
		over = vec4(c * strength, 1.0);
	}
	add *= mask;
	over *= mask;
	COLOR = vec4(over.rgb + add, over.a);
}
