# SPDX-License-Identifier: Apache-2.0
"""Clear glass for location scenes: see-through (shadow rays pass, so it
casts no black shadow), with a Fresnel reflection. The material's name
must keep "glass", which the textured look skips (lib.SURFACES).

A scene imports it with `from parts import glass`; the Makefile
re-renders exactly the scenes that do when this file changes. (The data
center has its own copy, from before this part existed.)
"""

import bpy


def material(name, tint, reflect=0.5):
    """Glass tinted by tint, its Fresnel reflection scaled by reflect (a
    thick pane's is 1; half lets what stands behind it at a glancing angle
    still show through)."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    clear = nt.nodes.new("ShaderNodeBsdfTransparent")
    clear.inputs["Color"].default_value = (*tint, 1)
    shine = nt.nodes.new("ShaderNodeBsdfGlossy")
    shine.inputs["Roughness"].default_value = 0.03
    fresnel = nt.nodes.new("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.5
    soften = nt.nodes.new("ShaderNodeMath")
    soften.operation = "MULTIPLY"
    soften.inputs[1].default_value = reflect
    nt.links.new(fresnel.outputs["Fac"], soften.inputs[0])
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(soften.outputs["Value"], mix.inputs["Fac"])
    nt.links.new(clear.outputs["BSDF"], mix.inputs[1])
    nt.links.new(shine.outputs["BSDF"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return mat
