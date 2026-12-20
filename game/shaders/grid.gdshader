// SPDX-License-Identifier: Apache-2.0
// Infinite-looking cyberspace floor: minor and major grid lines that fade
// with distance from the camera.
shader_type spatial;
render_mode unshaded, cull_disabled;

uniform vec4 line_color : source_color = vec4(0.1, 0.75, 1.0, 1.0);
uniform float cell = 4.0;
uniform float fade_distance = 140.0;
uniform float energy = 1.0;

varying vec3 world_pos;

void vertex() {
	world_pos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float grid(vec2 coord) {
	vec2 g = abs(fract(coord - 0.5) - 0.5) / fwidth(coord);
	return 1.0 - min(min(g.x, g.y), 1.0);
}

void fragment() {
	float minor = grid(world_pos.xz / cell);
	float major = grid(world_pos.xz / (cell * 5.0));
	float dist = length(world_pos.xz - CAMERA_POSITION_WORLD.xz);
	float fade = clamp(1.0 - dist / fade_distance, 0.0, 1.0);
	float pulse = 0.85 + 0.15 * sin(TIME * 0.8 - dist * 0.08);
	// Unshaded materials output ALBEDO only; values above 1 feed the glow.
	ALBEDO = line_color.rgb * energy * (minor * 0.45 + major * 1.4) * fade * fade * pulse;
}
