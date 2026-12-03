# START_MODULE_CONTRACT: MOD-CROP-MATCH
# PURPOSE: Place a straight crop on the held raster sheet the canonical record names.
# PRD_REF: docs/PRD.md#TRUST
# INVARIANTS:
# - a placement binds the cut, the declared sheet and a normalized rectangle [review: engine lead]
# - ambiguous or absent pixel evidence leaves the authoring inputs usable without a placement [review: engine lead]
# CHANGES_WITH:
# - MOD-READER-SCANS
# - MOD-READER-DOCUMENTS
# :END_MODULE_CONTRACT
"""Locate a straight crop on the held raster sheets named by its record."""
import hashlib
import io
import re
from functools import lru_cache
from pathlib import Path

from .scans import CaptureReference, candidates, capture_path

RASTERS = {'.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.bmp'}
MAX_SHEET_SIDE = 2000
MIN_CORRELATION = .88
MIN_MARGIN = .05


def box_valid(box):
    return (isinstance(box, list) and len(box) == 4
            and all(type(n) in (int, float) and 0 <= n <= 1 for n in box)
            and box[2] > 0 and box[3] > 0
            and box[0] + box[2] <= 1.000001 and box[1] + box[3] <= 1.000001)


def sheet_references(record):
    """A record's declared raster references, excluding its registered cuts."""
    crops = record.get('crops')
    own_cuts = set()
    if isinstance(crops, list):
        own_cuts = {row['image'] for row in crops
                    if isinstance(row, dict) and isinstance(row.get('image'), str)}
    source = record.get('source') or {}
    extra = source.get('family_sheets')
    refs = list(candidates(record, all_references=True))
    if isinstance(extra, list):
        refs.extend(candidates({'images': extra}, all_references=True))
    # Some older locators called a family-relative capture an archive file.
    refs.extend(CaptureReference(ref.locator[8:]) for ref in tuple(refs)
                if ref.locator.startswith('archive:captures/') and not ref.page)
    return (ref for ref in dict.fromkeys(refs) if ref.locator not in own_cuts
            and not ref.page and Path(ref.locator).suffix.lower() in RASTERS)


def _checksum(record, locator):
    note = record.get('collector_note')
    checks = note.get('frame_sha256') if isinstance(note, dict) else None
    return checks.get(locator) if isinstance(checks, dict) else None


def bound_reference(record, placement, cut_digest):
    if not isinstance(placement, dict) or not box_valid(placement.get('box')):
        return None
    if cut_digest != placement.get('cut_sha256'):
        return None
    digest = placement.get('sheet_sha256')
    if not isinstance(digest, str) or not re.fullmatch(r'[a-f0-9]{64}', digest):
        return None
    for ref in sheet_references(record):
        if ref.locator == placement.get('sheet') and _checksum(record, ref.locator) in (None, digest):
            return ref
    return None


class CropMatcher:
    """Keep a few decoded sheets for a run of related crops. No decoder is required for import."""
    def __init__(self, instance, read=Path.read_bytes):
        self.instance = instance
        self.read = read
        self.sheet = lru_cache(maxsize=6)(self._sheet)
        try:
            import cv2
            import numpy
            from PIL import Image, ImageOps
        except ImportError:
            self.cv = None
            return
        self.cv, self.np, self.image, self.ops = cv2, numpy, Image, ImageOps
        self.sift = cv2.SIFT_create(nfeatures=3000)

    def _pixels(self, raw, limit):
        if not raw:
            return None
        try:
            with self.image.open(io.BytesIO(raw)) as source:
                im = self.ops.exif_transpose(source)
                width, height = im.size
                im.thumbnail((limit, limit), self.image.Resampling.LANCZOS)
                return self.np.asarray(im.convert('L')), width, height
        except (OSError, ValueError, self.image.DecompressionBombError):
            return None

    def _sheet(self, path):
        try:
            raw = self.read(path)
        except OSError:
            return None
        if (pixels := self._pixels(raw, MAX_SHEET_SIDE)) and min(pixels[0].shape) >= 8:
            return hashlib.sha256(raw).hexdigest(), pixels, self.sift.detectAndCompute(pixels[0], None)
        return None

    def _scales(self, cut_features, sheet_features):
        """Find scale from agreeing features, independent of the crop's saved pixel size."""
        points, desc = cut_features
        targets, other = sheet_features
        if desc is None or other is None or len(other) < 2:
            return
        matches = [a for a, b in self.cv.BFMatcher().knnMatch(desc, other, k=2)
                   if a.distance < .76 * b.distance]
        if len(matches) < 4:
            return
        start = self.np.float32([points[m.queryIdx].pt for m in matches])
        end = self.np.float32([targets[m.trainIdx].pt for m in matches])
        matrix, inliers = self.cv.estimateAffinePartial2D(start, end, ransacReprojThreshold=2.5)
        if matrix is not None and inliers.sum() >= 4 and matrix[0, 0] > 0:
            if abs(matrix[0, 1]) < .02 * matrix[0, 0]:
                yield float(matrix[0, 0])

    def _correlate(self, image, cut, size, *, soften=False):
        """Require distinctive pixels and check the second, spatially separate peak."""
        width, height = size
        if width < 12 or height < 8 or width > image.shape[1] or height > image.shape[0]:
            return
        if width >= .985 * image.shape[1] and height >= .985 * image.shape[0]:
            return
        template = self.cv.resize(cut, size, interpolation=self.cv.INTER_AREA if width < cut.shape[1]
                                  else self.cv.INTER_CUBIC)
        if template.std() < 5:
            return
        if soften:
            template = self.cv.GaussianBlur(template, (0, 0), .9)
        scores = self.cv.matchTemplate(image, template, self.cv.TM_CCOEFF_NORMED)
        _, best, _, (x, y) = self.cv.minMaxLoc(scores)
        if best < MIN_CORRELATION:
            return
        dx, dy = max(3, width // 5), max(3, height // 5)
        scores[max(0, y-dy):y+dy+1, max(0, x-dx):x+dx+1] = -1
        return best, self.cv.minMaxLoc(scores)[1], (x, y, width, height)

    def _coarse_sizes(self, sheet, cut, same):
        """Recover scale when repeated lettering leaves too few distinctive keypoints."""
        sh, sw = sheet.shape
        ratio = min(1, 760 / max(sw, sh))
        coarse = self.cv.resize(sheet, (round(sw*ratio), round(sh*ratio)), interpolation=self.cv.INTER_AREA)
        coarse = self.cv.GaussianBlur(coarse, (0, 0), .7)
        cw, ch = same[0] * ratio, same[1] * ratio
        scores = []
        for scale in (2**(step/20) for step in range(-40, 41)):
            size = round(cw*scale), round(ch*scale)
            if min(size) < 8 or size[0] > coarse.shape[1] or size[1] > coarse.shape[0]:
                continue
            template = self.cv.resize(cut, size, interpolation=self.cv.INTER_AREA)
            if template.std() < 5:
                continue
            template = self.cv.GaussianBlur(template, (0, 0), .7)
            best = self.cv.matchTemplate(coarse, template, self.cv.TM_CCOEFF_NORMED).max()
            if best >= .64:
                scores.append((best, scale))
        peaks = []
        for _, scale in sorted(scores, reverse=True):
            if all(abs(scale / other - 1) > .07 for other in peaks):
                peaks.append(scale)
            if len(peaks) == 2:
                break
        return {(round(same[0]*scale*factor), round(same[1]*scale*factor))
                for scale in peaks for factor in (.97, .98, .99, .995, 1, 1.005, 1.01, 1.02, 1.03)}

    def _positions(self, cut, cut_size, cut_features, sheet, full_size, features):
        width, height = full_size
        cw, ch = cut_size
        sw, sh = sheet.shape[1], sheet.shape[0]
        tw, th = cut.shape[1], cut.shape[0]
        same = cw * sw / width, ch * sh / height
        # Exact scale and a feature-derived scale cover crops and exported resizes.
        sizes = {(round(same[0]), round(same[1]))}
        for scale in self._scales(cut_features, features):
            for factor in (.99, .995, 1, 1.005, 1.01):
                sizes.add((round(tw * scale * factor), round(th * scale * factor)))
        hits = [hit for size in sorted(sizes) if (hit := self._correlate(sheet, cut, size))]
        if not hits and (coarse := self._coarse_sizes(sheet, cut, same)):
            softened = self.cv.GaussianBlur(sheet, (0, 0), .9)
            hits = [hit for size in sorted(coarse)
                    if (hit := self._correlate(softened, cut, size, soften=True))]
        if not hits:
            return
        best, second, (x, y, w, h) = max(hits)
        # Similar scale trials can describe the same physical spot.
        second = max([second, *(score for score, _, (a, b, c, d) in hits
                                if abs(a+c/2-x-w/2) > w/5 or abs(b+d/2-y-h/2) > h/5)])
        return best, second, [round(n, 7) for n in (x/sw, y/sh, w/sw, h/sh)]

    def _contains(self, outer, inner):
        """Confirm a near-tied sheet is a previously saved detail of the larger one."""
        _, _, (x, y, w, h), _, _, sheet = outer
        _, _, (a, b, c, d), _, _, detail = inner
        sh, sw = sheet.shape
        width, height = w / c * sw, h / d * sh
        # Near-equal pages are still ambiguous unless their original digests agree.
        if width * height > .9 * sw * sh or min(width, height) < 32:
            return False
        left, top = x * sw - a * width, y * sh - b * height
        pad = min(16, max(4, round(.015 * max(width, height))))
        x0, y0 = max(0, round(left) - pad), max(0, round(top) - pad)
        x1, y1 = min(sw, round(left + width) + pad), min(sh, round(top + height) + pad)
        for scale in (.99, 1, 1.01):
            size = round(width * scale), round(height * scale)
            if size[0] > x1-x0 or size[1] > y1-y0:
                continue
            template = self.cv.resize(detail, size, interpolation=self.cv.INTER_AREA)
            score = self.cv.matchTemplate(sheet[y0:y1, x0:x1], template, self.cv.TM_CCOEFF_NORMED).max()
            if score >= .90:
                return True
        return False

    def locate(self, record, raw):
        if self.cv is None:
            return None, 'image matcher unavailable'
        refs = tuple(sheet_references(record))
        if not refs:
            return None, 'no declared raster sheet'
        decoded = self._pixels(raw, 1400)
        if not decoded or min(decoded[0].shape) < 8:
            return None, 'cut unavailable'
        cut, cw, ch = decoded
        cut_digest = hashlib.sha256(raw).hexdigest()
        cut_features = self.sift.detectAndCompute(cut, None)
        hits, seen, present, whole = [], set(), False, False
        for ref in refs:
            file = capture_path(self.instance, ref)
            if file is None or not (data := self.sheet(file)):
                continue
            digest, (pixels, width, height), features = data
            if _checksum(record, ref.locator) not in (None, digest):
                continue
            present = True
            if digest == cut_digest:
                whole = True
                continue
            if digest in seen:
                continue
            seen.add(digest)
            if position := self._positions(cut, (cw, ch), cut_features, pixels, (width, height), features):
                hits.append((*position, ref.locator, digest, pixels))
        if not hits:
            return None, ('whole raster' if whole else 'no confident match' if present else 'sheet unavailable')
        hits = [hit for hit in hits
                if not (hit[0] - hit[1] >= MIN_MARGIN and any(
                    other[0] - other[1] >= MIN_MARGIN and self._contains(other, hit)
                    for other in hits if other is not hit))]
        hits.sort(key=lambda row: row[0], reverse=True)
        best, second, box, locator, digest, _ = hits[0]
        if best - max(second, hits[1][0] if len(hits) > 1 else 0) < MIN_MARGIN:
            return None, 'ambiguous match'
        return {'sheet': locator, 'sheet_sha256': digest, 'cut_sha256': cut_digest, 'box': box}, 'placed'
