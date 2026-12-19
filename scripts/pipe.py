#!/usr/bin/env python3
"""video-make 流水线机械校验工具。

用法:
  python scripts/pipe.py verify  <dir> [--width 1024 --height 576 --fps 24]
  python scripts/pipe.py frames  <dir> [--fps 1 --max-per-clip 8]
  python scripts/pipe.py sheets  <dir> [--cols 4 --cell 320x180]
  python scripts/pipe.py concat  <dir> [--out final.mp4]
  python scripts/pipe.py report  <dir>   # verify+frames+sheets+concat 一键

所有命令打印精简结果，供主 agent 直接读取，避免重复文字描述。
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

WIDTH, HEIGHT, FPS = 1024, 576, 24


def run(cmd):
    """执行命令，返回 (returncode, stdout+stderr)。"""
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout.strip()


def ffprobe_json(path):
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,nb_frames,r_frame_rate,duration",
           "-show_entries", "format=duration,size", "-of", "json", str(path)]
    rc, out = run(cmd)
    if rc != 0:
        return None
    try:
        return json.loads(out)
    except Exception:
        return None


class PipeTool:
    def __init__(self, directory, width=WIDTH, height=HEIGHT, fps=FPS):
        self.dir = Path(directory)
        self.width, self.height, self.fps = width, height, fps
        self.clips = sorted(self.dir.glob("segment-*.mp4"),
                            key=lambda p: int(p.stem.split("-")[-1]))

    def verify(self):
        """校验每个片段：存在、非空、分辨率、帧数、时长、可解码。"""
        results = []
        for clip in self.clips:
            idx = int(clip.stem.split("-")[-1])
            info = ffprobe_json(clip)
            item = {"index": idx, "file": clip.name,
                    "size_bytes": clip.stat().st_size if clip.exists() else 0}
            if not info:
                item.update(ok=False, error="ffprobe 失败或文件损坏")
                results.append(item)
                continue
            stream = (info.get("streams") or [{}])[0]
            fmt = info.get("format") or {}
            w, h = stream.get("width"), stream.get("height")
            nb = stream.get("nb_frames")
            dur = float(fmt.get("duration") or stream.get("duration") or 0)
            item.update(width=w, height=h, frames=nb, duration=round(dur, 3))
            problems = []
            if w != self.width or h != self.height:
                problems.append(f"画幅{w}x{h}!={self.width}x{self.height}")
            if clip.stat().st_size < 10000:
                problems.append("文件过小")
            if not nb:
                problems.append("无帧数信息")
            if dur <= 0:
                problems.append("时长异常")
            rc, _ = run(["ffmpeg", "-v", "error", "-i", str(clip),
                         "-f", "null", "-"])
            if rc != 0:
                problems.append("解码失败")
            item["ok"] = not problems
            if problems:
                item["problems"] = problems
            results.append(item)
        total = len(results)
        passed = sum(1 for r in results if r.get("ok"))
        print(json.dumps({"command": "verify", "total": total, "passed": passed,
                          "failed": total - passed, "results": results},
                         ensure_ascii=False, indent=2))
        return results

    def frames(self, fps=1, max_per_clip=8):
        """为每个片段抽帧到 .qa-frames/<index>/，控制数量省 token。"""
        summary = []
        for clip in self.clips:
            idx = int(clip.stem.split("-")[-1])
            out_dir = self.dir / ".qa-frames" / str(idx)
            out_dir.mkdir(parents=True, exist_ok=True)
            for f in out_dir.glob("f_*.png"):
                f.unlink()
            info = ffprobe_json(clip)
            dur = 0
            if info:
                fmt = info.get("format") or {}
                dur = float(fmt.get("duration") or 0)
            # 按 duration 算采样帧率，避免长片段抽太多
            eff_fps = fps
            if dur * eff_fps > max_per_clip and dur > 0:
                eff_fps = max_per_clip / dur
            run(["ffmpeg", "-y", "-v", "error", "-i", str(clip),
                 "-vf", f"fps={eff_fps:.4f}",
                 str(out_dir / "f_%03d.png")])
            count = len(list(out_dir.glob("f_*.png")))
            summary.append({"index": idx, "frames": count, "dir": str(out_dir)})
        print(json.dumps({"command": "frames", "clips": summary},
                         ensure_ascii=False, indent=2))

    def sheets(self, cols=4, cell="320x180"):
        """把每个镜头的抽帧拼成 contact sheet，再把所有 sheet 拼成总览图。"""
        sheets = []
        for clip in self.clips:
            idx = int(clip.stem.split("-")[-1])
            fr_dir = self.dir / ".qa-frames" / str(idx)
            frames = sorted(fr_dir.glob("f_*.png"))
            if not frames:
                continue
            sheet = self.dir / ".qa-frames" / f"sheet-{idx}.jpg"
            # 用 concat demuxer + tile filter 拼图
            lst = fr_dir / "list.txt"
            lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in frames),
                           encoding="utf-8")
            w, h = [int(x) for x in cell.split("x")]
            rows = (len(frames) + cols - 1) // cols
            vf = (f"scale={w}:{h},tile={cols}x{rows}:padding=4:color=black")
            run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                 "-i", str(lst), "-vf", vf, "-frames:v", "1", "-q:v", "3",
                 str(sheet)])
            sheets.append(sheet)
        # 总览：把所有 sheet 缩放后竖向拼接
        overview = None
        if sheets:
            lst2 = self.dir / ".qa-frames" / "sheets.txt"
            lst2.write_text("".join(f"file '{s.as_posix()}'\n" for s in sheets),
                            encoding="utf-8")
            overview = self.dir / ".qa-frames" / "overview.jpg"
            run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
                 "-i", str(lst2), "-vf", "scale=640:-1,tile=1x" + str(len(sheets)),
                 "-frames:v", "1", "-q:v", "3", str(overview)])
        print(json.dumps({"command": "sheets", "sheets": [str(s) for s in sheets],
                          "overview": str(overview) if overview else None},
                         ensure_ascii=False, indent=2))

    def concat(self, out="final.mp4"):
        """按顺序拼接所有片段。"""
        if not self.clips:
            print(json.dumps({"command": "concat", "error": "无片段"}))
            return None
        target = self.dir / out
        lst = self.dir / "segments.txt"
        lst.write_text("".join(f"file '{c.name}'\n" for c in self.clips),
                       encoding="utf-8")
        rc, msg = run(["ffmpeg", "-y", "-v", "error", "-f", "concat",
                       "-safe", "0", "-i", str(lst), "-c", "copy", str(target)])
        info = ffprobe_json(target) if rc == 0 else None
        dur = 0
        if info:
            fmt = info.get("format") or {}
            dur = float(fmt.get("duration") or 0)
        print(json.dumps({"command": "concat", "out": str(target),
                          "ok": rc == 0, "duration": round(dur, 3),
                          "error": msg if rc != 0 else None}, ensure_ascii=False))
        return target

    def report(self):
        results = self.verify()
        self.frames()
        self.sheets()
        target = self.concat()
        bad = [r for r in results if not r.get("ok")]
        print(json.dumps({"command": "report", "clips": len(results),
                          "bad_clips": [r["index"] for r in bad],
                          "final": str(target) if target else None},
                         ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ["verify", "frames", "sheets", "concat", "report"]:
        p = sub.add_parser(name)
        p.add_argument("directory")
        p.add_argument("--width", type=int, default=WIDTH)
        p.add_argument("--height", type=int, default=HEIGHT)
        p.add_argument("--fps", type=float, default=FPS)
        if name == "frames":
            p.add_argument("--max-per-clip", type=int, default=8)
        if name == "sheets":
            p.add_argument("--cols", type=int, default=4)
            p.add_argument("--cell", default="320x180")
        if name == "concat":
            p.add_argument("--out", default="final.mp4")
    args = ap.parse_args()
    tool = PipeTool(args.directory, args.width, args.height,
                    int(args.fps) if float(args.fps).is_integer() else args.fps)
    if args.cmd == "verify":
        tool.verify()
    elif args.cmd == "frames":
        tool.frames(fps=args.fps, max_per_clip=getattr(args, "max_per_clip", 8))
    elif args.cmd == "sheets":
        tool.sheets(cols=args.cols, cell=args.cell)
    elif args.cmd == "concat":
        tool.concat(out=args.out)
    elif args.cmd == "report":
        tool.report()


if __name__ == "__main__":
    main()
