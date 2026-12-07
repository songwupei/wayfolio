"""Edition 批量构建：按 config/editions.yaml 跑多底图 / 多 DPI。"""

from __future__ import annotations

import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Sequence

import yaml

from .paths import ROOT

DEFAULT_CONFIG = ROOT / "config" / "editions.yaml"
PAPERS = ("a3", "a0", "a4")
OUTPUT_RE = re.compile(r"已生成\s+(.+?)：")

Runner = Callable[[Sequence[str], Path], subprocess.CompletedProcess]


class EditionError(ValueError):
    """edition 配置或构建参数错误。"""


@dataclass(frozen=True)
class EditionItem:
    basemap: str
    dpi: int = 150
    theme: str | None = None
    lang: str | None = None
    labels: str = "default"
    required: bool = False
    poster_title: str = "compact"


@dataclass(frozen=True)
class Edition:
    name: str
    paper: str
    items: tuple[EditionItem, ...]


@dataclass
class ItemResult:
    basemap: str
    dpi: int
    required: bool
    status: str
    theme: str | None = None
    pdf: str | None = None
    pages: int | None = None
    size_mb: float | None = None
    verify: str | None = None
    duration_s: float = 0.0
    error: str | None = None
    command: list[str] = field(default_factory=list)


def _parse_item(raw, edition: str, index: int) -> EditionItem:
    if not isinstance(raw, dict):
        raise EditionError(f"editions.{edition}.items[{index}] 不是映射")
    basemap = str(raw.get("basemap") or "").strip()
    if not basemap:
        raise EditionError(f"editions.{edition}.items[{index}] 缺少 basemap")
    theme = raw.get("theme")
    if theme is not None:
        theme = str(theme).strip() or None
    if theme and basemap != "vector":
        raise EditionError(
            f"editions.{edition}.items[{index}]：theme 只支持 vector，{basemap} 不能带主题"
        )
    lang = raw.get("lang")
    if lang is not None:
        lang = str(lang).strip() or None
    try:
        dpi = int(raw.get("dpi", 150))
    except (TypeError, ValueError) as exc:
        raise EditionError(
            f"editions.{edition}.items[{index}].dpi 不是整数：{raw.get('dpi')!r}"
        ) from exc
    if not 50 <= dpi <= 600:
        raise EditionError(f"editions.{edition}.items[{index}].dpi 超出 50–600：{dpi}")
    labels = str(raw.get("labels", "default"))
    if labels not in ("default", "all"):
        raise EditionError(f"editions.{edition}.items[{index}].labels 只能是 default / all")
    poster_title = str(raw.get("poster_title", "compact"))
    if poster_title not in ("compact", "full", "none"):
        raise EditionError(
            f"editions.{edition}.items[{index}].poster_title 只能是 compact / full / none"
        )
    return EditionItem(
        basemap=basemap,
        dpi=dpi,
        theme=theme,
        lang=lang,
        labels=labels,
        required=bool(raw.get("required", False)),
        poster_title=poster_title,
    )


def load_editions(path: str | Path = DEFAULT_CONFIG) -> tuple[str | None, dict[str, Edition]]:
    p = Path(path)
    if not p.exists():
        raise EditionError(f"找不到 edition 配置：{p}")
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise EditionError(f"{p} 顶层不是映射")
    raw_editions = data.get("editions") or {}
    if not isinstance(raw_editions, dict) or not raw_editions:
        raise EditionError(f"{p} 缺少 editions")
    editions: dict[str, Edition] = {}
    for name, spec in raw_editions.items():
        if not isinstance(spec, dict):
            raise EditionError(f"editions.{name} 不是映射")
        paper = str(spec.get("paper") or "").lower()
        if paper not in PAPERS:
            raise EditionError(f"editions.{name}.paper 只能是 {' / '.join(PAPERS)}，得到 {paper!r}")
        raw_items = spec.get("items") or []
        if not isinstance(raw_items, list) or not raw_items:
            raise EditionError(f"editions.{name}.items 不能为空")
        items = tuple(_parse_item(raw, str(name), i) for i, raw in enumerate(raw_items, 1))
        editions[str(name)] = Edition(str(name), paper, items)
    default = data.get("default")
    if default is not None:
        default = str(default)
        if default not in editions:
            raise EditionError(f"default edition {default!r} 不在 editions 里")
    return default, editions


def get_edition(name: str | None = None, path: str | Path = DEFAULT_CONFIG) -> Edition:
    default, editions = load_editions(path)
    key = name or default
    if not key:
        raise EditionError("没有指定 edition，且配置里没有 default")
    if key not in editions:
        raise EditionError(f"未知 edition：{key}（可选：{', '.join(sorted(editions))}）")
    return editions[key]


def expected_pdf(
    place: str,
    edition: Edition,
    item: EditionItem,
    *,
    out_root: str | Path | None = None,
) -> Path:
    base = Path(out_root) if out_root is not None else ROOT / "out"
    folder = base / Path(*[part.capitalize() for part in place.split("/")]) / edition.paper
    name = item.basemap
    if item.lang == "en" and not name.endswith("-en"):
        name += "_en"
    if item.theme:
        name += f"_{item.theme}"
    if item.labels == "all":
        name += "-all"
    if item.dpi != 150:
        name += f"_{item.dpi}dpi"
    return folder / f"{name}.pdf"


def build_command(edition: Edition, item: EditionItem, place: str, route: str = "amap") -> list[str]:
    cmd = [
        sys.executable,
        "-m",
        "wayfolio",
        "build",
        "--place",
        place,
        "--paper",
        edition.paper,
        "--basemap",
        item.basemap,
        "--dpi",
        str(item.dpi),
        "--route",
        route,
        "--poster-title",
        item.poster_title,
    ]
    if item.theme:
        cmd += ["--theme", item.theme]
    if item.lang:
        cmd += ["--lang", item.lang]
    if item.labels != "default":
        cmd += ["--labels", item.labels]
    return cmd


def _default_runner(cmd: Sequence[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True)


def _pdf_stats(path: Path) -> tuple[int, float]:
    import pymupdf

    with pymupdf.open(path) as doc:
        pages = doc.page_count
    return pages, round(path.stat().st_size / 1024 / 1024, 1)


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def _parse_pdf(stdout: str, expected: Path, cwd: Path) -> Path | None:
    match = OUTPUT_RE.search(stdout or "")
    if match:
        path = Path(match.group(1).strip())
        if not path.is_absolute():
            path = (cwd / path).resolve()
        return path
    return expected if expected.exists() else None


def _error_text(output: str) -> str | None:
    text = (output or "").strip()
    if not text:
        return None
    for marker in ("RuntimeError:", "ValueError:", "OSError:", "Exception:"):
        index = text.rfind(marker)
        if index >= 0:
            return text[index:][:1200]
    return text[-1200:]


def _result_dict(item: EditionItem, r: ItemResult) -> dict:
    data = {
        "basemap": r.basemap,
        "dpi": r.dpi,
        "theme": r.theme or item.theme,
        "required": r.required,
        "status": r.status,
        "pdf": r.pdf,
        "pages": r.pages,
        "size_mb": r.size_mb,
        "verify": r.verify,
        "duration_s": round(r.duration_s, 2),
        "error": r.error,
        "command": " ".join(r.command),
    }
    return {key: value for key, value in data.items() if value is not None and value != ""}


def run_edition(
    edition: Edition,
    place: str,
    *,
    route: str = "amap",
    only: str | None = None,
    dry_run: bool = False,
    strict: bool = False,
    report_path: str | Path | None = None,
    out_root: str | Path | None = None,
    runner: Runner | None = None,
    cwd: str | Path | None = None,
) -> int:
    items = edition.items
    if only:
        wanted = {part.strip() for part in only.split(",") if part.strip()}
        known = {item.basemap for item in items}
        unknown = wanted - known
        if unknown:
            raise EditionError(
                f"--only 含 {edition.name} 没有的底图：{', '.join(sorted(unknown))}"
            )
        items = tuple(item for item in items if item.basemap in wanted)
    if not items:
        raise EditionError(f"edition {edition.name} 没有可构建项")

    base = Path(out_root) if out_root is not None else ROOT / "out"
    workdir = Path(cwd) if cwd is not None else ROOT
    place_dir = Path(*[part.capitalize() for part in place.split("/")])
    report_suffix = ""
    if only:
        clean = "-".join(sorted({part.strip() for part in only.split(",") if part.strip()}))
        report_suffix = f"-{clean}"
    report = (
        Path(report_path)
        if report_path is not None
        else base / place_dir / edition.paper / f"build-report-{edition.name}{report_suffix}.yaml"
    )
    run = runner or _default_runner
    started = datetime.now(timezone.utc)
    started_monotonic = time.perf_counter()
    results: list[tuple[EditionItem, ItemResult]] = []

    print(f"== edition {edition.name} · {place} · {edition.paper} ==")
    for index, item in enumerate(items, 1):
        cmd = build_command(edition, item, place, route=route)
        expected = expected_pdf(place, edition, item, out_root=base)
        print(f"[{index}/{len(items)}] {item.basemap:<6} {item.dpi:>3}dpi ", end="", flush=True)

        if dry_run:
            print(f"  -> {_display_path(expected)}")
            print("    " + " ".join(cmd))
            results.append(
                (
                    item,
                    ItemResult(
                        basemap=item.basemap,
                        dpi=item.dpi,
                        required=item.required,
                        status="dry-run",
                        theme=item.theme,
                        pdf=_display_path(expected),
                        command=cmd,
                    ),
                )
            )
            continue

        t0 = time.perf_counter()
        try:
            proc = run(cmd, workdir)
            duration = time.perf_counter() - t0
            stdout = proc.stdout or ""
            output = stdout + "\n" + (proc.stderr or "")
            pdf = _parse_pdf(stdout, expected, workdir)
            status = "ok" if proc.returncode == 0 and pdf is not None and pdf.exists() else "failed"
            pages = size_mb = None
            verify = None
            if pdf is not None and pdf.exists():
                try:
                    pages, size_mb = _pdf_stats(pdf)
                except Exception:  # noqa: BLE001 - 报告不应因 PDF 统计失败而中断
                    pages = size_mb = None
                if "verify：全部通过" in output:
                    verify = "pass"
                elif "verify：" in output:
                    verify = "fail"
            error = None
            if status != "ok":
                error = _error_text(output) or f"exit {proc.returncode}"
            result = ItemResult(
                basemap=item.basemap,
                dpi=item.dpi,
                required=item.required,
                status=status,
                theme=item.theme,
                pdf=_display_path(pdf) if pdf is not None else None,
                pages=pages,
                size_mb=size_mb,
                verify=verify,
                duration_s=duration,
                error=error,
                command=cmd,
            )
        except Exception as exc:  # noqa: BLE001 - 继续跑其他版本
            duration = time.perf_counter() - t0
            result = ItemResult(
                basemap=item.basemap,
                dpi=item.dpi,
                required=item.required,
                status="failed",
                theme=item.theme,
                duration_s=duration,
                error=f"{type(exc).__name__}: {exc}",
                command=cmd,
            )

        if result.status == "ok":
            size = "?" if result.size_mb is None else f"{result.size_mb:.1f}"
            print(
                f"  ok   {result.duration_s:5.1f}s  "
                f"{result.pages or '?':>2}p  {size:>4}MB  {result.pdf}"
            )
        else:
            last = (result.error or "").strip().splitlines()
            print(f"  FAILED  {result.duration_s:5.1f}s  {last[-1] if last else ''}")
        results.append((item, result))

    failed = [result for _, result in results if result.status == "failed"]
    required_failed = [result for _, result in results if result.status == "failed" and result.required]
    finished = datetime.now(timezone.utc)
    total_duration = time.perf_counter() - started_monotonic

    if dry_run:
        print(f"\nsummary: {len(results)} dry-run  ({total_duration:.1f}s)")
    else:
        print(
            f"\nsummary: {len(results) - len(failed)} ok / {len(failed)} failed"
            f"  ({total_duration:.1f}s)"
        )
    if failed:
        for result in failed:
            kind = "required" if result.required else "optional"
            print(f"  - {result.basemap} {result.dpi}dpi [{kind}] failed")
    if not dry_run:
        payload = {
            "version": 1,
            "edition": edition.name,
            "place": place,
            "paper": edition.paper,
            "route": route,
            "started_at": started.isoformat(timespec="seconds"),
            "finished_at": finished.isoformat(timespec="seconds"),
            "duration_s": round(total_duration, 1),
            "items": [_result_dict(item, result) for item, result in results],
            "summary": {
                "ok": len(results) - len(failed),
                "failed": len(failed),
                "required_failed": len(required_failed),
                "strict": strict,
            },
        }
        report.parent.mkdir(parents=True, exist_ok=True)
        tmp = report.with_suffix(report.suffix + ".tmp")
        tmp.write_text(
            yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
            encoding="utf-8",
        )
        tmp.replace(report)
        print(f"report: {_display_path(report)}")

    if required_failed:
        return 1
    if strict and failed:
        return 1
    return 0
