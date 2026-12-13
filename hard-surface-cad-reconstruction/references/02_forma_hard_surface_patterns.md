# Forma Hard-Surface Modeling Patterns & DSL Pitfalls

## 1. Verified Geometric Recipes (All Guaranteed `WT=ok, NM=0`)

### A. Multi-Station Tapered Wedge Armor via `loft` + `mirror(x)`
Never approximate forward-tapering hoods, fuselages, or sloped armor chests with constant-width `extrude2d`. Use `loft` along local `Z_loft = -Y_world`, then rotate `rot(90, 0, 0)`:
```forma
# (x, z_world, -y_world) | rot(90, 0, 0) -> (x, y_world, z_world)
# Pass stations in ASCENDING z_loft (= -y_world, i.e., rear toward front!)
shoulder = m_yellow(
  loft([
    (32.4, [(-12.9, 26.6), (-7.9, 28.4), (-7.9, 29.3), (-12.9, 27.5)]),
    (39.3, [(-11.9, 24.8), (-7.2, 26.6), (-7.2, 27.5), (-11.9, 25.7)]),
    (46.5, [(-9.6,  22.7), (-6.1, 23.9), (-6.1, 24.8), (-9.6,  23.6)])
  ], segs=24) | rot(90, 0, 0) | bevel(sharp, 0.10, segs=1) | mirror(x)
)
```
> **Note**: `mirror(x)` in Forma returns the **union of BOTH halves** (`vol = 2x`), giving exact `0.0000 cm` bilateral symmetry automatically!

### B. True Physical Armor Panel Seams (`0.15–0.20 cm`)
1. Model an inset **dark structural sub-core** (`m_dark`, inset `0.40–0.55 cm` inside outer skin).
2. Split exterior armor into separate plates separated by **`0.15–0.20 cm` physical air gaps** with `bevel(sharp, 0.08..0.16, segs=1)`.
3. Result: crisp dark recessed shadow lines even in clay/flat PBR, and zero light leakage through seams.

### C. True Recessed Cavities on Swept/Angled Faces (Zero Booleans!)
Never stick an opaque box onto a flat face for recessed headlights, intake vents, or hatches:
1. Build the front armor plate **in flat local coordinates** using `ext_xz_holes(outer_ccw, [hole_cw], y0, y1)` so the cavity opening is a real geometric through-hole.
2. Cap the back with a solid backing slab `1.2–1.6 cm` behind the front face.
3. Seat chrome reflectors, emissive LEDs, louvers, and thin wire mesh cages (`r = 0.06–0.09 cm`) **inside the recessed depth** (`Y` strictly between backing and front lip!).
4. Rotate the entire local assembly into the swept face angle (`| rot(0, 0, -19.5) | move(...)`).

### D. Boolean-Free Closed-Loop `revolve` (Tires, Rims, Flanges)
Pass a closed CCW `(r, z)` profile with `r > 0` (repeating the first point at the end) to create a **genus-1 watertight hollow solid in ~2 ms with zero `cut()` booleans**:
```forma
tire_carcass = m_rubber(
  revolve([
    (4.36, -3.10), (4.65, -3.35), (5.48, -3.48), (6.72, -3.14), (7.24, -2.58),
    (7.24,  2.58), (6.72,  3.14), (5.48,  3.48), (4.65,  3.35), (4.36,  3.10),
    (4.36, -3.10)
  ], segs=48) | rot(0, 90, 0) | smooth(angle=45, weighted=true)
)
```

### E. Hard-Angled Bent Tubes vs Smooth Organic Hoses
- **Organic braided hoses / cables**: `tube(bezier([p0, p1, p2, p3], segs=22), r=0.14, segs=8) | smooth(angle=45, weighted=true)`.
- **Heavy hydraulic-bent bullbars / rollcages**: Avoid wide mushy single splines! Pass straight segment endpoints with **2–3 tight corner-bend waypoints** (`R_bend ~ 0.8–1.0 cm`) directly to `tube([...], r=0.58, segs=16) | smooth(angle=45, weighted=true)`.

### F. Smooth Normals & High-Density Instancing
- Always append `| smooth(angle=40..45, weighted=true)` on cylinders, tubes, revolved wheels/rims, coil springs, tori, and spheres to eliminate flat polygonal faceting in Cycles.
- Use `_proto = ...` (underscore hides prototypes from scene export) + `inst(_proto, at=[...], rot=[...], group="...", name="...")` for bolts, tread blocks, louvers, and diamond-tread tiles (`500+` instances evaluate in `< 250 ms`).

---

## 2. Hard-Won Forma DSL Pitfalls Checklist

1. **NO `**` operator**: Use `x * x` instead of `x ** 2`.
2. **NO Python inline ternary (`a if c else b`)** and **NO list concatenation `+`** inside Forma expressions (`[a] + [b]` throws `arithmetic: expected number`). Generate coordinate lists in Python before emitting `.forma`, or split into two `add(..., at=...)` calls.
3. **NO piping a list directly into `add()`**: `[cyl(...) for i in range(N)] | add(...)` fails (`expected mesh`). Always start with one mesh and chain batch placement: `cyl(...) | move(...) | add(cyl(...), at=[...])`.
4. **NO `bevel(both, ...)`**: Valid selectors are ONLY `sharp`, `vertical`, `top_rim`, `bottom_rim`, `outer_rim`, `all`.
5. **NO UTF-8 BOM**: PowerShell `Set-Content -Encoding UTF8` writes a BOM (`\ufeff`) that crashes Forma (`line 1: unexpected character`). Always write `.forma` files via Python `open(..., "w", encoding="utf-8")`.
6. **NO `rot()` after `add(..., at=...)`**: Rotate prototypes BEFORE `inst()`, or pass `rot=[(rx, ry, rz), ...]`.
7. **Extrusion Orientation Macros (Exact `det = +1` Outward Winding)**:
   - `(Y, Z)` CCW profile extruded along `X ∈ [x0, x1]`: `extrude2d(poly, x0, x1) | rot(90, 0, 0) | rot(0, 0, 90)`.
   - `(X, Z)` CCW profile extruded along `Y ∈ [y0, y1]`: `extrude2d(poly, -y1, -y0) | rot(90, 0, 0)`.
   - Inner `holes=[...]` MUST be **clockwise (CW)** and strictly non-intersecting inside the CCW outer loop.
8. **Rotation Sign Sanity Checks (Check Visually in `_quad.png`!)**:
   - **Forward-upward tilted step/plate facing `-Y, +Z`**: `rot(+32, 0, 0)` raises `+Y` and tilts `+Z` normal toward `-Y` (viewer!). `rot(-32, 0, 0)` tilts `+Z` backward toward `+Y` (correct for underbody skid plates sloping down-back toward axle!).
   - **Tapered `-X` side wall narrowing toward `-Y`**: as `+Y` increases rearward, `X` becomes more negative (`dx/dy < 0`), so attachments flush to the `-X` cheek require **`rot(0, 0, +ang)`** (and **`-ang`** on `+X`).
9. **Tube/Torus Bounding Margin**: Always account for radius `r` when computing extrema (`Y_center - r >= -50.00`).
10. **Watch for `degenerate_faces > 0`**: Tight curvature in `bezier` handles or overly large `bevel` on thin plates can create `1–2` degenerate triangles; always assert `invariants.degenerate_faces == 0` in `forma inspect --json` (note `invariants` bbox is in **meters** for `.glb`, so multiply by `100` for `cm`).
