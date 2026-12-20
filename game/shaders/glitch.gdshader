// SPDX-License-Identifier: Apache-2.0
// The copy's look: the player's portrait as a slightly broken signal.
// Horizontal slices jump sideways, color channels split, scanlines roll,
// and the whole thing is tinted toward cold cyan.
shader_type canvas_item;

uniform float intensity : hint_range(0.0, 1.0) = 0.9;
uniform vec4 tint : source_color = vec4(0.55, 0.95, 1.0, 1.0);

float hash(float n) {
	return fract(sin(n) * 43758.5453);
}

void fragment() {
	vec2 uv = UV;
	float t = floor(TIME * 12.0);
	// Slices: a few bands per burst get pushed sideways.
	float band = floor(uv.y * 24.0);
	float burst = step(0.65, hash(t * 1.7));
	float shift = (hash(band + t) - 0.5) * 0.08 * intensity * burst
		* step(0.6, hash(band * 3.1 + t));
	uv.x += shift;
	// Channel split.
	float split = 0.006 * intensity * (1.0 + 3.0 * burst);
	float r = texture(TEXTURE, uv + vec2(split, 0.0)).r;
	float g = texture(TEXTURE, uv).g;
	float b = texture(TEXTURE, uv - vec2(split, 0.0)).b;
	float a = texture(TEXTURE, uv).a;
	vec3 c = vec3(r, g, b);
	// Desaturate toward the tint, add rolling scanlines.
	float lum = dot(c, vec3(0.299, 0.587, 0.114));
	c = mix(c, lum * tint.rgb * 1.3, 0.55 * intensity);
	float scan = 0.75 + 0.25 * step(0.5, fract((uv.y + TIME * 0.05) * 90.0));
	c *= mix(1.0, scan, intensity);
	COLOR = vec4(c, a);
}
