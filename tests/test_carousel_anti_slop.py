import tempfile
import unittest
from pathlib import Path

from src.audit.visual_slop_linter import VisualSlopError, VisualSlopLinter
from src.production.creative_director import CreativeDirectorAgent


class TestCarouselAntiSlop(unittest.TestCase):
    def setUp(self) -> None:
        self.linter = VisualSlopLinter()
        self.director = CreativeDirectorAgent()

    def test_assign_weekly_carousel_directions_unique_and_watermark_free(self) -> None:
        ids = ["w1-car-01", "w1-car-02", "w1-car-03", "w1-car-04"]
        dirs = self.director.assign_weekly_carousel_directions(ids)
        self.assertEqual(len(dirs), 4)
        self.assertEqual(len({d["paradigm_id"] for d in dirs}), 4)
        self.assertEqual(len({d["layout_signature"] for d in dirs}), 4)
        self.assertTrue(all(d["brand_mark"] is None for d in dirs))
        self.assertTrue(all(d["show_watermark"] is False for d in dirs))

    def test_detects_template_brand_mark_and_flat_primitive_monopoly(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cdir = Path(td) / "car-bad"
            (cdir / "src").mkdir(parents=True)
            (cdir / "src" / "main.js").write_text(
                "ctx.fillText('PULSE MEDIA', 100, 100);\n"
                + ("ctx.fillRect(0, 0, 100, 100);\n" * 6),
                encoding="utf-8",
            )
            res = self.linter.audit_carousel(cdir)
            self.assertFalse(res["passed"])
            rules = {v["rule"] for v in res["violations"]}
            self.assertIn("BANNED_UNRELATED_BRAND_MARK", rules)
            self.assertIn("CAROUSEL_FLAT_PRIMITIVE_MONOPOLY", rules)
            self.assertIn("CAROUSEL_SEAM_ISOLATION", rules)

    def test_detects_sibling_layout_clones(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            c1 = root / "car-1"
            c2 = root / "car-2"
            shared_code = (
                "function drawPillCentered(ctx) { ctx.drawImage(img, 0, 0); }\n"
                "function drawWordCentered(ctx) {}\n"
                "const FLOOR = 1090;\n"
                "export const WORLD_SEAM_STRADDLE = true;\n"
            )
            for c in (c1, c2):
                (c / "src").mkdir(parents=True)
                (c / "src" / "scene.js").write_text(shared_code, encoding="utf-8")

            with self.assertRaises(VisualSlopError):
                self.linter.audit_carousel(c1, sibling_dirs=[c2], raise_on_error=True)

    def test_real_3d_world_passes_with_distinct_sibling(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            c1 = root / "car-glass-3d"
            c2 = root / "car-collage"
            (c1 / "src").mkdir(parents=True)
            (c2 / "src").mkdir(parents=True)
            (c1 / "src" / "main.js").write_text(
                "import * as THREE from 'three';\n"
                "const cam = new THREE.PerspectiveCamera(35, 1, 10, 5000);\n"
                "cam.setViewOffset(5400, 1350, 0, 0, 1080, 1350);\n"
                "const seamScene = new THREE.Scene();\n",
                encoding="utf-8",
            )
            (c2 / "src" / "collage.js").write_text(
                "// WorldCamera perspective: 1100px SVG feDisplacementMap fluted glass\n"
                "export const straddle = [1080, 2160, 3240, 4320];\n"
                "const img = '<img src=\"cutout.png\" />';\n",
                encoding="utf-8",
            )
            r1 = self.linter.audit_carousel(c1, sibling_dirs=[c2])
            r2 = self.linter.audit_carousel(c2, sibling_dirs=[c1])
            self.assertTrue(r1["passed"], r1)
            self.assertTrue(r2["passed"], r2)


if __name__ == "__main__":
    unittest.main()
