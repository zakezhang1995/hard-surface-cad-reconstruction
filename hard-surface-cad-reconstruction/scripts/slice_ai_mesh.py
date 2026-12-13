#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
slice_ai_mesh.py (Blender Headless CLI)
Isotropically normalize an AI-generated 3D mesh (FBX/GLB/OBJ/PLY) into Forma's
100-unit Z-up space (L = 100.0 cm = 1.00 m, X symmetric, Z_min = 0), extract dense
X-Z vertical cross-sections, X-Y horizontal sweep slices, Y-Z profiles, and per-part
bounding boxes, and optionally render clean Front / Top / Side / Hero 3/4 views.

Usage:
  blender --background --python-exit-code 1 --python slice_ai_mesh.py -- \
    --input model.fbx --out ./slices --y-min -50.5 --y-max -23.5 --render-views
"""

import argparse
import json
import math
import os
import sys


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="Normalize and slice an AI 3D mesh in headless Blender.")
    ap.add_argument("--input", required=True, help="Path to .fbx, .glb, .gltf, .obj, or .ply mesh")
    ap.add_argument("--out", required=True, help="Output directory for slices_data.json and renders")
    ap.add_argument("--y-min", type=float, default=-50.5, help="ROI min Y in cm (default -50.5)")
    ap.add_argument("--y-max", type=float, default=50.5, help="ROI max Y in cm (default 50.5)")
    ap.add_argument("--y-step", type=float, default=2.0, help="X-Z cross-section Y spacing in cm (default 2.0)")
    ap.add_argument("--z-step", type=float, default=1.5, help="X-Y horizontal slice Z spacing in cm (default 1.5)")
    ap.add_argument("--exclude-parts", default="", help="Comma-separated object names to exclude from body slices (e.g. wheels)")
    ap.add_argument("--render-views", action="store_true", help="Render Front, Top, Right, and Hero 3/4 reference views")
    ap.add_argument("--samples", type=int, default=20, help="Cycles samples for reference renders (default 20)")
    return ap.parse_args(argv)


def import_any_mesh(path):
    import bpy
    ext = os.path.splitext(path)[1].lower()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    else:
        raise ValueError(f"Unsupported mesh extension: {ext}")


def main():
    args = parse_args()
    import bpy
    import mathutils
    import numpy as np

    os.makedirs(args.out, exist_ok=True)
    import_any_mesh(args.input)

    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not mesh_objs:
        raise RuntimeError(f"No MESH objects found in {args.input}")

    all_raw = []
    for o in mesh_objs:
        n = len(o.data.vertices)
        co = np.empty(n * 3, dtype=np.float32)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(o.matrix_world, dtype=np.float32)
        all_raw.append(co @ M[:3, :3].T + M[:3, 3])
    full_raw = np.vstack(all_raw)
    bmin, bmax = full_raw.min(axis=0), full_raw.max(axis=0)
    L_raw = float(bmax[1] - bmin[1])
    if L_raw <= 1e-6:
        raise RuntimeError("Degenerate Y length in input mesh")
    scale_m = 1.0 / L_raw
    x0 = float((bmin[0] + bmax[0]) * 0.5)
    y0 = float((bmin[1] + bmax[1]) * 0.5)
    z0 = float(bmin[2])

    parts_cm = {}
    all_cm = []
    for o in mesh_objs:
        n = len(o.data.vertices)
        co = np.empty(n * 3, dtype=np.float32)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(o.matrix_world, dtype=np.float32)
        pts = co @ M[:3, :3].T + M[:3, 3]
        pts_m = np.empty_like(pts)
        pts_m[:, 0] = (pts[:, 0] - x0) * scale_m
        pts_m[:, 1] = (pts[:, 1] - y0) * scale_m
        pts_m[:, 2] = (pts[:, 2] - z0) * scale_m
        o.matrix_world = mathutils.Matrix.Identity(4)
        o.data.vertices.foreach_set("co", pts_m.ravel())
        o.data.update()
        pts_cm = pts_m * 100.0
        parts_cm[o.name] = pts_cm
        all_cm.append(pts_cm)

    full_cm = np.vstack(all_cm)
    excl = {s.strip() for s in args.exclude_parts.split(",") if s.strip()}
    roi_chunks = []
    for name, p in parts_cm.items():
        if name in excl:
            continue
        m = (p[:, 1] >= args.y_min) & (p[:, 1] <= args.y_max)
        if m.any():
            roi_chunks.append(p[m])
    roi_pts = np.vstack(roi_chunks) if roi_chunks else full_cm

    rmin, rmax = roi_pts.min(axis=0), roi_pts.max(axis=0)
    z_lo, z_hi = float(math.floor(rmin[2])), float(math.ceil(rmax[2]))
    x_max_abs = float(math.ceil(max(abs(rmin[0]), abs(rmax[0]))))

    # 1. X-Z Vertical Cross-Sections along Y
    xz_slices = {}
    y_vals = np.arange(max(args.y_min, float(rmin[1])), min(args.y_max, float(rmax[1])) + 0.01, args.y_step)
    for ys in y_vals:
        m = np.abs(roi_pts[:, 1] - ys) <= (args.y_step * 0.35)
        sub = roi_pts[m]
        if len(sub) < 10:
            continue
        top_curve = []
        for ax in np.arange(0.0, x_max_abs + 0.01, 1.0):
            mx = np.abs(np.abs(sub[:, 0]) - ax) <= 0.55
            if mx.any():
                top_curve.append({"ax": round(float(ax), 1), "z_max": round(float(sub[mx, 2].max()), 2), "z_min": round(float(sub[mx, 2].min()), 2)})
        width_curve = []
        for zs in np.arange(z_lo, z_hi + 0.01, 1.0):
            mz = np.abs(sub[:, 2] - zs) <= 0.55
            if mz.any():
                width_curve.append({"z": round(float(zs), 1), "x_half": round(float(np.abs(sub[mz, 0]).max()), 2)})
        xz_slices[f"{ys:.1f}"] = {"top_curve": top_curve, "width_curve": width_curve}

    # 2. X-Y Horizontal Plan Sweep Slices along Z (frontmost Y_front(|X|))
    xy_slices = {}
    for zl in np.arange(z_lo, z_hi + 0.01, args.z_step):
        m = np.abs(roi_pts[:, 2] - zl) <= (args.z_step * 0.35)
        sub = roi_pts[m]
        if len(sub) < 10:
            continue
        front_curve = []
        for ax in np.arange(0.0, x_max_abs + 0.01, 0.75):
            mx = np.abs(np.abs(sub[:, 0]) - ax) <= 0.42
            if mx.any():
                front_curve.append({"ax": round(float(ax), 2), "y_front": round(float(sub[mx, 1].min()), 2), "y_back": round(float(sub[mx, 1].max()), 2)})
        xy_slices[f"{zl:.1f}"] = front_curve

    # 3. Per-part bounding boxes in 100-unit cm space
    parts_bbox = {}
    for name, p in sorted(parts_cm.items()):
        mn, mx = p.min(axis=0), p.max(axis=0)
        parts_bbox[name] = {
            "verts": int(len(p)),
            "min": [round(float(v), 2) for v in mn],
            "max": [round(float(v), 2) for v in mx],
            "center": [round(float((mn[i] + mx[i]) * 0.5), 2) for i in range(3)],
            "size": [round(float(mx[i] - mn[i]), 2) for i in range(3)],
        }

    out_data = {
        "source": args.input,
        "meta": {
            "scale_to_100cm": round(scale_m * 100.0, 6),
            "full_cm_min": [round(float(v), 3) for v in full_cm.min(axis=0)],
            "full_cm_max": [round(float(v), 3) for v in full_cm.max(axis=0)],
            "roi_y_range": [args.y_min, args.y_max],
        },
        "parts_bbox": parts_bbox,
        "xz_slices": xz_slices,
        "xy_slices": xy_slices,
    }
    json_path = os.path.join(args.out, "slices_data.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(out_data, f, indent=2, ensure_ascii=False)
    print("SLICES_JSON_SAVED:", json_path)

    if args.render_views:
        scene = bpy.context.scene
        world = bpy.data.worlds.new("SliceWorld")
        scene.world = world
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.16, 0.17, 0.18, 1.0)
        world.node_tree.nodes["Background"].inputs[1].default_value = 0.75

        bpy.ops.mesh.primitive_plane_add(size=12.0, location=(0.0, 0.0, -0.0002))
        fl = bpy.context.active_object
        fm = bpy.data.materials.new("Floor")
        fm.use_nodes = True
        fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.16, 0.17, 0.18, 1.0)
        fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
        fl.data.materials.append(fm)

        rcen = ((rmin + rmax) * 0.5) / 100.0
        rsize = (rmax - rmin) / 100.0
        span = float(max(rsize[0], rsize[1], rsize[2]))

        def add_area(name, loc, target, energy, size):
            ld = bpy.data.lights.new(name, type="AREA")
            ld.energy = energy; ld.size = size
            lo = bpy.data.objects.new(name, ld)
            scene.collection.objects.link(lo)
            lo.location = loc
            lo.rotation_euler = (mathutils.Vector(target) - lo.location).to_track_quat("-Z", "Y").to_euler()

        t = tuple(rcen.tolist())
        add_area("Key", (t[0] - 1.3, t[1] - 1.4, t[2] + 1.4), t, 130.0, 1.4)
        add_area("Fill", (t[0] + 1.6, t[1] - 1.0, t[2] + 0.8), t, 65.0, 2.0)
        add_area("Rim", (t[0] + 0.6, t[1] + 1.2, t[2] + 1.2), t, 110.0, 1.3)

        cam_d = bpy.data.cameras.new("SliceCam")
        cam_d.sensor_width = 36.0
        cam_o = bpy.data.objects.new("SliceCam", cam_d)
        scene.collection.objects.link(cam_o)
        scene.camera = cam_o

        scene.render.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = args.samples
        scene.cycles.use_denoising = True
        scene.render.resolution_x = 1200
        scene.render.resolution_y = 800
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"

        def snap(fname, loc, target, ortho=True, ortho_scale=None, lens=65.0):
            cam_d.type = "ORTHO" if ortho else "PERSP"
            if ortho:
                cam_d.ortho_scale = ortho_scale or (span * 1.28)
            else:
                cam_d.lens = lens
            cam_o.location = mathutils.Vector(loc)
            cam_o.rotation_euler = (mathutils.Vector(target) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
            scene.render.filepath = os.path.join(args.out, fname)
            bpy.ops.render.render(write_still=True)

        d = max(1.4, span * 3.0)
        snap("slice_front_ortho.png", (t[0], t[1] - d, t[2]), t, ortho=True, ortho_scale=max(rsize[0], rsize[2]) * 1.30)
        snap("slice_top_ortho.png",   (t[0], t[1], t[2] + d), t, ortho=True, ortho_scale=max(rsize[0], rsize[1]) * 1.30)
        snap("slice_right_ortho.png", (t[0] - d, t[1], t[2]), t, ortho=True, ortho_scale=max(rsize[1], rsize[2]) * 1.30)
        dist34 = span * 2.55
        snap("slice_hero_34.png", (t[0] - 0.62 * dist34, t[1] - 0.72 * dist34, t[2] + 0.14 * dist34), t, ortho=False, lens=65.0)

    print("SLICE_AI_MESH_COMPLETE")


if __name__ == "__main__":
    main()
