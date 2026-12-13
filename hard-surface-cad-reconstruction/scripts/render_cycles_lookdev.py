#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
render_cycles_lookdev.py (Blender Headless CLI)
Render any Forma-exported .glb on a seamless curved studio cyclorama in Cycles CPU/AgX:
  - Pass A (--dual-pass): Pure Forma Geometry + Flat PBR
  - Pass B: Tier 4 Procedural Weathering (AO Seam Dirt + Bevel Metallic Edge Wear
    + Optional World-Z Vertical Mud/Dust Gradient), preserving emissive/chrome/glass.

Usage:
  blender --background --python-exit-code 1 --python render_cycles_lookdev.py -- \
    --glb L0.glb --out-dir ./renders --samples 48 --dual-pass --mud-gradient --ortho-views
"""

import argparse
import math
import os
import sys


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Render Forma GLB in Blender Cycles with seamless cyclorama & Tier 4 lookdev.")
    ap.add_argument("--glb", required=True, help="Input Forma .glb path")
    ap.add_argument("--out-dir", required=True, help="Output directory for PNG renders")
    ap.add_argument("--samples", type=int, default=44, help="Cycles CPU samples (default 44)")
    ap.add_argument("--width", type=int, default=1440, help="Hero render width (default 1440)")
    ap.add_argument("--height", type=int, default=960, help="Hero render height (default 960)")
    ap.add_argument("--dual-pass", action="store_true", help="Render both pure Forma PBR and Tier 4 procedural lookdev")
    ap.add_argument("--mud-gradient", action="store_true", help="Enable World-Z vertical dust/mud weathering gradient")
    ap.add_argument("--ortho-views", action="store_true", help="Also render Front and Top orthographic views")
    return ap.parse_args(argv)


def main():
    args = parse_args()
    import bpy
    import bmesh
    import mathutils
    import numpy as np

    os.makedirs(args.out_dir, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=args.glb)
    scene = bpy.context.scene

    pts = []
    for o in scene.objects:
        if o.type == "MESH":
            mw = o.matrix_world
            for v in o.data.vertices:
                pts.append(mw @ v.co)
    arr = np.array([[p.x, p.y, p.z] for p in pts], dtype=np.float32)
    bmin, bmax = arr.min(axis=0), arr.max(axis=0)
    cen = (bmin + bmax) * 0.5
    size = bmax - bmin
    span = float(max(size[0], size[1], size[2]))

    # Seamless curved studio cyclorama oriented perpendicular to Hero 3/4 camera (-X, -Y)
    mesh = bpy.data.meshes.new("StudioCycloramaMesh")
    cyc = bpy.data.objects.new("StudioCyclorama", mesh)
    scene.collection.objects.link(cyc)
    bm = bmesh.new()
    z_floor = float(bmin[2]) - 0.0002
    u_pts = [(float(u), z_floor) for u in np.linspace(-6.0, 2.2, 10)]
    R = 4.5
    for a in np.linspace(0.0, math.pi * 0.5, 22)[1:]:
        u_pts.append((2.2 + R * math.sin(a), z_floor + R * (1.0 - math.cos(a))))
    u_pts.append((2.2 + R, z_floor + R + 5.0))
    xs = np.linspace(-11.0, 11.0, 12)
    grid = [[bm.verts.new((float(x), float(u), float(z))) for x in xs] for u, z in u_pts]
    for r in range(len(grid) - 1):
        for c in range(len(xs) - 1):
            bm.faces.new((grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]))
    bm.to_mesh(mesh); bm.free()
    for p in mesh.polygons:
        p.use_smooth = True
    cyc.rotation_euler = (0.0, 0.0, math.radians(-42.0))
    cyc.location = (float(cen[0]), float(cen[1]), 0.0)
    cmat = bpy.data.materials.new("StudioCycloramaMat")
    cmat.use_nodes = True
    cmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.145, 0.152, 0.160, 1.0)
    cmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    cyc.data.materials.append(cmat)

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.145, 0.152, 0.160, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.65

    def add_area(name, loc, target, energy, sz, color=(1.0, 1.0, 1.0)):
        ld = bpy.data.lights.new(name, type="AREA")
        ld.energy = energy; ld.size = sz; ld.color = color
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (mathutils.Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()

    t = tuple(cen.tolist())
    add_area("Key",  (t[0] - 1.35, t[1] - 1.45, t[2] + 1.35), t, 125.0, 1.4, (1.00, 0.99, 0.96))
    add_area("Fill", (t[0] + 1.65, t[1] - 0.95, t[2] + 0.75), t, 64.0,  2.2, (0.94, 0.97, 1.00))
    add_area("Low",  (t[0] - 0.55, t[1] - 1.35, float(bmin[2]) + 0.08), (t[0], t[1], float(bmin[2]) + 0.08), 24.0, 1.2)
    add_area("Rim",  (t[0] + 0.60, t[1] + 1.15, t[2] + 1.15), t, 110.0, 1.3)

    cam_d = bpy.data.cameras.new("RenderCam")
    cam_d.sensor_width = 36.0; cam_d.clip_start = 0.01
    cam_o = bpy.data.objects.new("RenderCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"

    def snap(fname, loc, target, res=(args.width, args.height), lens=65.0, ortho=False, ortho_scale=None):
        scene.render.resolution_x, scene.render.resolution_y = res
        cam_d.type = "ORTHO" if ortho else "PERSP"
        if ortho:
            cam_d.ortho_scale = ortho_scale or (span * 1.28)
        else:
            cam_d.lens = lens
        cam_o.location = mathutils.Vector(loc)
        cam_o.rotation_euler = (mathutils.Vector(target) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = os.path.join(args.out_dir, fname)
        bpy.ops.render.render(write_still=True)

    d_hero = span * 2.50
    hero_loc = (t[0] - 0.64 * d_hero, t[1] - 0.72 * d_hero, t[2] + 0.16 * d_hero)

    if args.dual_pass:
        snap("01_pure_forma_pbr_hero_34.png", hero_loc, t)

    # Inject Tier 4 Procedural Weathering (AO seams + Bevel metallic edge wear + optional World-Z mud)
    profiles = {
        "MAT_ARMOR_YELLOW":      dict(wear=0.35, dirt=0.65, mud=0.32, bump=0.045, nscale=65.0, wear_col=(0.48, 0.49, 0.52, 1.0)),
        "MAT_ARMOR_YELLOW_DARK": dict(wear=0.32, dirt=0.68, mud=0.35, bump=0.050, nscale=65.0, wear_col=(0.45, 0.46, 0.49, 1.0)),
        "MAT_ARMOR_GUNMETAL":    dict(wear=0.45, dirt=0.70, mud=0.42, bump=0.055, nscale=58.0, wear_col=(0.64, 0.67, 0.70, 1.0)),
        "MAT_CHASSIS_DARK":      dict(wear=0.30, dirt=0.78, mud=0.55, bump=0.070, nscale=78.0, wear_col=(0.42, 0.44, 0.47, 1.0)),
        "MAT_CAST_IRON":         dict(wear=0.34, dirt=0.80, mud=0.58, bump=0.115, nscale=135.0, wear_col=(0.46, 0.48, 0.50, 1.0)),
        "MAT_STEEL_DARK":        dict(wear=0.36, dirt=0.58, mud=0.38, bump=0.045, nscale=72.0, wear_col=(0.62, 0.65, 0.68, 1.0)),
        "MAT_RIM_GRAY":          dict(wear=0.40, dirt=0.74, mud=0.50, bump=0.062, nscale=82.0, wear_col=(0.56, 0.58, 0.61, 1.0)),
        "MAT_RUBBER":            dict(wear=0.10, dirt=0.65, mud=0.52, bump=0.095, nscale=150.0, wear_col=(0.24, 0.22, 0.19, 1.0)),
        "MAT_STEEL":             dict(wear=0.22, dirt=0.42, mud=0.28, bump=0.030, nscale=85.0, wear_col=(0.74, 0.77, 0.80, 1.0)),
    }
    skip_prefixes = ("Studio", "MAT_LED", "MAT_AMBER", "MAT_TAIL", "MAT_CHROME", "MAT_GLASS", "MAT_LENS", "MAT_MIRROR")

    for mat in bpy.data.materials:
        if any(mat.name.startswith(p) for p in skip_prefixes) or not mat.use_nodes:
            continue
        key = next((k for k in profiles if mat.name.startswith(k)), None)
        cfg = profiles[key] if key else dict(wear=0.32, dirt=0.62, mud=0.35, bump=0.045, nscale=65.0, wear_col=(0.55, 0.57, 0.60, 1.0))
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        base_col = tuple(bsdf.inputs["Base Color"].default_value)
        base_met = float(bsdf.inputs["Metallic"].default_value)
        base_rgh = float(bsdf.inputs["Roughness"].default_value)

        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        geom = nt.nodes.new("ShaderNodeNewGeometry")

        n_dirt = nt.nodes.new("ShaderNodeTexNoise")
        n_dirt.inputs["Scale"].default_value = cfg["nscale"]; n_dirt.inputs["Detail"].default_value = 8.0
        nt.links.new(tex_coord.outputs["Object"], n_dirt.inputs["Vector"])

        n_fine = nt.nodes.new("ShaderNodeTexNoise")
        n_fine.inputs["Scale"].default_value = cfg["nscale"] * 3.2; n_fine.inputs["Detail"].default_value = 6.0
        nt.links.new(tex_coord.outputs["Object"], n_fine.inputs["Vector"])

        bev = nt.nodes.new("ShaderNodeBevel")
        bev.samples = 4; bev.inputs["Radius"].default_value = 0.0026
        dot = nt.nodes.new("ShaderNodeVectorMath"); dot.operation = "DOT_PRODUCT"
        nt.links.new(geom.outputs["Normal"], dot.inputs[0]); nt.links.new(bev.outputs["Normal"], dot.inputs[1])
        e_inv = nt.nodes.new("ShaderNodeMath"); e_inv.operation = "SUBTRACT"; e_inv.inputs[0].default_value = 1.0
        nt.links.new(dot.outputs["Value"], e_inv.inputs[1])
        e_mul = nt.nodes.new("ShaderNodeMath"); e_mul.operation = "MULTIPLY"
        nt.links.new(e_inv.outputs["Value"], e_mul.inputs[0]); nt.links.new(n_dirt.outputs["Fac"], e_mul.inputs[1])
        e_ramp = nt.nodes.new("ShaderNodeValToRGB")
        e_ramp.color_ramp.elements[0].position = 0.018; e_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        e_ramp.color_ramp.elements[1].position = 0.095; e_ramp.color_ramp.elements[1].color = (cfg["wear"], cfg["wear"], cfg["wear"], 1)
        nt.links.new(e_mul.outputs["Value"], e_ramp.inputs["Fac"])

        ao = nt.nodes.new("ShaderNodeAmbientOcclusion"); ao.samples = 12; ao.inputs["Distance"].default_value = 0.034
        ao_inv = nt.nodes.new("ShaderNodeMath"); ao_inv.operation = "SUBTRACT"; ao_inv.inputs[0].default_value = 1.0
        nt.links.new(ao.outputs["AO"], ao_inv.inputs[1])
        ao_ramp = nt.nodes.new("ShaderNodeValToRGB")
        ao_ramp.color_ramp.elements[0].position = 0.14; ao_ramp.color_ramp.elements[0].color = (0, 0, 0, 1)
        ao_ramp.color_ramp.elements[1].position = 0.72; ao_ramp.color_ramp.elements[1].color = (cfg["dirt"], cfg["dirt"], cfg["dirt"], 1)
        nt.links.new(ao_inv.outputs["Value"], ao_ramp.inputs["Fac"])

        col_var = nt.nodes.new("ShaderNodeMix"); col_var.data_type = "RGBA"
        col_var.inputs["A"].default_value = base_col
        col_var.inputs["B"].default_value = (base_col[0] * 0.78, base_col[1] * 0.78, base_col[2] * 0.78, 1.0)
        nt.links.new(n_dirt.outputs["Fac"], col_var.inputs["Factor"])

        mix_ao = nt.nodes.new("ShaderNodeMix"); mix_ao.data_type = "RGBA"
        nt.links.new(ao_ramp.outputs["Color"], mix_ao.inputs["Factor"])
        nt.links.new(col_var.outputs["Result"], mix_ao.inputs["A"])
        mix_ao.inputs["B"].default_value = (0.048, 0.044, 0.039, 1.0) if key != "MAT_RUBBER" else (0.12, 0.11, 0.095, 1.0)
        prev_col_out = mix_ao.outputs["Result"]

        rgh_map = nt.nodes.new("ShaderNodeMapRange")
        rgh_map.inputs["From Min"].default_value = 0.25; rgh_map.inputs["From Max"].default_value = 0.75
        rgh_map.inputs["To Min"].default_value = max(0.08, base_rgh - 0.12)
        rgh_map.inputs["To Max"].default_value = min(0.95, base_rgh + 0.14)
        nt.links.new(n_dirt.outputs["Fac"], rgh_map.inputs["Value"])
        prev_rgh_out = rgh_map.outputs["Result"]

        if args.mud_gradient:
            sep = nt.nodes.new("ShaderNodeSeparateXYZ")
            nt.links.new(geom.outputs["Position"], sep.inputs["Vector"])
            z_map = nt.nodes.new("ShaderNodeMapRange")
            z_map.inputs["From Min"].default_value = float(bmin[2])
            z_map.inputs["From Max"].default_value = float(bmin[2]) + 0.21
            z_map.inputs["To Min"].default_value = cfg["mud"]; z_map.inputs["To Max"].default_value = 0.0; z_map.clamp = True
            nt.links.new(sep.outputs["Z"], z_map.inputs["Value"])
            mud_m = nt.nodes.new("ShaderNodeMath"); mud_m.operation = "MULTIPLY"
            nt.links.new(z_map.outputs["Result"], mud_m.inputs[0]); nt.links.new(n_dirt.outputs["Fac"], mud_m.inputs[1])

            mix_mud = nt.nodes.new("ShaderNodeMix"); mix_mud.data_type = "RGBA"
            nt.links.new(mud_m.outputs["Value"], mix_mud.inputs["Factor"])
            nt.links.new(prev_col_out, mix_mud.inputs["A"]); mix_mud.inputs["B"].default_value = (0.17, 0.15, 0.12, 1.0)
            prev_col_out = mix_mud.outputs["Result"]

            rgh_mud = nt.nodes.new("ShaderNodeMix"); rgh_mud.data_type = "FLOAT"
            nt.links.new(mud_m.outputs["Value"], rgh_mud.inputs["Factor"])
            nt.links.new(prev_rgh_out, rgh_mud.inputs["A"]); rgh_mud.inputs["B"].default_value = 0.90
            prev_rgh_out = rgh_mud.outputs["Result"]

        mix_wear = nt.nodes.new("ShaderNodeMix"); mix_wear.data_type = "RGBA"
        nt.links.new(e_ramp.outputs["Color"], mix_wear.inputs["Factor"])
        nt.links.new(prev_col_out, mix_wear.inputs["A"]); mix_wear.inputs["B"].default_value = cfg["wear_col"]
        nt.links.new(mix_wear.outputs["Result"], bsdf.inputs["Base Color"])

        rgh_wear = nt.nodes.new("ShaderNodeMix"); rgh_wear.data_type = "FLOAT"
        nt.links.new(e_ramp.outputs["Color"], rgh_wear.inputs["Factor"])
        nt.links.new(prev_rgh_out, rgh_wear.inputs["A"]); rgh_wear.inputs["B"].default_value = 0.24
        nt.links.new(rgh_wear.outputs["Result"], bsdf.inputs["Roughness"])

        if key != "MAT_RUBBER":
            met_wear = nt.nodes.new("ShaderNodeMix"); met_wear.data_type = "FLOAT"
            nt.links.new(e_ramp.outputs["Color"], met_wear.inputs["Factor"])
            met_wear.inputs["A"].default_value = base_met; met_wear.inputs["B"].default_value = 0.88
            nt.links.new(met_wear.outputs["Result"], bsdf.inputs["Metallic"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = cfg["bump"]; bump.inputs["Distance"].default_value = 0.0012
        nt.links.new(n_fine.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    snap("02_tier4_lookdev_hero_34.png", hero_loc, t)
    if args.ortho_views:
        d_o = max(1.4, span * 3.0)
        snap("03_tier4_front_ortho.png", (t[0], t[1] - d_o, t[2]), t, res=(1200, 800), ortho=True, ortho_scale=max(size[0], size[2]) * 1.30)
        snap("04_tier4_top_ortho.png",   (t[0], t[1], t[2] + d_o), t, res=(1200, 800), ortho=True, ortho_scale=max(size[0], size[1]) * 1.30)
    print("CYCLES_LOOKDEV_COMPLETE")


if __name__ == "__main__":
    main()
