// SPDX-License-Identifier: Apache-2.0
// Rounded backdrop shapes (pods, coins) drawn as a MultiMesh: a fresnel
// rim over a faint fill. The tint comes from each instance's color, and
// INSTANCE_CUSTOM carries (energy, fill, pulse phase, pulse depth).
// "rings" adds the concentric rings of a coin to a unit cylinder's faces.
shader_type spatial;
render_mode unshaded;

uniform bool rings = false;
uniform float pulse_speed = 0.6;

varying vec3 lp;
varying vec4 params;

void vertex() {
	lp = VERTEX;
	params = INSTANCE_CUSTOM;
}

void fragment() {
	float fres = pow(1.0 - abs(dot(NORMAL, VIEW)), 2.0);
	float ring = 0.0;
	if (rings) {
		float r = length(lp.xz) / 0.5;
		ring = smoothstep(0.8, 0.9, r) + (1.0 - smoothstep(0.0, 0.06, abs(r - 0.6))) * 0.8;
	}
	float pulse = 1.0 - params.w * (0.5 + 0.5 * sin(TIME * pulse_speed + params.z * 6.2832));
	// Unshaded materials output ALBEDO only; values above 1 feed the glow.
	ALBEDO = COLOR.rgb * params.x * (params.y + fres + ring) * pulse;
}
