// SPDX-License-Identifier: Apache-2.0
// A soft additive glow on a camera-facing QuadMesh, for the ICE's core
// and the target's beacon. Scale the node to size it.
shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;

uniform vec4 color : source_color = vec4(1.0, 0.3, 0.5, 1.0);
uniform float energy = 1.0;
uniform float falloff = 2.5;

void vertex() {
	mat4 billboard = mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2],
		MODEL_MATRIX[3]);
	vec3 scale = vec3(length(MODEL_MATRIX[0].xyz), length(MODEL_MATRIX[1].xyz),
		length(MODEL_MATRIX[2].xyz));
	MODELVIEW_MATRIX = VIEW_MATRIX * billboard * mat4(vec4(scale.x, 0.0, 0.0, 0.0),
		vec4(0.0, scale.y, 0.0, 0.0), vec4(0.0, 0.0, scale.z, 0.0), vec4(0.0, 0.0, 0.0, 1.0));
}

void fragment() {
	float r = length(UV - 0.5) * 2.0;
	// Unshaded and additive: ALBEDO is the light added to the scene.
	ALBEDO = color.rgb * energy * pow(max(1.0 - r, 0.0), falloff);
}
