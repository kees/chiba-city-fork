// SPDX-License-Identifier: Apache-2.0
// The ICE's core: a faceted, glowing heart. Facets are lit from flat
// normals rebuilt from screen derivatives, so a low-poly sphere reads as
// a cut stone even though the material is unshaded. "heat" pushes it
// toward a hot red when the ICE is about to attack.
shader_type spatial;
render_mode unshaded;

uniform vec4 color : source_color = vec4(1.0, 0.85, 0.9, 1.0);
uniform float energy = 2.5;
uniform float flash = 0.0;
uniform float heat = 0.0;

void fragment() {
	vec3 n = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
	if (dot(n, VIEW) < 0.0) {
		n = -n;
	}
	float facet = clamp(dot(n, normalize(vec3(-0.45, 0.6, 0.65))), 0.0, 1.0);
	float fres = pow(1.0 - clamp(dot(n, VIEW), 0.0, 1.0), 2.0);
	vec3 c = mix(color.rgb, vec3(1.0, 0.22, 0.18), heat);
	vec3 lit = mix(c, vec3(1.0), facet * facet * 0.3 + flash * 0.7);
	// Unshaded materials output ALBEDO only; values above 1 feed the glow.
	ALBEDO = lit * energy * (0.3 + facet * 0.9 + fres * 0.7 + flash * 2.0);
}
