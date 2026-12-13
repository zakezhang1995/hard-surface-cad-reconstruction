---
name: hard-surface-cad-reconstruction
description: >-
  Industrial hard-surface 3D CAD reconstruction workflow combining AI-generated 3D meshes
  (FBX/OBJ/GLB or 3DGS) with high-res 2D reference photos to build watertight, multi-level
  (L0-L4) parametric models in Forma and render photorealistic comparisons in Blender Cycles.
  Use whenever the user asks to reverse-engineer, decompose, or rebuild mechs, vehicles,
  enclosures, machinery, or complex hard-surface assets from 2D concept art and/or AI 3D
  models, or wants an engineering-grade breakdown, 3D slice fitting, BVH error heatmap audit,
  and Cycles procedural lookdev verification.
---

# Hard-Surface CAD Reconstruction (AI 3D Prior + 2D Macro Breakdown + Forma + Blender)

This skill encodes a battle-tested, empirically validated pipeline for turning noisy AI 3D meshes and 2D concept/reference photos into **strictly watertight (`WT=ok, NM=0`), multi-part (`100+` parts, `500+` instanced L4 hardware), editable CAD-grade hard-surface models**.

> **Core Principle**: Use **AI 3D meshes for true 3D macro envelopes, wedge tapers, sweep angles, and cross-sections** (never trust them for micro-details or structural counts), use **1:1 cropped 2D photos for L3/L4 mechanical topology**, rebuild **all solids parametrically in Forma**, and close the loop with **quantitative 3D BVH deviation heatmaps + mandatory visual inspection**.

---

## Environment & Prerequisites

- **Forma CLI** (`forma` or `forma.exe` v0.4+, or Forma MCP server): parametric watertight CAD kernel (`eval --scene --unit cm --strict`, `inspect --json`, `render`, `draw`).
- **Blender 4.2+ / 5.x** (`blender` / `blender.exe`): headless FBX/OBJ/GLB slicing, BVHTree 3D deviation audit, and Cycles CPU/GPU studio rendering.
- **Python 3.9+** with `numpy` and `Pillow` (`PIL`).
- On Windows PowerShell 5.1: **never use `&&` or `||`** (use `;`), always set `$env:PYTHONUTF8="1"`, and pass Blender scripts via `--background --python-exit-code 1 --python <script.py>` (never inline multiline `--python-expr`).

---

## 7-Stage Industrial Workflow

Follow these stages in order. **Never modify original user assets** (`.fbx`, `.fbm`, `.png`, `.ply`); always write outputs into clean numbered stage folders.

### Stage 0 — Input Triage, Hallucination Audit & 100-Unit Coordinate Lock
1. Inventory all 2D photos and 3D AI meshes (`.fbx`/`.glb`/`.obj`/`.ply`).
2. **Audit AI 3D meshes for structural hallucinations** before trusting any dimension:
   - Check part counts vs 2D reference (e.g., missing axles, extra/swapped exhausts, left-right inversions).
   - Check aspect ratio (`H/L`, `W/L`) and wheel circularity (detect vertical squash).
   - If multiple flawed AI models exist, designate **one Primary Spatial Truth** (best proportions/front) and **one Secondary Topology Donor** (e.g., missing rear axle/fender topology) for fusion.
   - If the 3D prior is a **3DGS (`.ply`)**, follow [3DGS Adapter Spec](./references/04_3dgs_input_adapter_spec.md) to prune floaters and extract a clean reference surface before Stage 1.
3. **Lock the Global 100-Unit Engineering Coordinate System** (`units("cm")`, Forma Right-Handed Z-up):
   - Longest axis `L = 100.0 cm`: `Y ∈ [-50.00, +50.00]` (`-Y` = Front, `+Y` = Rear).
   - Bilateral mirror plane at `X = 0.00` (`-X` = Vehicle/Object Right, `+X` = Left).
   - Strict ground contact plane at `Z = 0.000`.

### Stage 1 — Multi-Plane 3D Cross-Section Slicing (Never Stop at `bbox`!)
Bounding boxes alone produce flat "boxy" extrusions and `1.5–3.0 cm` shape errors on tapered surfaces. Extract actual **3D cross-section slices** from the aligned AI mesh:
```bash
blender --background --python-exit-code 1 --python ./scripts/slice_ai_mesh.py -- \
  --input "<ai_model.fbx>" --out "<stage1_dir>" --y-min -50.5 --y-max -23.5 --render-views
```
- Inspect the generated `slice_front_ortho.png`, `slice_top_ortho.png`, `slice_hero_34.png`, and `slices_data.json`.
- Record exact **forward/vertical taper curves** (`X_half(y)`), **sweep-back plan angles** (`Y_front(x)` at key `Z` levels), **recessed pocket depths**, and **tubular corner knees**.

### Stage 2 — 1:1 Native-Pixel Macro Breakdown & SOP V2 Engineering BOM
1. Extract native-resolution zoomed crops of every high-detail region from the 2D reference photos:
   ```bash
   python ./scripts/crop_ref_macros.py --image "<hero_photo.png>" --out "<crops_dir>" --grid 2x2
   ```
   (Or pass custom `--box name:x0,y0,x1,y1` normalized `[0..1]` boxes for key zones like bullbar, hood, wheel/suspension, joints.)
2. **Read every cropped image directly** and catalog all visible L3/L4 details (fastener counts, louver fin counts, wire cage bar grids, seam clamps, diamond tread, hub bolt circles, hydraulic lines).
3. Author the **L0→L4 Engineering BOM** using [BOM Schema Template](./resources/bom_schema_template.json) and the strict rules in [SOP V2 Decomposition Guide](./references/01_sop_v2_decomposition_and_bom.md):
   - **Partition by functional/topological system** (e.g., Chassis/Suspension, Armored Shell, Cross-Boundary Externals/Piping) — **NEVER slice blindly by 6 exterior box faces** (causes severed pipes and clipping).
   - Define explicit **Interface Contracts** (mating planes, frame rail cross-sections, minimum clearances `> 0.5 cm`) and a **Zero-Floating Load-Path Graph** (every part physically supported to ground).

### Stage 3 — Single Hero Super-Assembly Pilot First (Tier 3.5 Standard)
Before modeling an entire multi-assembly machine at extreme detail, **pilot ONE high-visual-weight Super-Assembly** (e.g., front nose, mech head, main manifold) down to L4 so the user can approve the quality ceiling before full rollout:
1. Start from [Common Materials & Macros](./resources/common_industrial_materials_macros.forma).
2. **Build L4 Micro-Hardware Libraries first** (`lib_fasteners.forma`, `lib_optics_armor.forma`, `lib_mechanical.forma`, `lib_wheels_or_joints.forma`) + a standalone `L4_hardware_showcase.forma` verified with `--strict`.
3. **Apply Tier 3.5 Hard-Surface CAD Techniques** (full recipes & pitfalls in [Forma Hard-Surface Patterns](./references/02_forma_hard_surface_patterns.md)):
   - **True 3D Tapered Armor**: Use multi-station `loft([(z_station, poly), ...]) | rot(90, 0, 0)` driven directly by Stage 1 slices + `mirror(x)` instead of constant-width `extrude2d`.
   - **Physical Panel Seams**: Build a dark recessed structural sub-core (`0.35–0.50 cm` inset), then mount separate beveled armor plates with explicit **`0.15–0.20 cm` physical air gaps**.
   - **True Recessed Cavities (Headlights/Vents/Hatches)**: Cut real through-openings via `ext_xz_holes` / `ext_yz_holes` in local flat coordinates, seat recessed interiors + fine wire cages strictly inside, then rotate the whole sub-assembly into the swept-back face angle. Never bolt opaque rectangular boxes onto flat faces.
   - **Boolean-Free Curved Parts**: Use closed-loop `revolve` (genus-1 tires/rims/flanges) + `tube(bezier(...))` (pipes/hoses/rollcages) + `smooth(angle=40..45, weighted=true)`. Avoid `cut()` inside loops; use `inst(..., at=..., rot=...)` for dense micro-hardware (`500+` instances compile in `< 300 ms`).
   - **Flush Angled Attachments**: When placing hatches, louvers, or bolts on a tapered/swept surface, rotate them by the exact surface slope angle (`atan2(dx, dy)` — verify sign visually!).
4. Generate both **L0 Assembled** and **L0 Exploded** views plus a dimensioned `.svg` blueprint.

### Stage 4 — Strict Manifold & Spatial Envelope Gate
Every `.forma` target (L4 showcase, every L2 sub-assembly, L0 master, L0 exploded) MUST pass:
```bash
forma eval --scene --unit cm --strict --out "<out.glb>" --render "<out_quad.png>" --view quad --size 1200 "<script.forma>"
forma inspect --unit cm --json "<out.glb>"
```
Hard pass criteria (read `invariants` in `forma inspect --json`, converting meters `× 100` to `cm`):
- `watertight == true`, `non_manifold_edges == 0`, `degenerate_faces == 0`.
- Ground contact `|bbox_min.z| <= 0.03 cm`, bilateral symmetry `|bbox_min.x + bbox_max.x| < 0.05 cm`, envelope limits matched within `0.10 cm`.
- **Inspect every L2 `_quad.png` and L0 `_quad.png` visually before moving to Blender** to catch angle-sign flips or gaps in 5 seconds.

### Stage 5 — Quantitative 3D BVHTree Surface Deviation Audit & Heatmap Loop
Replace subjective eyeballing with exact millimeter 3D surface error measurement against the aligned AI mesh:
```bash
blender --background --python-exit-code 1 --python ./scripts/audit_3d_deviation.py -- \
  --ref-mesh "<ai_model.fbx>" --model-glb "<L0.glb>" --out-dir "<audit_dir>" \
  --y-max -23.8 --zones-preset auto
```
- Review `deviation_report.json` and **`error_heatmap.png`** (`Green < 0.7 cm`, `Yellow ~1.4 cm`, `Red >= 3.0 cm`).
- Target benchmarks (normalized `L = 100 cm`):
  - Outer skin `≤ 1.0 cm` fit rate **`≥ 90%`** (`≤ 1.5 cm` **`≥ 98%`**);
  - Overall Model→Ref mean error **`< 0.50 cm`**, key hero zones **`< 0.55 cm`**;
- Any red/orange zone (`> 1.5 cm`) directly reveals exact coordinate corrections to feed back into Stage 3.

### Stage 6 — Dual-Pass Cycles Studio Lookdev & Mandatory Visual Self-Check
Render BOTH **Pure Forma Geometry (Flat PBR)** and **Tier 4 Procedural Weathering** on a seamless curved studio cyclorama (no harsh floor horizon line!):
```bash
blender --background --python-exit-code 1 --python ./scripts/render_cycles_lookdev.py -- \
  --glb "<L0.glb>" --out-dir "<renders_dir>" --samples 48 --dual-pass --mud-gradient
```
See [Blender Cycles Lookdev & Audit Guide](./references/03_blender_cycles_lookdev_and_audit.md) for camera framing math, `AgX` tone mapping, and procedural shader node profiles (AO seam dirt + `ShaderNodeBevel` metallic edge wear + World-Z vertical dust/mud gradient, strictly preserving emissive/chrome/glass materials).

**Mandatory Visual Self-Check Gate** (inspect every render directly before reporting):
- Are recessed lights/optics actually visible and glowing (not occluded by solid backing)?
- Do angled tread plates/steps/louvers tilt toward the viewer (check `rot(+θ)` vs `rot(-θ)` sign)?
- Are tires flush on the ground plane, brakes/calipers tucked inside wheel barrels, and all rods/brackets connected with zero floating stubs?
- Is the comparison board (`Original 2D` | `AI Mesh` | `Pure CAD` | `Tier 4 Lookdev` + `3D Error Heatmap`) cleanly framed with zero cropped text or clipped silhouettes?

### Stage 7 — Report & Rollout Decision
Write a concise `BUILD_REPORT.md` citing only directly verified files and numbers (`parts`, `insts`, `verts`, `tris`, compile `ms`, `WT=ok NM=0`, BVH mean/P90/`≤1cm`%), present the side-by-side comparison board, and confirm with the user before rolling out the approved Tier 3.5 depth across remaining assemblies.

---

## Reference Index (Read On-Demand)
- [SOP V2 Decomposition, L0–L4 Hierarchy & Maturity Tiers](./references/01_sop_v2_decomposition_and_bom.md)
- [Forma Hard-Surface Modeling Patterns & DSL Pitfalls](./references/02_forma_hard_surface_patterns.md)
- [Blender Cycles Lookdev, Cyclorama & BVH Error Audit](./references/03_blender_cycles_lookdev_and_audit.md)
- [Hard-Surface 3DGS (`.ply`) Front-End Adapter Spec](./references/04_3dgs_input_adapter_spec.md)
- [Cross-PC Installation & Migration Guide](./README_MIGRATION.md)
