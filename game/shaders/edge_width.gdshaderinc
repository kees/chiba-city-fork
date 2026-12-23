// SPDX-License-Identifier: Apache-2.0
// Edge widths for the glowing-edge box shaders (blocks, edge_glow).

// The edge width along each axis: w world units, but never under min_px
// rendered pixels (fwidth gives world units per pixel), unless widening it
// that far would turn a small, distant box solid.
vec3 edge_width(float w, vec3 pos, vec3 half_extent, float px) {
	return max(vec3(w), min(fwidth(pos) * px, half_extent * 0.4));
}

// An edge drawn wider than its true width dims in proportion, down to
// half, so distant boxes keep their brightness instead of gaining it.
float widened_dim(float w, vec3 wv) {
	return clamp(w / max(wv.x, max(wv.y, wv.z)), 0.5, 1.0);
}
