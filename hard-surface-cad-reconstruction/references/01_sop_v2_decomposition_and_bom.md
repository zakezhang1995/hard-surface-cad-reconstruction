# SOP V2 Decomposition, L0–L4 Hierarchy & Maturity Tiers

## 1. Anti-Pattern Learned the Hard Way: NEVER Slice by 6 Exterior Box Faces
When decomposing complex hard-surface assets (enclosures, vehicles, mechs), **never split assemblies rigidly by Front/Back/Left/Right/Top/Bottom faces**:
- Cross-boundary elements (exhaust pipes, intake conduits, fenders, bullbar wings, frame rails, hydraulic hoses) get severed at face borders and clip through panel skins.
- Internal structural/mechanical organs end up floating without load paths.

## 2. SOP V2 Core Rule: Partition by Functional & Topological System
Always partition from **inside-out and load-bearing-first** into strictly decoupled topological systems:

| Level | Name | Role | Example (8×8 Heavy Truck) |
| :--- | :--- | :--- | :--- |
| **L0** | Master Assembly | Complete vehicle/asset + Exploded View + SVG Blueprint | `L0_HeavyTruck_8x8` / `L0_FrontNose_SuperAssembly` |
| **L1** | Functional Systems (3–5) | Major mechanical/structural subsystems | Chassis & Drivetrain; Armored Cab & Hood; Cargo/Weapon Bay; Cross-Boundary Externals |
| **L2** | Independent Sub-Assemblies | Self-contained, `--strict`-verifiable units with explicit mating contracts | Bullbar/Headlights/Skid; Multi-Panel Hood/Grille; Front Fenders; Front Axle/Brakes/Suspension; Wheels |
| **L3** | Functional Groups | Feature clusters inside an L2 sub-assembly | 12-panel split armor skin; 6-louver grille core; 9-turn coil-over + bypass strut |
| **L4** | Reusable Micro-Hardware Library | Parameterized, smooth-shaded, instanced CAD primitives (`20–35` prototypes) | Socket/countersunk bolts, seam clamps, U-grab handles, wire light cages, diamond tread tiles, heim joints, brake discs/calipers, beadlock clamps, tread blocks |

## 3. Mandatory Interface Contracts & Zero-Floating Support Graph
Before writing any Forma code, lock a JSON BOM (`resources/bom_schema_template.json`) with:
1. **Unified 100-Unit Coordinate Convention**:
   - Longest axis `L = 100.0 cm` (`Y ∈ [-50, +50]`, `-Y` Front, `+Y` Rear).
   - Strict bilateral mirror plane `X = 0.0` (`|X_min + X_max| < 0.05 cm`).
   - Strict ground contact `Z = 0.000` (`|Z_min| <= 0.03 cm`).
2. **Mating Interface Planes**: Explicitly record exact firewall planes, frame rail centers/heights, wheel centers/radii, and minimum inter-part clearances (e.g., wheel-to-fender `> 1.5 cm`, brake rotor inside rim barrel `R_brake < R_rim_inner - 0.3 cm`, ladder-to-fender `> 1.0 cm`).
3. **Physical Load-Path Connectivity**: Every L2 component must physically connect back to the chassis/base and down to `Z = 0` via real brackets, struts, hinges, or flanges — zero floating parts from undercarriage or rear views.
4. **Dual-AI-Mesh Fusion Rule (when AI 3D models have complementary errors)**:
   - Never non-uniformly squash/stretch a model to match a 2D aspect ratio (it turns circular wheels into ovals!).
   - Always normalize **isotropically** (`scale = 100.0 / L_raw`), take proportions & hero front geometry from the **Primary Spatial Truth** model, and graft missing topology (e.g., an omitted axle or rear bumper layout) from the **Secondary Donor** while recalculating uniform clearances.

## 4. Hard-Surface Maturity Tiers (Benchmarked)

| Tier | Description | Typical Scale (Hero Region) | Empirical 3D Deviation (`L=100 cm`) |
| :--- | :--- | :--- | :--- |
| **Tier 1** | Spatial blockout / coarse survey | ~20–45 parts | Silhouette `IoU ~ 0.80–0.83` |
| **Tier 2** | Full-asset multi-system Forma rebuild | ~80–100 parts total, ~50k–70k tris | Silhouette `IoU ~ 0.86`, looks mid-poly up close |
| **Tier 3** | Single-assembly L4 extreme breakdown (`bbox` + `extrude2d`) | 100+ parts + 500+ insts per region, ~85k+ tris | Mean `0.71 cm`, P90 `2.02 cm`, `≤1 cm` = `74.3%` (boxy width drift on tapered armor!) |
| **Tier 3.5** | **AI 3D Multi-Plane Slicing + `loft` Taper + Recessed Cavities + BVH Heatmap Loop** | 110+ parts + 500+ insts per region, ~86k+ tris, `250 ms` compile | **Mean `0.37 cm` (-48%), P90 `0.83 cm` (-59%), `≤1 cm` = `94.0%` (Hood `96.9%` / `≤1.5 cm` = `100%`)** |
| **Tier 4** | Tier 3.5 Geometry + Blender Cycles Procedural Weathering (AO seams + Bevel wear + World-Z dust/mud) | Same watertight CAD mesh | Studio photorealism + 100% editable CAD engineering model |

**Recommended Strategy**: Always pilot **Tier 3.5 + Tier 4** on **one Hero Super-Assembly** first, verify with the BVH error heatmap and side-by-side comparison board, then roll out across the full asset once approved.
