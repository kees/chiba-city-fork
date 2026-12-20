// SPDX-License-Identifier: Apache-2.0
// Glowing edges for box-shaped data structures, with faint faces and
// slow scan bands. half_size must match the BoxMesh size / 2.
shader_type spatial;
render_mode unshaded;

uniform vec4 color : source_color = vec4(1.0, 0.7, 0.2, 1.0);
uniform vec3 half_size = vec3(1.0);
uniform float width = 0.06;
uniform float fill = 0.05;
uniform float energy = 2.0;

varying vec3 lp;

void vertex() {
	lp = VERTEX;
}

void fragment() {
	vec3 d = half_size - abs(lp);
	vec3 near = 1.0 - smoothstep(vec3(width * 0.5), vec3(width), d);
	float edge = smoothstep(1.2, 1.8, near.x + near.y + near.z);
	float band = smoothstep(0.9, 0.98, fract(lp.y * 0.5 - TIME * 0.15)) * 0.3;
	// Unshaded materials output ALBEDO only; values above 1 feed the glow.
	ALBEDO = color.rgb * energy * (edge + fill + band);
}
