#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
crop_ref_macros.py
Extract 1:1 native-resolution macro detail crops from 2D reference photos
for L3/L4 hard-surface breakdown without resizing loss.

Usage examples:
  python crop_ref_macros.py --image hero.png --out ./crops --grid 2x2 --overlap 0.12
  python crop_ref_macros.py --image hero.png --out ./crops \
      --box hood:0.47,0.24,0.86,0.56 --box bumper:0.54,0.40,0.89,0.76
"""

import argparse
import os
from PIL import Image


def parse_box(spec):
    if ":" not in spec:
        raise argparse.ArgumentTypeError(f"Invalid --box '{spec}'. Expected name:x0,y0,x1,y1")
    name, coords = spec.split(":", 1)
    vals = [float(v.strip()) for v in coords.split(",")]
    if len(vals) != 4:
        raise argparse.ArgumentTypeError(f"Expected 4 normalized floats in '{spec}'")
    x0, y0, x1, y1 = vals
    if not (0.0 <= x0 < x1 <= 1.0 and 0.0 <= y0 < y1 <= 1.0):
        raise argparse.ArgumentTypeError(f"Normalized box coordinates out of [0,1] order: '{spec}'")
    return name.strip(), (x0, y0, x1, y1)


def main():
    ap = argparse.ArgumentParser(description="Extract 1:1 macro crops from a 2D reference image.")
    ap.add_argument("--image", required=True, help="Path to source 2D reference image")
    ap.add_argument("--out", required=True, help="Output directory for cropped PNGs")
    ap.add_argument("--grid", default="", help="Optional uniform grid e.g. '2x2' or '3x2'")
    ap.add_argument("--overlap", type=float, default=0.10, help="Fractional overlap between grid tiles (default 0.10)")
    ap.add_argument("--box", action="append", default=[], type=parse_box, help="Custom normalized crop name:x0,y0,x1,y1")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    im = Image.open(args.image).convert("RGB")
    W, H = im.size
    print(f"Loaded {args.image}: {W}x{H}")

    jobs = list(args.box)
    if args.grid:
        cols, rows = [int(v) for v in args.grid.lower().split("x")]
        ov = max(0.0, min(0.35, args.overlap))
        for r in range(rows):
            for c in range(cols):
                x0 = max(0.0, c / cols - (ov if c > 0 else 0.0))
                x1 = min(1.0, (c + 1) / cols + (ov if c < cols - 1 else 0.0))
                y0 = max(0.0, r / rows - (ov if r > 0 else 0.0))
                y1 = min(1.0, (r + 1) / rows + (ov if r < rows - 1 else 0.0))
                jobs.append((f"grid_r{r+1}_c{c+1}", (x0, y0, x1, y1)))

    if not jobs:
        # Sensible default: 4 overlapping quadrants
        jobs = [
            ("quad_tl", (0.00, 0.00, 0.56, 0.56)),
            ("quad_tr", (0.44, 0.00, 1.00, 0.56)),
            ("quad_bl", (0.00, 0.44, 0.56, 1.00)),
            ("quad_br", (0.44, 0.44, 1.00, 1.00)),
        ]

    for name, (x0, y0, x1, y1) in jobs:
        px_box = (int(round(x0 * W)), int(round(y0 * H)), int(round(x1 * W)), int(round(y1 * H)))
        out_path = os.path.join(args.out, f"crop_{name}.png")
        im.crop(px_box).save(out_path)
        print(f"  Saved {out_path} ({px_box[2]-px_box[0]}x{px_box[3]-px_box[1]})")
    print("CROPS_COMPLETE")


if __name__ == "__main__":
    main()
