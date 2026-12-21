// SPDX-License-Identifier: Apache-2.0
// One hexagonal plate of an ICE's shell, drawn as a MultiMesh of a
// six-sided CylinderMesh (radius 1): a bright rim, an inner hexagon, and
// a dark tinted face. INSTANCE_CUSTOM.r flashes a single plate; "flash"
// flashes them all.
shader_type spatial;
render_mode unshaded;

uniform vec4 color : source_color = vec4(1.0, 0.15, 0.4, 1.0);
uniform float energy = 2.2;
uniform float fill = 0.12;
uniform float flash = 0.0;

varying vec3 lp;
varying float own_flash;

void vertex() {
	lp = VERTEX;
	own_flash = INSTANCE_CUSTOM.r;
}

void fragment() {
	// Distance to the hexagon's edge (CylinderMesh puts a corner on +z).
	float d = max(abs(lp.x), abs(lp.x) * 0.5 + abs(lp.z) * 0.866) / 0.866;
	float rim = smoothstep(0.8, 0.9, d);
	float inner = (1.0 - min(abs(d - 0.55) / (fwidth(d) * 1.5), 1.0)) * 0.6;
	float scan = smoothstep(0.92, 1.0, fract(lp.z * 1.5 - TIME * 0.4)) * 0.25;
	float f = max(flash, own_flash);
	vec3 c = mix(color.rgb, vec3(1.0), f * 0.6);
	// Unshaded materials output ALBEDO only; values above 1 feed the glow.
	ALBEDO = c * energy * (rim * 1.3 + inner + fill + scan + f * 1.5);
}
