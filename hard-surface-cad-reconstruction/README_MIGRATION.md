# Cross-PC Portability & Installation Guide (`hard-surface-cad-reconstruction`)

This skill folder is **100% self-contained and path-agnostic** — copy this single directory to any Windows, macOS, or Linux machine to reuse the entire hard-surface CAD reconstruction workflow, references, templates, and Blender/Python CLI scripts.

---

## 1. Where to Copy This Folder on Another Computer

Choose either **Global** (available in every workspace on that computer) or **Workspace-Local** (checked into a specific project/Git repo):

| Target Scope | Destination Path |
| :--- | :--- |
| **Global (Windows)** | `%USERPROFILE%\.agents\skills\hard-surface-cad-reconstruction\` |
| **Global (macOS / Linux)** | `~/.agents/skills/hard-surface-cad-reconstruction/` |
| **Workspace / Git Repo (Any OS)** | `<your_project_root>/.agents/skills/hard-surface-cad-reconstruction/` |

> Antigravity automatically discovers `SKILL.md` under `.agents/skills/<name>/SKILL.md` (workspace takes priority over global if both exist).

---

## 2. Software Dependencies on the Target Computer

1. **Forma CLI (v0.4+)** — either:
   - Native binary (`forma` / `forma.exe`) on `PATH` (or built from source via `cargo build --release`), **or**
   - Zero-install npm CLI: `npx -y forma-3d` (and optional MCP server `npx -y -p forma-3d forma-3d-mcp`).
2. **Blender 4.2+ or 5.x** (`blender` / `blender.exe`) — used strictly headless (`--background`) for FBX slicing, BVHTree 3D deviation heatmaps, and Cycles studio rendering.
3. **Python 3.9+** with `numpy` and `Pillow`:
   ```bash
   pip install numpy pillow
   ```
   *(Blender's bundled Python already includes `numpy`, `bmesh`, and `mathutils.bvhtree`.)*

---

## 3. Quick Smoke Test After Copying to a New PC

Run these 3 one-line checks from inside the skill directory:

```bash
# 1. Verify Forma CLI
forma --version

# 2. Verify Python macro cropper
python ./scripts/crop_ref_macros.py --help

# 3. Verify Blender headless scripts parse cleanly
blender --background --python-exit-code 1 --python ./scripts/slice_ai_mesh.py -- --help
blender --background --python-exit-code 1 --python ./scripts/audit_3d_deviation.py -- --help
blender --background --python-exit-code 1 --python ./scripts/render_cycles_lookdev.py -- --help
```

---

## 4. How to Trigger on the New Computer

Once installed, simply prompt the agent naturally, for example:
- 「使用 `hard-surface-cad-reconstruction` 技能，结合当前目录的原图和 AI 生成的 FBX，先对车头/头部做一轮 Tier 3.5 切片拟合试点并输出 3D 误差热力图对比板。」
- 「按我们的硬表面逆向工作流，先对这个 3D 模型做多平面截面切片和 L0→L4 拆解清单，再在 Forma 中全水密重建。」
