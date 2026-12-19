#!/usr/bin/env python3
"""把各镜头抽帧拼成一张成片总览图，供成片级审核（跨镜连续性/人物一致性/剧情流畅）。

用法: python scripts/overview.py <dir> [--out overview.jpg] [--cols 5] [--cell 320x180]

从 <dir>/.qa-frames/<index>/f_*.png 各取首/中/尾帧，按镜头号排列成网格，
每行标注镜头号。生成图 <dir>/.qa-frames/<out>。
"""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw


def pick_frames(folder, n=3):
    frames = sorted(folder.glob("f_*.png"))
    if not frames:
        return []
    if len(frames) <= n:
        return frames
    idxs = [0, len(frames) // 2, len(frames) - 1][:n]
    return [frames[i] for i in idxs]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory")
    ap.add_argument("--out", default="overview.jpg")
    ap.add_argument("--cols", type=int, default=5)
    ap.add_argument("--cell", default="320x180")
    args = ap.parse_args()

    base = Path(args.directory) / ".qa-frames"
    cell_w, cell_h = [int(x) for x in args.cell.split("x")]
    label_h = 22
    rows = []

    for idx_dir in sorted(base.iterdir(), key=lambda p: int(p.name) if p.name.isdigit() else 999):
        if not idx_dir.is_dir() or not idx_dir.name.isdigit():
            continue
        frames = pick_frames(idx_dir)
        if not frames:
            continue
        row = []
        for f in frames:
            im = Image.open(f).convert("RGB").resize((cell_w, cell_h))
            row.append(im)
        rows.append((idx_dir.name, row))

    if not rows:
        print("no frames found")
        return

    per_row = args.cols
    sub_cols = max(1, per_row // 3)  # 每镜3帧占几列
    n_rows = (len(rows) + sub_cols - 1) // sub_cols
    sheet = Image.new("RGB", (cell_w * per_row, (cell_h + label_h) * n_rows), (20, 20, 20))
    draw = ImageDraw.Draw(sheet)

    for i, (label, imgs) in enumerate(rows):
        block = i % sub_cols
        line = i // sub_cols
        x0 = block * 3 * cell_w
        y0 = line * (cell_h + label_h)
        draw.text((x0 + 4, y0 + 4), f"camera-{label}", fill=(255, 255, 255))
        for j, im in enumerate(imgs):
            sheet.paste(im, (x0 + j * cell_w, y0 + label_h))

    out = base / args.out
    sheet.save(out, quality=88)
    print(f"overview: {out} ({sheet.width}x{sheet.height}, {len(rows)} clips)")


if __name__ == "__main__":
    main()
