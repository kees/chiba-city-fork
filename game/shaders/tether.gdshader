// SPDX-License-Identifier: Apache-2.0
// Glowing lines from an ICE to the data it guards, drawn as a MultiMesh
// of a unit CylinderMesh stretched along y. Pulses run from the data to
// the ICE.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, fog_disabled;

uniform vec4 color : source_color = vec4(1.0, 0.15, 0.4, 1.0);
uniform float energy = 1.5;

void fragment() {
	float pulse = smoothstep(0.75, 1.0, fract(UV.y * 3.0 + TIME * 0.5));
	// Unshaded and additive: ALBEDO is the light added to the scene.
	ALBEDO = color.rgb * energy * (0.35 + pulse * 1.4);
}
