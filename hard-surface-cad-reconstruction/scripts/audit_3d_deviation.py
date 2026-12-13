#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
audit_3d_deviation.py (Blender Headless CLI)
Compute exact bidirectional BVHTree 3D surface deviation (in cm on L=100 cm scale)
between an isotropically normalized reference AI mesh (FBX/GLB/OBJ/PLY) and a rebuilt
Forma .glb model, and render a green-to-red 3D surface error heatmap.

Usage:
  blender --background --python-exit-code 1 --python audit_3d_deviation.py -- \
    --ref-mesh model_b.fbx --model-glb L0.glb --out-dir ./audit --y-max -23.8
"""

import argparse
import json
import os
import sys


def parse_args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="BVHTree 3D surface deviation audit & heatmap renderer.")
    ap.add_argument("--ref-mesh", required=True, help="Reference AI mesh (.fbx/.glb/.obj/.ply)")
    ap.add_argument("--model-glb", required=True, help="Rebuilt Forma .glb (exported with units='cm')")
    ap.add_argument("--out-dir", required=True, help="Output directory for JSON report and error_heatmap.png")
    ap.add_argument("--y-min", type=float, default=-50.5, help="ROI min Y in cm (default -50.5)")
    ap.add_argument("--y-max", type=float, default=50.5, help="ROI max Y in cm (default 50.5)")
    ap.add_argument("--red-cm", type=float, default=3.2, help="Error threshold (cm) mapped to crimson red (default 3.2)")
    ap.add_argument("--samples", type=int, default=16, help="Cycles samples for heatmap render (default 16)")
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


def dist_to_color(d_cm, red_cm):
    t = max(0.0, min(1.0, d_cm / max(0.1, red_cm)))
    if t < 0.25:
        u = t / 0.25
        return (0.08 + 0.22 * u, 0.65 + 0.25 * u, 0.32 - 0.17 * u, 1.0)
    if t < 0.55:
        u = (t - 0.25) / 0.30
        return (0.30 + 0.68 * u, 0.90 - 0.05 * u, 0.15 - 0.10 * u, 1.0)
    if t < 0.80:
        u = (t - 0.55) / 0.25
        return (0.98, 0.85 - 0.45 * u, 0.05, 1.0)
    u = (t - 0.80) / 0.20
    return (0.98 - 0.13 * u, 0.40 - 0.34 * u, 0.05 + 0.05 * u, 1.0)


def main():
    args = parse_args()
    import bpy
    import mathutils
    from mathutils.bvhtree import BVHTree
    import numpy as np

    os.makedirs(args.out_dir, exist_ok=True)
    y_min_m = args.y_min / 100.0
    y_max_m = args.y_max / 100.0

    # 1. Load & isotropically normalize reference mesh into 1.00 m space
    import_any_mesh(args.ref_mesh)
    mesh_objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    all_pts = []
    for o in mesh_objs:
        n = len(o.data.vertices)
        co = np.empty(n * 3, dtype=np.float32)
        o.data.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(o.matrix_world, dtype=np.float32)
        all_pts.append(co @ M[:3, :3].T + M[:3, 3])
    full = np.vstack(all_pts)
    bmin, bmax = full.min(axis=0), full.max(axis=0)
    scale_m = 1.0 / float(bmax[1] - bmin[1])
    x0 = float((bmin[0] + bmax[0]) * 0.5)
    y0 = float((bmin[1] + bmax[1]) * 0.5)
    z0 = float(bmin[2])

    ref_verts, ref_polys = [], []
    v_off = 0
    for o in mesh_objs:
        me = o.data
        n = len(me.vertices)
        co = np.empty(n * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        M = np.array(o.matrix_world, dtype=np.float32)
        pts = co @ M[:3, :3].T + M[:3, 3]
        pts[:, 0] = (pts[:, 0] - x0) * scale_m
        pts[:, 1] = (pts[:, 1] - y0) * scale_m
        pts[:, 2] = (pts[:, 2] - z0) * scale_m
        if pts[:, 1].max() < y_min_m or pts[:, 1].min() > y_max_m:
            continue
        keep = (pts[:, 1] >= y_min_m) & (pts[:, 1] <= y_max_m)
        if not keep.any():
            continue
        idx_map = np.full(n, -1, dtype=np.int32)
        kept_idx = np.where(keep)[0]
        idx_map[kept_idx] = np.arange(len(kept_idx), dtype=np.int32) + v_off
        for vi in kept_idx:
            p = pts[vi]
            ref_verts.append((float(p[0]), float(p[1]), float(p[2])))
        me.calc_loop_triangles()
        for tri in me.loop_triangles:
            i0, i1, i2 = idx_map[tri.vertices[0]], idx_map[tri.vertices[1]], idx_map[tri.vertices[2]]
            if i0 >= 0 and i1 >= 0 and i2 >= 0:
                ref_polys.append((int(i0), int(i1), int(i2)))
        v_off += len(kept_idx)

    ref_bvh = BVHTree.FromPolygons(ref_verts, ref_polys)
    ref_np = np.array(ref_verts, dtype=np.float32)
    ref_sample = ref_np[::max(1, len(ref_np) // 45000)]

    # 2. Load rebuilt Forma GLB, measure M->R, bake vertex colors, build Model BVH
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=args.model_glb)
    scene = bpy.context.scene

    hm_mat = bpy.data.materials.new("HeatmapMat")
    hm_mat.use_nodes = True
    nt = hm_mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "DevColor"
    nt.links.new(vcol.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Metallic"].default_value = 0.05

    m_verts, m_polys = [], []
    m2r_dists = []
    m_off = 0
    for o in scene.objects:
        if o.type != "MESH":
            continue
        me = o.data
        mw = o.matrix_world
        world_v = [mw @ v.co for v in me.vertices]
        for p in world_v:
            m_verts.append((p.x, p.y, p.z))
        me.calc_loop_triangles()
        for tri in me.loop_triangles:
            m_polys.append((tri.vertices[0] + m_off, tri.vertices[1] + m_off, tri.vertices[2] + m_off))
        m_off += len(world_v)

        ca = me.color_attributes.get("DevColor") or me.color_attributes.new(name="DevColor", type="BYTE_COLOR", domain="CORNER")
        v_d = []
        for p in world_v:
            _, _, _, dist = ref_bvh.find_nearest(p)
            d_cm = float(dist) * 100.0 if dist is not None else args.red_cm
            v_d.append(d_cm)
            m2r_dists.append(d_cm)
        for poly in me.polygons:
            for li in poly.loop_indices:
                ca.data[li].color = dist_to_color(v_d[me.loops[li].vertex_index], args.red_cm)
        me.materials.clear()
        me.materials.append(hm_mat)

    model_bvh = BVHTree.FromPolygons(m_verts, m_polys)
    r2m_dists = []
    for p in ref_sample:
        _, _, _, dist = model_bvh.find_nearest(mathutils.Vector((float(p[0]), float(p[1]), float(p[2]))))
        r2m_dists.append(float(dist) * 100.0 if dist is not None else args.red_cm)

    def summarize(arr):
        a = np.array(arr, dtype=np.float32)
        return {
            "mean_cm": round(float(a.mean()), 3),
            "median_cm": round(float(np.median(a)), 3),
            "p90_cm": round(float(np.percentile(a, 90)), 3),
            "rmse_cm": round(float(np.sqrt(np.mean(a * a))), 3),
            "pct_within_1cm": round(float((a <= 1.0).mean() * 100.0), 1),
            "pct_within_1_5cm": round(float((a <= 1.5).mean() * 100.0), 1),
        }

    m2r = summarize(m2r_dists)
    r2m = summarize(r2m_dists)
    report = {
        "ref_mesh": args.ref_mesh,
        "model_glb": args.model_glb,
        "roi_y_cm": [args.y_min, args.y_max],
        "model_to_ref": m2r,
        "ref_to_model": r2m,
        "chamfer_mean_cm": round(0.5 * (m2r["mean_cm"] + r2m["mean_cm"]), 3),
    }
    json_path = os.path.join(args.out_dir, "deviation_report.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    # 3. Auto-framed Cycles heatmap render
    m_np = np.array(m_verts, dtype=np.float32)
    mn, mx = m_np.min(axis=0), m_np.max(axis=0)
    cen = (mn + mx) * 0.5
    span = float(max(mx - mn))

    world = bpy.data.worlds.new("HMWorld")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.12, 0.13, 0.15, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.85

    ld = bpy.data.lights.new("HMLight", type="AREA")
    ld.energy = 120.0; ld.size = 2.0
    lo = bpy.data.objects.new("HMLight", ld)
    scene.collection.objects.link(lo)
    lo.location = (float(cen[0]) - 1.1, float(cen[1]) - 1.2, float(cen[2]) + 1.1)
    lo.rotation_euler = (mathutils.Vector(cen.tolist()) - lo.location).to_track_quat("-Z", "Y").to_euler()

    cam_d = bpy.data.cameras.new("HMCam")
    cam_d.lens = 65.0
    cam_o = bpy.data.objects.new("HMCam", cam_d)
    scene.collection.objects.link(cam_o)
    scene.camera = cam_o
    d = span * 2.50
    cam_o.location = mathutils.Vector((float(cen[0]) - 0.62 * d, float(cen[1]) - 0.72 * d, float(cen[2]) + 0.18 * d))
    cam_o.rotation_euler = (mathutils.Vector(cen.tolist()) - cam_o.location).to_track_quat("-Z", "Y").to_euler()

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = args.samples
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 720
    hm_path = os.path.join(args.out_dir, "error_heatmap.png")
    scene.render.filepath = hm_path
    bpy.ops.render.render(write_still=True)

    print("DEVIATION_REPORT:", json.dumps(report, ensure_ascii=False))
    print("HEATMAP_SAVED:", hm_path)


if __name__ == "__main__":
    main()
