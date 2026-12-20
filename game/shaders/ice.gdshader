// SPDX-License-Identifier: Apache-2.0
// Translucent, additive ICE shell: fresnel rim plus a lattice of lines.
// "strength" (0 to 1) dims it as the shell is broken.
shader_type spatial;
render_mode unshaded, blend_add, cull_disabled, depth_draw_never;

uniform vec4 color : source_color = vec4(1.0, 0.15, 0.4, 1.0);
uniform float energy = 1.6;
uniform float strength = 1.0;
uniform float flash = 0.0;

float grid(vec2 coord) {
	vec2 g = abs(fract(coord - 0.5) - 0.5) / fwidth(coord);
	return 1.0 - min(min(g.x, g.y), 1.0);
}

void fragment() {
	float fres = pow(1.0 - abs(dot(NORMAL, VIEW)), 2.5);
	float lattice = grid(UV * vec2(28.0, 14.0));
	float flicker = 0.85 + 0.15 * sin(TIME * 9.0 + UV.y * 60.0);
	vec3 c = mix(color.rgb, vec3(1.0), flash);
	// Unshaded and additive: ALBEDO is the light added to the scene.
	ALBEDO = c * energy * (fres * 0.9 + lattice * 0.7 + flash) * strength * flicker;
}
