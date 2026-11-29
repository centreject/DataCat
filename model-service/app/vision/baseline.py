"""Package filter: door zone + usual-scene photos (decided 2026-11-29, plan A: usual photos registered by hand).

The installed camera also sees the hallway: neighbours' doors, stacked boxes, a stroller. Left alone, the
package model reports those every time (the 11/29 photo from the doorbell height: 4 "packages" in an empty
hallway). Two rules, both off until configured:

- Door zone: a polygon in image ratios (0~1). A package counts only if the middle of its bottom edge — where
  it touches the floor — lies inside. Things in front of other doors or down the hallway are ignored.
- Usual photos: photos of the door with nothing delivered, registered by hand (day and night). A package that
  overlaps one seen in any usual photo (IoU >= package_baseline_iou) is the usual clutter, not a delivery.
  Compared as detected objects, not pixels, so lighting changes between day and night don't matter; a thing the
  model only sees in daylight is covered by registering a day photo too.

Ceiling: a new parcel put on top of a usual box overlaps it and is dropped too (ponytail: add a size/position
change check if that shows up in real use).
"""

import json
import logging
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.schemas import Detection

log = logging.getLogger(__name__)
KST = timezone(timedelta(hours=9))
Box = tuple[float, float, float, float]  # x1, y1, x2, y2 as ratios of image width/height


def foot(box: Box) -> tuple[float, float]:
    """Middle of the bottom edge: where an object stands on the floor."""
    return (box[0] + box[2]) / 2, box[3]


def in_zone(point: tuple[float, float], zone: list[tuple[float, float]]) -> bool:
    """Ray casting: is the point inside the polygon?"""
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(zone, zone[1:] + zone[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


def iou(a: Box, b: Box) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


class PackageBaseline:
    def __init__(self, path: Path, zone: list[tuple[float, float]], match_iou: float):
        self.path = path
        self.zone = [tuple(p) for p in zone]
        self.match_iou = match_iou
        self._lock = threading.Lock()
        self.photos: list[dict] = self._load()

    @classmethod
    def from_settings(cls, settings) -> "PackageBaseline":
        path = settings.package_baseline_file or str(Path(settings.weights_dir) / "package_baseline.json")
        return cls(Path(path), settings.package_zone, settings.package_baseline_iou)

    def _load(self) -> list[dict]:
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))["photos"] if self.path.exists() else []
        except (OSError, ValueError, KeyError, TypeError):
            log.exception("usual-photo file %s unreadable; starting without usual photos", self.path)
            return []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"photos": self.photos}, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)  # atomic: a crash never leaves half a file

    def summary(self) -> dict:
        return {
            "photos": len(self.photos),
            "packages": sum(len(p["boxes"]) for p in self.photos),
            "zone": [list(p) for p in self.zone],
        }

    def add(self, detections: list[Detection]) -> dict:
        """Register one usual photo: remember where its packages are."""
        boxes = [list(d.box) for d in detections if d.label == "package" and d.box is not None]
        with self._lock:
            self.photos.append({"registeredAt": datetime.now(KST).isoformat(timespec="seconds"), "boxes": boxes})
            self._save()
        log.info("usual photo registered: %d package(s), %d photo(s) in total", len(boxes), len(self.photos))
        return self.summary()

    def clear(self) -> dict:
        with self._lock:
            self.photos = []
            self._save()
        log.info("usual photos cleared")
        return self.summary()

    def filter(self, detections: list[Detection]) -> list[Detection]:
        """Drop packages outside the door zone or already in a usual photo. People and animals stay."""
        if not self.zone and not self.photos:
            return detections
        usual = [tuple(b) for p in self.photos for b in p["boxes"]]
        kept = []
        for d in detections:
            if d.label != "package" or d.box is None:
                kept.append(d)
            elif self.zone and not in_zone(foot(d.box), self.zone):
                log.info("package %.2f outside the door zone, ignored", d.confidence)
            elif any(iou(d.box, u) >= self.match_iou for u in usual):
                log.info("package %.2f is in a usual photo, ignored", d.confidence)
            else:
                kept.append(d)
        return kept
