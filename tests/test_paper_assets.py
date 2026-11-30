"""Behavioral tests using a synthetic, locally generated PDF only."""

from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from zipfile import ZipFile

from PIL import Image
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject, RectangleObject

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/paper-xiaohongshu/scripts/paper_assets.py"
SPEC = importlib.util.spec_from_file_location("paper_assets", SCRIPT)
assets = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(assets)


class PaperAssetsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="paper-skill-test-")
        self.base = Path(self.temp.name)
        self.pdf = self.base / "synthetic paper.pdf"
        writer = PdfWriter()
        for number in range(1, 4):
            page = writer.add_blank_page(width=240, height=320)
            font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
            page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"):
                DictionaryObject({NameObject("/F1"): writer._add_object(font)})})
            stream = DecodedStreamObject()
            stream.set_data((f"0 0 0 RG 2 w 10 10 220 300 re S\n"
                             f"0.2 0.6 0.3 rg 30 160 140 90 re f\n"
                             f"0 0 0 rg BT /F1 12 Tf 20 285 Td (DEMO ONLY - page {number}) Tj ET\n").encode("ascii"))
            page[NameObject("/Contents")] = writer._add_object(stream)
            if number == 2:
                page.cropbox = RectangleObject([10, 20, 230, 300])
                page.rotate(90)
        with self.pdf.open("wb") as output:
            writer.write(output)

    def tearDown(self):
        self.temp.cleanup()

    def run_tool(self, command, *options):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return assets.main([command, "--pdf", str(self.pdf), *map(str, options)])

    def test_extracts_text_and_visible_page_dimensions(self):
        out = self.base / "text"
        self.run_tool("extract", "--out", out)
        index = json.loads((out / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(len(index["pages"]), 3)
        self.assertIn("DEMO ONLY", (out / "page-001.txt").read_text(encoding="utf-8"))
        self.assertEqual(index["pages"][1]["width_pt"], 280)
        self.assertEqual(index["pages"][1]["height_pt"], 220)

    def test_previews_only_requested_complete_pages(self):
        out = self.base / "preview"
        self.run_tool("render", "--out", out, "--pages", "1,3", "--dpi", 72, "--backend", "pdfium")
        self.assertEqual(sorted(p.name for p in out.glob("*.png")), ["page-001.png", "page-003.png"])
        with Image.open(out / "page-001.png") as image:
            self.assertEqual(image.size, (240, 320))
            self.assertLess(min(channel[0] for channel in image.getextrema()), 100)

    def test_cropped_assets_full_cover_and_archive_scope(self):
        out = self.base / "images"
        out.mkdir()
        (out / "unlisted-private.txt").write_text("must not be bundled", encoding="utf-8")
        plan = {"source": {"title": "Synthetic test only"}, "items": [
            {"name": "01-first-page", "page": 1},
            {"name": "02-demo", "page": 3, "box": [20, 30, 210, 170]}]}
        plan_path = self.base / "plan.json"
        plan_path.write_text(json.dumps(plan), encoding="utf-8")
        archive = self.base / "images.zip"
        self.run_tool("assets", "--out", out, "--plan", plan_path, "--zip", archive,
                      "--dpi", 144, "--backend", "pdfium")
        with Image.open(out / "01-first-page.png") as image:
            self.assertEqual(image.size, (480, 640))
        with Image.open(out / "02-demo.png") as image:
            self.assertEqual(image.size, (380, 280))
            # A point inside the colored vector rectangle remains in the crop.
            red, green, blue = image.getpixel((60, 120))
            self.assertGreater(green, red)
            self.assertGreater(green, blue)
        with ZipFile(archive) as zipped:
            self.assertIsNone(zipped.testzip())
            self.assertEqual(set(zipped.namelist()), {"01-first-page.png", "02-demo.png", "manifest.json", "ATTRIBUTION.txt"})
        self.assertNotIn(str(self.base), (out / "manifest.json").read_text(encoding="utf-8"))

    def test_rejects_partial_cover_and_outside_crops(self):
        sizes = assets.page_sizes(self.pdf)
        for items in ([{"name": "01-cover", "page": 2}],
                      [{"name": "01-cover", "page": 1, "box": [0, 0, 20, 20]}],
                      [{"name": "01-cover", "page": 1}, {"name": "02-crop", "page": 3, "box": [0, 0, 999, 999]}],
                      [{"name": "01-cover", "page": 1}, {"name": "01-cover", "page": 2}]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                assets.validate_plan({"items": items}, sizes)

    def test_rotated_cropped_page_renders_in_visible_coordinates(self):
        backends = ["pdfium"] + (["poppler"] if shutil.which("pdftoppm") else [])
        for backend in backends:
            with self.subTest(backend=backend):
                image = assets.render_image(self.pdf, 2, 72, backend)
                self.assertEqual(image.size, (280, 220))
                cropped = assets.render_image(self.pdf, 2, 72, backend, [10, 15, 110, 85])
                self.assertEqual(cropped.size, (100, 70))


if __name__ == "__main__":
    unittest.main()
