# Hard-Surface 3DGS (`.ply`) Front-End Adapter Specification

When the user supplies a **3D Gaussian Splatting (3DGS / 2DGS / PGSR)** capture instead of an AI-generated FBX mesh, the downstream Forma CAD reconstruction, BVH error audit, and Cycles lookdev workflow remain **100% identical** — only a lightweight **Stage 0 Front-End Adapter** is added before Stage 1.

---

## 1. Why Hard-Surface 3DGS Is Powerful (and Its 4 Specific Pitfalls)

### Unique Advantages Over AI-Generated FBX
1. **Near-Zero Geometric Hallucination**: Multi-view photogrammetry / COLMAP constraints preserve true real-world proportions, axle counts, sweep angles, and taper ratios (unlike AI mesh generators that can drop axles or squash height).
2. **Unlimited Virtual Macro Camera for L3/L4 Details**: Any 3DGS viewer/renderer can position a virtual orthographic or macro camera `10 cm` in front of headlights, bolts, louvers, or hubs to render sharp, occlusion-free RGB + Depth + Normal reference images for L4 hardware modeling.

### 4 Pitfalls That Prevent Direct Raw Slicing
1. **Floaters (Low-Opacity Background/Sky Blobs)**: Raw Gaussian centers blow up bounding boxes unless filtered.
2. **Fluffy Thick Shells on Reflective Metal**: Standard 3DGS places Gaussians slightly inside/outside shiny hard surfaces rather than on a crisp zero-thickness skin.
3. **Arbitrary Scale & Tilted Gravity Axis**: COLMAP outputs unscaled, arbitrarily rotated scenes.
4. **Occluded Undercarriage / Deep Crevice Voids**: Unseen surfaces (underbody, wheel wells) have missing data — which Forma's parametric engineering rebuild fills in cleanly.

---

## 2. Two-Track Adapter Pipeline (`.ply` → Clean Reference for Stage 1)

### Track A — Existing Standard 3DGS `.ply` (Fast Python Preprocessing)
1. **Floater Pruning**:
   - Filter Gaussians by opacity: keep `sigmoid(opacity) >= 0.35` (or `0.50` for clean metal shells).
   - Remove oversized artifact ellipsoids (`max(exp(scale)) > P99` or scene threshold).
   - Run Statistical Outlier Removal (SOR, `k=20, std_ratio=1.5`) on surviving centers `μ`.
2. **Auto-Leveling & 100-Unit Normalization**:
   - Fit the ground plane via **RANSAC** on lowest-Z points (`Z = 0.000`).
   - Align primary longitudinal axis to `Y` via PCA + symmetry plane search (`X = 0.00`), then scale isotropically to `L = 100.0 cm`.
3. **Noise-Robust Hard-Surface Slicing**:
   - Never use raw `min/max` on noisy 3DGS slice bands!
   - Use **P95 quantile outer envelopes** + **2D RANSAC line/polygon fitting** on each `X-Z` / `X-Y` slice band to recover razor-sharp planar armor walls, taper angles, and corner vertices for Forma `loft` / `extrude2d`.
   - Optionally fuse Gaussian surface normals (smallest-scale eigenvector `v_min`) via **Screened Poisson Surface Reconstruction** (`depth=9`) into a clean reference `.obj`/`.glb` so `scripts/audit_3d_deviation.py` runs unmodified.

### Track B — Retrainable / Multi-View Source Photos (Maximum Hard-Surface Accuracy)
- Train with surface-regularized splatting specifically suited for planar hard surfaces: **2DGS** (flat surface-aligned disks), **PGSR** (planar-based Gaussian splatting), or **GOF**.
- Export the **TSDF-fused reference mesh (`.ply`/`.obj`)** directly into `scripts/slice_ai_mesh.py` and `scripts/audit_3d_deviation.py`, while rendering virtual orthographic/macro RGB + Normal crops from the trained splats for Stage 2 L4 breakdown!
