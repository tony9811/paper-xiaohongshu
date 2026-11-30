#!/usr/bin/env python3
"""Extract paper text and render selected original PDF figures; no network calls."""

import argparse
import json
import logging
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def page_sizes(pdf_path):
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        sizes = []
        for index in range(len(doc)):
            page = doc[index]
            try:
                sizes.append(page.get_size())
            finally:
                page.close()
        return sizes
    finally:
        doc.close()


def page_numbers(spec, count):
    if spec == "all":
        return list(range(1, count + 1))
    selected = set()
    for part in spec.split(","):
        match = re.fullmatch(r"\s*(\d+)(?:-(\d+))?\s*", part)
        if not match:
            raise ValueError("Pages must be 'all' or a list such as 1,3-5")
        start = int(match[1])
        end = int(match[2] or start)
        if not 1 <= start <= end <= count:
            raise ValueError(f"Page range outside 1..{count}: {part}")
        selected.update(range(start, end + 1))
    return sorted(selected)


def validate_plan(plan, sizes):
    items = plan.get("items")
    if not isinstance(items, list) or not items:
        raise ValueError("Plan requires a nonempty items list")
    if not isinstance(items[0], dict) or items[0].get("page") != 1 or items[0].get("box") is not None:
        raise ValueError("First image must be the complete first PDF page (page 1, no box)")
    if not isinstance(plan.get("source", {}), dict):
        raise ValueError("source must be an object")
    names = set()
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Each plan item must be an object")
        name, page, box = item.get("name"), item.get("page"), item.get("box")
        if not isinstance(name, str) or not re.fullmatch(r"\d{2,3}-[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError("Image names must look like 01-first-page or 02-system-fig1")
        if name in names:
            raise ValueError(f"Duplicate image name: {name}")
        names.add(name)
        if type(page) is not int or not 1 <= page <= len(sizes):
            raise ValueError(f"Invalid page for {name}")
        if box is not None:
            if not isinstance(box, list) or len(box) != 4 or any(type(v) not in (int, float) or not math.isfinite(v) for v in box):
                raise ValueError(f"box must contain four finite numbers: {name}")
            x0, y0, x1, y1 = box
            width, height = sizes[page - 1]
            if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
                raise ValueError(f"Crop outside page bounds {width} x {height}: {name}")
    return items


def render_image(pdf_path, page_number, dpi, backend, box=None):
    if backend == "auto":
        backend = "poppler" if shutil.which("pdftoppm") else "pdfium"
    if backend == "poppler":
        executable = shutil.which("pdftoppm")
        if not executable:
            raise ValueError("pdftoppm not found; choose --backend pdfium")
        with tempfile.TemporaryDirectory(prefix="paper-render-") as temp:
            prefix = Path(temp) / "page"
            command = [executable, "-f", str(page_number), "-l", str(page_number),
                       "-singlefile", "-cropbox", "-r", str(dpi), "-png", str(pdf_path), str(prefix)]
            result = subprocess.run(command, capture_output=True, timeout=180)
            if result.returncode:
                detail = result.stderr.decode("utf-8", errors="replace")[-1200:]
                raise RuntimeError("Poppler render failed: " + detail)
            with Image.open(prefix.with_suffix(".png")) as opened:
                image = opened.convert("RGB")
    else:
        doc = pdfium.PdfDocument(str(pdf_path))
        try:
            page = doc[page_number - 1]
            try:
                bitmap = page.render(scale=dpi / 72)
                try:
                    image = bitmap.to_pil().convert("RGB").copy()
                finally:
                    bitmap.close()
            finally:
                page.close()
        finally:
            doc.close()
    if box is not None:
        scale = dpi / 72
        x0, y0 = (math.floor(box[i] * scale) for i in (0, 1))
        x1, y1 = (math.ceil(box[i] * scale) for i in (2, 3))
        image = image.crop((x0, y0, min(x1, image.width), min(y1, image.height)))
    return image


def extract(args, sizes):
    logging.getLogger("fontTools").setLevel(logging.ERROR)
    reader = PdfReader(args.pdf)
    index = []
    for number, page in enumerate(reader.pages, 1):
        filename = f"page-{number:03d}.txt"
        (args.out / filename).write_text(page.extract_text() or "", encoding="utf-8", errors="replace")
        width, height = sizes[number - 1]
        index.append({"page": number, "text": filename, "width_pt": width, "height_pt": height})
    write_json(args.out / "index.json", {"pages": index})
    print(f"Extracted {len(index)} pages")


def render_previews(args, sizes):
    selected = page_numbers(args.pages, len(sizes))
    for number in selected:
        image = render_image(args.pdf, number, args.dpi, args.backend)
        image.save(args.out / f"page-{number:03d}.png")
    print(f"Rendered {len(selected)} complete pages")


def create_assets(args, sizes):
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    if not isinstance(plan, dict):
        raise ValueError("Plan must be a JSON object")
    items = validate_plan(plan, sizes)
    if args.zip and args.zip.suffix.lower() != ".zip":
        raise ValueError("Archive path must end with .zip")
    rendered = []
    for item in items:
        image = render_image(args.pdf, item["page"], args.dpi, args.backend, item.get("box"))
        filename = item["name"] + ".png"
        image.save(args.out / filename)
        rendered.append({**item, "file": filename, "pixels": list(image.size)})
    source = plan.get("source", {})
    write_json(args.out / "manifest.json", {"source": source, "dpi": args.dpi,
               "coordinates": "PDF points, top-left of rotated visible page", "items": rendered})
    credit = [f"{key}: {source.get(key, 'Not supplied')}" for key in ("title", "authors", "url", "license")]
    credit += ["Changes: first page rendered in full; selected figures/tables cropped from original PDF.",
               "Source rights and permission are not verified by this script."]
    (args.out / "ATTRIBUTION.txt").write_text("\n".join(credit) + "\n", encoding="utf-8")
    if args.zip:
        args.zip.parent.mkdir(parents=True, exist_ok=True)
        filenames = [item["file"] for item in rendered] + ["manifest.json", "ATTRIBUTION.txt"]
        with ZipFile(args.zip, "w", ZIP_DEFLATED) as archive:
            for filename in filenames:
                archive.write(args.out / filename, filename)
        with ZipFile(args.zip) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("Archive integrity check failed")
    print(f"Created {len(rendered)} images; visually inspect every image before delivery")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("extract", "render", "assets"):
        command = commands.add_parser(name)
        command.add_argument("--pdf", type=Path, required=True)
        command.add_argument("--out", type=Path, required=True)
        if name != "extract":
            command.add_argument("--dpi", type=int, default=240 if name == "assets" else 100)
            command.add_argument("--backend", choices=("auto", "poppler", "pdfium"), default="auto")
        if name == "render":
            command.add_argument("--pages", default="all")
        if name == "assets":
            command.add_argument("--plan", type=Path, required=True)
            command.add_argument("--zip", type=Path)
    args = parser.parse_args(argv)
    try:
        args.pdf = args.pdf.resolve(strict=True)
        if hasattr(args, "dpi") and not 36 <= args.dpi <= 600:
            raise ValueError("DPI must be between 36 and 600")
        sizes = page_sizes(args.pdf)
        args.out.mkdir(parents=True, exist_ok=True)
        {"extract": extract, "render": render_previews, "assets": create_assets}[args.command](args, sizes)
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"Error: {error}\n")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main())
