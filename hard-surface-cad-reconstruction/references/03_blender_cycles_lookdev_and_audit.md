# Blender Cycles Lookdev, Seamless Cyclorama & BVHTree 3D Error Audit

## 1. Unit Scale Rule (Forma `.glb` → Blender)
When Forma uses `units("cm")` and exports `.glb` (glTF 2.0 standard = meters), **every `1.0 cm` becomes `0.01 m` in Blender** (`L = 100 cm` → `1.00 m`).
- Always scale all Blender distances accordingly:
  - `ShaderNodeAmbientOcclusion.Distance`: `0.030 – 0.038 m` (`3.0–3.8 cm` crevice radius).
  - `ShaderNodeBevel.Radius`: `0.0024 – 0.0032 m` (`2.4–3.2 mm` crisp metallic edge highlight — larger than `0.004 m` looks airbrushed!).
  - `ShaderNodeBump.Distance`: `0.0010 – 0.0015 m`.
  - World-Z mud/dust gradient band: `Z ∈ [0.00 m, 0.21 m]`.
  - Camera `clip_start = 0.01`.

## 2. Seamless Curved Studio Cyclorama (Eliminates Harsh Horizon Lines)
Never use a flat plane alone — it produces a dark horizon cutoff line behind the asset.
- Construct a smooth L-curved cyclorama mesh (`R = 4.5 m` fillet rising cleanly into a vertical backdrop wall, `half_width = 11 m`, smooth shading), rotated around `Z` perpendicular to the hero camera azimuth (`atan2(cam_y - ty, cam_x - tx)`).
- Match cyclorama Base Color and World Background color (`(0.145, 0.152, 0.160)` neutral studio gray, `roughness = 0.88`).
- Lighting rig (4 soft area lights):
  1. **Key Softbox** (top front-right, slightly warm `(1.00, 0.99, 0.96)`, moderate energy so painted armor stays rich and never washes out pastel).
  2. **Fill Softbox** (left-front, slightly cool `(0.94, 0.97, 1.00)`, ~50% of key).
  3. **Low Undercarriage Bounce** (low front `Z = 0.08 m`, ~18% of key — reveals dark axles, springs, diff cover bolts, and tread!).
  4. **Rim Softbox** (rear-top edge separation, ~85% of key).
- Color Management (Blender 4.2+ / 5.x): `scene.view_settings.view_transform = 'AgX'`, `look = 'AgX - Medium High Contrast'` (note: `'AgX - Medium Contrast'` does NOT exist in Blender 5.3!).

## 3. Tier 4 Procedural Weathering Shader Graph
Injected non-destructively onto imported Forma PBR materials (reading each material's existing `Base Color`, `Metallic`, and `Roughness` so calibrated hues stay intact).
**Strictly skip**: emissive lamps (`MAT_LED_*`, `MAT_AMBER`, `MAT_TAIL_*`), `MAT_CHROME`, `MAT_GLASS`, `MAT_LENS_GLASS`, `MAT_MIRROR`.

For painted armor, gunmetal, cast iron, steel, rims, and rubber, chain 4 physical effects in `Principled BSDF`:
1. **Multi-scale 3D Object-Space Noise** (`NoiseTexture` coarse `scale=55..150` + fine `scale=3.2x`) for subtle color/roughness breakup + micro-bump (`0.03` painted steel → `0.11` cast iron & rubber).
2. **Crevice Grime (`ShaderNodeAmbientOcclusion`)**: `1 - AO` → `ColorRamp(0.14..0.72)` darkens panel seams, bolt wells, louvers, and recessed pockets while pushing crevice roughness to `0.88`.
3. **World-Z Vertical Mud/Dust Gradient (`Geometry.Position.Z`)**: `MapRange(0.00..0.21 → mud_strength..0.0)` multiplied by 3D noise blends warm earth-gray dust `(0.17, 0.15, 0.12)` and matte roughness `0.90` onto tires, undercarriage, axles, and lower fenders while keeping upper armor crisp.
4. **Metallic Edge Wear (`ShaderNodeBevel` dot `Geometry.Normal`)**: `(1 - dot(N, N_bevel)) * noise` → tight `ColorRamp(0.018..0.095)` reveals bright brushed steel (`metallic → 0.88, roughness → 0.24`) strictly on sharp chamfered edges (far cleaner and more CAD-topology-independent than `Pointiness`!).

## 4. Quantitative BVHTree 3D Surface Deviation & Heatmap Audit
Implemented in `scripts/audit_3d_deviation.py`:
1. Normalize the reference AI mesh (`FBX`/`OBJ`/`GLB`) isotropically into exact `1.00 m` space (`L = 1.00 m`, `X_center = 0`, `Z_min = 0`) and build `mathutils.bvhtree.BVHTree.FromPolygons(...)` over the target region.
2. Build a second `BVHTree` over the rebuilt Forma `.glb` to measure **bidirectional distances (cm)**:
   - **Model → Ref (`M→R`)**: catches oversized/protruding geometry (e.g., boxy shoulders, external headlight boxes, bloated fenders).
   - **Ref → Model (`R→M`)**: catches missing features or recessed voids.
   - **Symmetric Chamfer Mean**: `0.5 * (mean(M→R) + mean(R→M))`.
3. Bake per-corner vertex colors onto the Forma `.glb` (`0.0 cm` Emerald Green → `0.7 cm` Lime → `1.4 cm` Yellow → `2.2 cm` Orange → `>= 3.2 cm` Crimson Red) and render `error_heatmap.png`.
   - Any orange/red patch acts as an X-ray pointer showing the exact coordinate offset needed in the next Forma iteration.
