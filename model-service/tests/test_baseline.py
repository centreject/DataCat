"""Door zone + usual photos (app/vision/baseline.py)."""

import json

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.schemas import Detection
from app.vision.baseline import PackageBaseline, foot, in_zone, iou
from tests.conftest import ready_client
from tests.fixtures.make_fixtures import tiny_jpeg

# Bottom-left floor in front of our door (like the 11/29 doorbell-height photo).
ZONE = [(0.05, 0.6), (0.5, 0.6), (0.5, 1.0), (0.05, 1.0)]


def pkg(box, conf=0.7):
    return Detection(label="package", confidence=conf).at(box)


DOORSTEP = (0.25, 0.75, 0.40, 0.95)  # foot (0.325, 0.95): inside the zone
HALL_END = (0.45, 0.55, 0.52, 0.66)  # stacked boxes down the hallway: foot (0.485, 0.66) inside the x range…
NEIGHBOUR = (0.60, 0.70, 0.75, 0.90)  # in front of another door: foot (0.675, 0.9) outside


def test_geometry():
    assert foot((0.2, 0.1, 0.4, 0.9)) == (pytest.approx(0.3), 0.9)
    assert in_zone((0.3, 0.8), ZONE) and not in_zone((0.7, 0.8), ZONE) and not in_zone((0.3, 0.5), ZONE)
    assert iou((0, 0, 1, 1), (0, 0, 1, 1)) == 1 and iou((0, 0, 0.5, 0.5), (0.6, 0.6, 1, 1)) == 0
    assert iou((0, 0, 0.2, 0.2), (0.1, 0, 0.3, 0.2)) == pytest.approx(1 / 3)


def test_off_until_configured(tmp_path):
    baseline = PackageBaseline(tmp_path / "b.json", [], 0.3)
    detections = [pkg(NEIGHBOUR), Detection(label="person", confidence=0.9)]
    assert baseline.filter(detections) == detections


def test_zone_keeps_only_the_doorstep(tmp_path):
    baseline = PackageBaseline(tmp_path / "b.json", ZONE, 0.3)
    person = Detection(label="person", confidence=0.9)  # people are never filtered
    kept = baseline.filter([pkg(DOORSTEP), pkg(NEIGHBOUR), person])
    assert [d.box for d in kept if d.label == "package"] == [DOORSTEP] and person in kept


def test_usual_photo_drops_known_clutter_even_inside_the_zone(tmp_path):
    path = tmp_path / "b.json"
    baseline = PackageBaseline(path, ZONE, 0.3)
    baseline.add([pkg(HALL_END), Detection(label="person", confidence=0.8)])
    # Same clutter a bit shifted (camera noise, other lighting) is still the usual clutter.
    shifted = (0.455, 0.555, 0.525, 0.665)
    kept = baseline.filter([pkg(shifted), pkg(DOORSTEP)])
    assert [d.box for d in kept] == [DOORSTEP]
    # Remembered across restarts; only package boxes are stored.
    stored = json.loads(path.read_text(encoding="utf-8"))["photos"]
    assert len(stored) == 1 and stored[0]["boxes"] == [list(HALL_END)]
    assert PackageBaseline(path, ZONE, 0.3).summary()["packages"] == 1


def test_day_and_night_photos_add_up_and_clear(tmp_path):
    baseline = PackageBaseline(tmp_path / "b.json", [], 0.3)
    baseline.add([pkg(HALL_END)])  # day: the model sees the hallway boxes
    baseline.add([pkg(NEIGHBOUR)])  # night: it sees something else
    assert baseline.filter([pkg(HALL_END), pkg(NEIGHBOUR), pkg(DOORSTEP)]) == [pkg(DOORSTEP)]
    assert baseline.clear() == {"photos": 0, "packages": 0, "zone": []}
    assert len(baseline.filter([pkg(HALL_END)])) == 1


def test_broken_file_starts_empty(tmp_path):
    path = tmp_path / "b.json"
    path.write_text("{not json", encoding="utf-8")
    assert PackageBaseline(path, [], 0.3).photos == []


def test_zone_setting_is_validated(monkeypatch):
    monkeypatch.setenv("PACKAGE_ZONE", json.dumps(ZONE))
    assert Settings().package_zone == ZONE
    for bad in ([[0, 0], [1, 1]], [[0, 0], [1.5, 0], [0, 1]]):
        monkeypatch.setenv("PACKAGE_ZONE", json.dumps(bad))
        with pytest.raises(ValidationError):
            Settings()


def test_box_is_not_in_the_api_response():
    assert pkg(DOORSTEP).model_dump() == {"label": "package", "confidence": 0.7}


class FakeVision:
    def __init__(self, detections):
        self.detections = detections

    def detect(self, image):
        return list(self.detections)


def post(client, url):
    return client.post(url, files={"image": ("x.jpg", tiny_jpeg(), "image/jpeg")})


def test_routes_register_filter_and_clear(monkeypatch):
    monkeypatch.setenv("PACKAGE_ZONE", json.dumps(ZONE))
    fake = FakeVision([pkg(HALL_END)])
    with ready_client(vision=fake) as client:
        assert client.get("/internal/v1/vision/baseline").json()["photos"] == 0
        # Before: the hallway clutter (inside the zone's x range) is reported.
        assert len(post(client, "/internal/v1/vision/detect").json()["detections"]) == 1
        body = post(client, "/internal/v1/vision/baseline").json()
        assert body["photos"] == 1 and body["packages"] == 1 and body["zone"] == [list(p) for p in ZONE]
        # After: the same clutter is ignored, a new parcel at the door and a person still come through.
        fake.detections = [pkg(HALL_END), pkg(DOORSTEP, 0.8), Detection(label="person", confidence=0.9)]
        assert post(client, "/internal/v1/vision/detect").json()["detections"] == [
            {"label": "package", "confidence": 0.8},
            {"label": "person", "confidence": 0.9},
        ]
        assert client.delete("/internal/v1/vision/baseline").json()["photos"] == 0
