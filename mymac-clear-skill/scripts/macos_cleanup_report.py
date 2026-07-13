#!/usr/bin/env python3
"""Read-only macOS disk analysis that emits a standalone HTML report."""
from __future__ import annotations

import argparse
import datetime as dt
import html
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

NOW = dt.datetime.now(dt.timezone.utc)
HOME = Path.home().resolve()
DEFAULT_ROOTS = [HOME / name for name in ("Desktop", "Documents", "Downloads", "Movies", "Pictures")]
CODEX_PROTECTED = ("sessions", "archived_sessions", "skills", "plugins", "visualizations", "generated_images", "sqlite", "shell_snapshots", "process_manager", "node_repl", ".tmp")


def human(n: int | float) -> str:
    n = float(n)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB": return f"{n:.1f} {unit}"
        n /= 1024


def when(ts: float | None) -> str:
    if not ts: return "未知"
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).astimezone().strftime("%Y-%m-%d")


def age_days(ts: float) -> int:
    return max(0, int((NOW.timestamp() - ts) // 86400))


def is_under(path: Path, parent: Path) -> bool:
    try: path.resolve().relative_to(parent.resolve()); return True
    except (ValueError, OSError): return False


def size_of(path: Path) -> int:
    try:
        if path.is_file() or path.is_symlink(): return path.lstat().st_size
        total = 0
        for root, dirs, files in os.walk(path, onerror=lambda _: None):
            dirs[:] = [d for d in dirs if not (Path(root) / d).is_symlink()]
            for name in files:
                try: total += (Path(root) / name).lstat().st_size
                except OSError: pass
        return total
    except OSError: return 0


def spotlight_last_used(app: Path) -> tuple[float | None, str]:
    try:
        result = subprocess.run(["mdls", "-raw", "-name", "kMDItemLastUsedDate", str(app)], text=True, capture_output=True, timeout=3)
        raw = result.stdout.strip()
        if raw and raw != "(null)":
            value = raw.replace("Z", "+00:00")
            return dt.datetime.fromisoformat(value).timestamp(), "Spotlight 最后使用"
    except (OSError, subprocess.SubprocessError, ValueError): pass
    try: return app.stat().st_mtime, "修改时间（无使用记录）"
    except OSError: return None, "未知"


def file_scan(roots: list[Path], protected: list[Path], large_bytes: int, old_days: int) -> list[dict]:
    rows = []
    for root in roots:
        if not root.exists() or any(is_under(root, p) for p in protected): continue
        for base, dirs, files in os.walk(root, onerror=lambda _: None):
            here = Path(base)
            dirs[:] = [d for d in dirs if not any(is_under(here / d, p) for p in protected) and not (here / d).is_symlink()]
            for name in files:
                p = here / name
                if any(is_under(p, x) for x in protected): continue
                try:
                    s = p.stat(); age = age_days(s.st_mtime)
                    if s.st_size >= large_bytes or age >= old_days:
                        rows.append({"path": str(p), "size": s.st_size, "date": when(s.st_mtime), "age": age,
                                     "reason": ("大型且旧" if s.st_size >= large_bytes and age >= old_days else "大型文件" if s.st_size >= large_bytes else "旧文件")})
                except OSError: pass
    return sorted(rows, key=lambda x: x["size"], reverse=True)[:300]


def apps(old_days: int) -> list[dict]:
    rows = []
    for folder in (Path("/Applications"), HOME / "Applications"):
        if not folder.exists(): continue
        for app in folder.glob("*.app"):
            used, source = spotlight_last_used(app)
            if used and age_days(used) >= old_days:
                rows.append({"path": str(app), "size": size_of(app), "date": when(used), "age": age_days(used), "source": source})
    return sorted(rows, key=lambda x: x["size"], reverse=True)


def candidates() -> list[dict]:
    groups = [
        ("用户缓存", HOME / "Library/Caches", "通常可在确认后清理；下次启动可能较慢。", "通常安全（确认后）"),
        ("应用日志", HOME / "Library/Logs", "保留近期日志用于排错；旧日志通常可审阅。", "通常安全（确认后）"),
        ("诊断报告", HOME / "Library/Logs/DiagnosticReports", "可能用于崩溃诊断；先保留最近报告。", "审阅优先"),
        ("当前用户临时文件", Path(tempfile.gettempdir()), "临时内容可能被应用重建；运行中的应用可能受影响。", "审阅优先"),
        ("废纸篓", HOME / ".Trash", "用户已删除的文件仍占空间。", "通常安全（确认后）"),
    ]
    rows = []
    for name, path, impact, risk in groups:
        if path.exists(): rows.append({"name": name, "path": str(path), "size": size_of(path), "impact": impact, "risk": risk})
    return rows


def broken_items() -> list[dict]:
    rows = []
    for root in (HOME / "Desktop", HOME / "Documents", HOME / "Downloads", HOME / "Library/Preferences"):
        if not root.exists(): continue
        count = 0
        for base, dirs, files in os.walk(root, onerror=lambda _: None):
            dirs[:] = [d for d in dirs if not (Path(base) / d).is_symlink()]
            for name in files:
                p = Path(base) / name
                try:
                    if p.is_symlink() and not p.exists(): rows.append({"path": str(p), "kind": "断开的符号链接"})
                    elif root.name == "Preferences" and p.suffix == ".plist" and count < 500:
                        count += 1
                        try:
                            with p.open("rb") as f: plistlib.load(f)
                        except Exception: rows.append({"path": str(p), "kind": "无法解析的偏好 plist"})
                except OSError: pass
    return rows[:200]


def table(rows: list[dict], columns: list[tuple[str, str]]) -> str:
    if not rows: return '<p class="empty">未发现符合当前阈值的项目。</p>'
    head = "".join(f"<th>{html.escape(label)}</th>" for label, _ in columns)
    body = "".join("<tr>" + "".join(f"<td>{html.escape(str(row.get(key, '')))}</td>" for _, key in columns) + "</tr>" for row in rows)
    return f"<div class='table-wrap'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def report(args, protected, large, old, app_rows, junk, broken) -> str:
    disk = shutil.disk_usage(HOME)
    summary = [("可用空间", human(disk.free)), ("扫描到的大/旧文件", human(sum(x['size'] for x in large))), (f"{args.old_days}+ 天未用应用", human(sum(x['size'] for x in app_rows))), ("可审阅的系统垃圾", human(sum(x['size'] for x in junk)))]
    cards = "".join(f"<div class='card'><small>{label}</small><strong>{value}</strong></div>" for label, value in summary)
    protected_list = "".join(f"<li>{html.escape(str(p))}</li>" for p in protected)
    return f"""<!doctype html><html lang='zh-CN'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Mac 磁盘清理报告</title><style>body{{font:15px -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f6f7fb;color:#1d2433;margin:0}}main{{max-width:1200px;margin:auto;padding:32px}}h1{{margin-bottom:4px}}h2{{margin-top:38px}}.note{{color:#596579}}.warn{{background:#fff5d9;border-left:4px solid #e5a91c;padding:14px;border-radius:6px}}.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px}}.card{{background:white;border-radius:12px;padding:18px;box-shadow:0 1px 3px #d9deea}}small{{display:block;color:#596579}}strong{{display:block;font-size:25px;margin-top:8px}}table{{border-collapse:collapse;width:100%;background:#fff}}th,td{{padding:10px;text-align:left;border-bottom:1px solid #e6e9ef;vertical-align:top;word-break:break-word}}th{{background:#eef2f8}}.table-wrap{{overflow:auto;border-radius:10px;box-shadow:0 1px 3px #d9deea}}.empty{{color:#596579}}code,li{{word-break:break-all}}footer{{margin:40px 0;color:#596579}}</style><main><h1>Mac 磁盘清理报告</h1><p class='note'>生成于 {html.escape(dt.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M %Z'))} · 只读扫描 · 未删除、移动或修改任何文件。</p><div class='warn'><b>请先审阅，再操作。</b> 年龄和“最后使用”仅是筛选信号；本报告不执行清理，也不把任何项目视为可自动删除。</div><h2>空间概览</h2><div class='grid'>{cards}</div><h2>大型和旧文件</h2><p class='note'>阈值：≥ {args.large_mb} MB 或 ≥ {args.old_days} 天未修改。扫描根目录：{html.escape(', '.join(map(str, args.roots)))}</p>{table([{**x, 'size': human(x['size']), 'date': x['date'], 'age': str(x['age']) + ' 天'} for x in large], [('路径','path'),('大小','size'),('日期','date'),('年龄','age'),('原因','reason')])}<h2>超过 {args.old_days} 天未使用的应用</h2><p class='note'>优先使用 Spotlight 的最后使用日期；缺失时以 app 修改时间替代并明确标注。请通过 Finder 或开发商卸载器移除，不要直接删除数据目录。</p>{table([{**x, 'size': human(x['size']), 'age': str(x['age']) + ' 天'} for x in app_rows], [('应用','path'),('大小','size'),('最后使用/替代日期','date'),('年龄','age'),('数据来源','source')])}<h2>系统垃圾与临时项（展示）</h2>{table([{**x, 'size': human(x['size'])} for x in junk], [('类别','name'),('路径','path'),('大小','size'),('影响','impact'),('风险','risk')])}<h2>可能导致异常的破损项目（诊断）</h2><p class='note'>这些是排错线索，不是批量删除清单。确认所属应用并做好备份后再处理。</p>{table(broken, [('路径','path'),('类型','kind')])}<h2>保护范围：不纳入清理建议</h2><ul>{protected_list}</ul><footer>报告只使用可访问的本地元数据；无权限、云端占位符、外接卷和受保护目录可能未被完整统计。</footer></main></html>"""


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate a read-only macOS cleanup HTML report.")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--roots", nargs="*", type=Path, default=DEFAULT_ROOTS)
    parser.add_argument("--large-mb", type=int, default=100)
    parser.add_argument("--old-days", type=int, default=30)
    args = parser.parse_args()
    if args.large_mb < 1 or args.old_days < 1: parser.error("thresholds must be positive")
    args.output = args.output.expanduser().resolve()
    args.roots = [x.expanduser().resolve() for x in args.roots]
    protected = [HOME / ".codex" / n for n in CODEX_PROTECTED] + [HOME / "Documents/Codex", Path.cwd().resolve(), args.output.parent]
    print("Scanning files (read-only)…", file=sys.stderr)
    large = file_scan(args.roots, protected, args.large_mb * 1024 * 1024, args.old_days)
    print("Checking apps and diagnostic candidates…", file=sys.stderr)
    text = report(args, protected, large, args.old_days, apps(args.old_days), candidates(), broken_items())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    print(f"Report written to {args.output}")
    return 0


if __name__ == "__main__": raise SystemExit(main())
