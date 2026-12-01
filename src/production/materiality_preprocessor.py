"""
Stage 1 Materiality Pass (`CutoutPreprocessor`).
Removes backgrounds from raw stock/generated assets (via `rembg` when installed,
falling back to deterministic pure-numpy corner-sampled chroma/luminance keying
with 1.5px morphological defringing), composites a physical scissor-cut `#F4EFE6`
warm cardstock border, and MD5-caches processed PNGs to disk.
"""

import hashlib
import io
import logging
from pathlib import Path
from typing import Optional, Tuple, Union

import numpy as np
from PIL import Image, ImageFilter

try:
    from rembg import new_session as _rembg_new_session, remove as _rembg_remove  # type: ignore

    REMBG_AVAILABLE = True
except ImportError:
    _rembg_new_session = None
    _rembg_remove = None
    REMBG_AVAILABLE = False

logger = logging.getLogger(__name__)


class CutoutPreprocessor:
    """
    Stage 1 Materiality Pass:
    Removes backgrounds from raw stock assets, adds a die-cut paper border,
    and caches the result to disk to save processing time on subsequent renders.
    """

    def __init__(
        self,
        workspace_root: Union[str, Path] = ".",
        paper_color: Tuple[int, int, int, int] = (244, 239, 230, 255),
        cache_dir: Optional[Union[str, Path]] = None,
    ):
        self.workspace_root = Path(workspace_root)
        self.cache_dir = Path(cache_dir) if cache_dir is not None else (self.workspace_root / "data" / "assets" / "cutouts_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.paper_color = paper_color  # Warm cardstock #F4EFE6

    def _get_file_hash(self, file_path: Union[str, Path]) -> str:
        """Generates an MD5 hash of the file contents + paper color to use as a cache key."""
        hasher = hashlib.md5()
        with open(file_path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        hasher.update(bytes(self.paper_color))
        return hasher.hexdigest()

    def _extract_alpha_fallback(self, img: Image.Image, tolerance: float = 42.0) -> Image.Image:
        """
        Pure numpy + PIL corner-sampled background keyer with morphological edge choke.
        Used automatically when `rembg` is not installed and the input image is opaque.
        """
        rgba = img.convert("RGBA")
        arr = np.array(rgba, dtype=np.float32)
        h, w = arr.shape[:2]

        # If the image already has real alpha transparency (< 250 on >= 5% of pixels), keep it
        existing_alpha = arr[:, :, 3]
        if np.mean(existing_alpha < 250.0) >= 0.05:
            return rgba

        # Sample the 4 corners (up to 8x8 patch per corner) to estimate background studio color
        patch = max(1, min(8, h // 8, w // 8))
        corners = np.concatenate(
            [
                arr[:patch, :patch, :3].reshape(-1, 3),
                arr[:patch, -patch:, :3].reshape(-1, 3),
                arr[-patch:, :patch, :3].reshape(-1, 3),
                arr[-patch:, -patch:, :3].reshape(-1, 3),
            ],
            axis=0,
        )
        bg_rgb = np.median(corners, axis=0)

        diff = np.linalg.norm(arr[:, :, :3] - bg_rgb[None, None, :], axis=2)
        soft_band = max(12.0, tolerance * 0.45)
        alpha_norm = np.clip((diff - tolerance) / soft_band, 0.0, 1.0)

        # If uniform image or corner color matches the entire image, keep central elliptical subject mask
        if float(np.mean(alpha_norm > 0.1)) < 0.02:
            yy, xx = np.ogrid[:h, :w]
            cy, cx = h / 2.0, w / 2.0
            ry, rx = max(1.0, h * 0.38), max(1.0, w * 0.38)
            dist = ((yy - cy) / ry) ** 2 + ((xx - cx) / rx) ** 2
            alpha_norm = np.clip(1.25 - dist, 0.0, 1.0)

        alpha_u8 = (alpha_norm * 255.0).astype(np.uint8)
        alpha_im = Image.fromarray(alpha_u8, mode="L")
        # 1px min-filter choke + light feather to suppress background halo
        if min(w, h) >= 32:
            alpha_im = alpha_im.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))

        out = rgba.copy()
        out.putalpha(alpha_im)
        return out

    def _add_die_cut_border(self, img: Image.Image, border_size: int = 10) -> Image.Image:
        """
        Expands the RGBA subject's alpha channel and fills it with `#F4EFE6`
        warm cardstock color to simulate a physical scissor-cut paper rim.
        """
        if img.mode != "RGBA":
            img = img.convert("RGBA")

        # Pad canvas slightly if subject touches image edges so the paper rim is never clipped flat
        pad = border_size + 4
        padded = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
        padded.paste(img, (pad, pad))

        alpha = padded.split()[3]
        kernel_size = max(3, int(border_size) * 2 + 1)
        if kernel_size % 2 == 0:
            kernel_size += 1

        dilated_alpha = alpha.filter(ImageFilter.MaxFilter(kernel_size))
        dilated_alpha = dilated_alpha.filter(ImageFilter.GaussianBlur(1.5))

        paper_rim = Image.new("RGBA", padded.size, self.paper_color)
        paper_rim.putalpha(dilated_alpha)

        final_cutout = Image.alpha_composite(paper_rim, padded)
        return final_cutout

    def process_asset(
        self,
        raw_asset_path: Union[str, Path],
        role: str = "HERO_CUTOUT",
        border_size: int = 10,
        archetype: Optional[str] = None,
        add_paper_border: bool = True,
        border_px: Optional[int] = None,
    ) -> str:
        """
        Processes an asset based on its pipeline materiality role.
        Roles:
          - HERO_CUTOUT: Background removal + `#F4EFE6` die-cut cardstock rim + MD5 cache.
          - ARCHIVAL_WINDOW: Subtle `#F4EFE6` archival paper frame around document/photo excerpt.
          - STAGE_BACKDROP: Returned unmodified for full-bleed stage texturing.
        """
        effective_border = border_px if border_px is not None else border_size
        role_norm = (role or "").strip().upper()
        if archetype and archetype.upper().startswith("A5") and role_norm == "HERO_CUTOUT":
            role_norm = "ARCHIVAL_WINDOW"
        raw_path = Path(raw_asset_path)

        if role_norm not in {"HERO_CUTOUT", "ARCHIVAL_WINDOW"}:
            return str(raw_asset_path)

        if not raw_path.exists():
            logger.error("Asset not found for materiality pass: %s", raw_asset_path)
            return str(raw_asset_path)

        file_hash = self._get_file_hash(raw_path)
        suffix_tag = "cutout" if role_norm == "HERO_CUTOUT" else "archival"
        cached_path = self.cache_dir / f"{file_hash}_{suffix_tag}_{effective_border if add_paper_border else 0}.png"

        if cached_path.exists() and cached_path.stat().st_size > 0:
            logger.info("Using cached %s asset for %s", suffix_tag, raw_path.name)
            return str(cached_path)

        logger.info("Processing Stage 1 Materiality (%s) for %s...", role_norm, raw_path.name)

        if role_norm == "ARCHIVAL_WINDOW":
            with Image.open(raw_path) as src_im:
                rgba_doc = src_im.convert("RGBA")
                framed = self._add_die_cut_border(rgba_doc, border_size=max(6, effective_border // 2)) if add_paper_border else rgba_doc
                framed.save(cached_path, format="PNG")
            return str(cached_path)

        # HERO_CUTOUT: 1. Background Removal (rembg primary -> pure numpy/PIL fallback)
        subject_img: Optional[Image.Image] = None
        if REMBG_AVAILABLE and _rembg_remove is not None and _rembg_new_session is not None:
            try:
                raw_bytes = raw_path.read_bytes()
                cutout_bytes = _rembg_remove(raw_bytes, session=_rembg_new_session("u2netp"))
                subject_img = Image.open(io.BytesIO(cutout_bytes)).convert("RGBA")
            except Exception as exc:
                logger.warning("rembg failed on %s (%s); using fallback alpha extractor.", raw_path.name, exc)

        if subject_img is None:
            with Image.open(raw_path) as raw_im:
                subject_img = self._extract_alpha_fallback(raw_im.copy())

        # 2. Add Materiality (Die-cut paper border)
        cutout_with_rim = self._add_die_cut_border(subject_img, border_size=effective_border) if add_paper_border else subject_img

        # 3. Save to Cache
        cutout_with_rim.save(cached_path, format="PNG")
        return str(cached_path)


if __name__ == "__main__":
    preprocessor = CutoutPreprocessor()
    print(f"Materiality Preprocessor active (rembg={REMBG_AVAILABLE}). Cache: {preprocessor.cache_dir}")
