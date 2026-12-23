// SPDX-License-Identifier: Apache-2.0
// Glowing-edge boxes drawn as one MultiMesh of a unit BoxMesh: the size
// comes from each instance's scale, the tint from its color, and
// INSTANCE_CUSTOM carries (energy, fill, scan band phase, floor line
// spacing; 0 for none).
shader_type spatial;
render_mode unshaded;

uniform float band_speed = 0.15;
// Edges are never thinner than this many rendered pixels: thinner, they
// fall between pixels and flicker as the camera moves (worst on phones,
// which render at 0.6 scale without MSAA).
uniform float min_px = 1.5;

varying vec3 lp;
varying vec3 half_size;
varying vec4 params;

#include "res://shaders/edge_width.gdshaderinc"

void vertex() {
	vec3 scale = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz),
		length(MODEL_MATRIX[2].xyz));
	half_size = scale * 0.5;
	lp = VERTEX * scale;
	params = INSTANCE_CUSTOM;
}

void fragment() {
	vec3 d = half_size - abs(lp);
	float w = clamp(min(half_size.x, half_size.z) * 0.06, 0.05, 0.16);
	vec3 wv = edge_width(w, lp, half_size, min_px);
	vec3 near = 1.0 - smoothstep(wv * 0.5, wv, d);
	float edge = smoothstep(1.2, 1.8, near.x + near.y + near.z) * widened_dim(w, wv);
	float band = smoothstep(0.9, 0.98, fract(lp.y * 0.5 - TIME * band_speed + params.z)) * 0.3;
	float lines = 0.0;
	if (params.w > 0.0) {
		float y = (lp.y + half_size.y) / params.w;
		lines = (1.0 - min(abs(fract(y - 0.5) - 0.5) / fwidth(y), 1.0)) * 0.35;
	}
	// Unshaded materials output ALBEDO only; values above 1 feed the glow.
	ALBEDO = COLOR.rgb * params.x * (edge + params.y + band + lines);
}
