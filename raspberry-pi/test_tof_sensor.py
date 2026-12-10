import time
import unittest

from distance_sensor import ProximityDetector
from gate import visitor_present
from unittest.mock import patch

from tof_sensor import TOF_MAX_MM, L5cxDevice, TofSensor


class FakeVl53l0x:
    def __init__(self, values):
        self.values = iter(values)

    @property
    def range(self):
        value = next(self.values)
        if isinstance(value, Exception):
            raise value
        return value


class TofSensorTests(unittest.TestCase):
    def sensor(self, values):
        return TofSensor(device=FakeVl53l0x(values))

    def test_converts_mm_to_cm(self):
        self.assertEqual(self.sensor([523]).read_cm(), 52.3)

    def test_no_target_is_far_not_failure(self):
        sensor = self.sensor([8190])
        self.assertEqual(sensor.read_cm(), TOF_MAX_MM / 10)
        self.assertEqual(sensor.last_mm, 8190)

    def test_io_error_and_timeout_are_failures(self):
        sensor = self.sensor([OSError(121, "Remote I/O error"),
                              RuntimeError("Timeout waiting for VL53L0X!")])
        self.assertIsNone(sensor.read_cm())
        self.assertIsNone(sensor.read_cm())
        self.assertIsNone(sensor.last_mm)

    def test_too_close_is_failure(self):
        self.assertIsNone(self.sensor([10]).read_cm())

    def test_clear_after_visitor_leaves_empty_doorway(self):
        # 감지 30cm / 해제 40cm, 사람이 떠난 뒤 센서가 범위 밖 값을 낼 때 CLEAR가 나와야 한다.
        sensor = self.sensor([250, 240, 260, 8190, 8191, 8190])
        detector = ProximityDetector(30, 40)
        events = [detector.update(sensor.read_cm()) for _ in range(6)]
        self.assertEqual(events, [None, None, "APPROACH", None, None, "CLEAR"])

    def test_gate_sees_empty_doorway_as_left(self):
        sensor = self.sensor([8190] * 5)
        self.assertFalse(visitor_present(sensor.read_cm, 40, sleep=lambda _: None))



class FakeL5cxData:
    """distances는 실제 mm. 라이브러리처럼 4배(1/4mm 단위)로 내준다."""

    def __init__(self, distances, statuses):
        self.distance_mm = [mm * 4 for mm in distances]
        self.target_status = statuses


class FakeL5cx:
    """qwiic_vl53l5cx 대신 프레임을 하나씩 내준다. None이나 빈 목록은 새 측정 없음."""

    def __init__(self, frames):
        self.frames = list(frames)
        self.pending = None
        self.checks = 0

    def check_data_ready(self):
        self.checks += 1
        self.pending = self.frames.pop(0) if self.frames else None
        return self.pending is not None

    def get_ranging_data(self):
        return self.pending


def frame(mm, status=5):
    return FakeL5cxData([mm] * 64, [status] * 64)


@patch("tof_sensor.time.sleep", lambda _: None)
class L5cxDeviceTests(unittest.TestCase):
    def device(self, frames):
        device = L5cxDevice.__new__(L5cxDevice)
        device.sensor = FakeL5cx(frames)
        device.last_mm = L5cxDevice.NO_TARGET_MM
        return device

    def test_nearest_valid_zone_wins(self):
        distances = [900] * 64
        statuses = [5] * 64
        distances[10], statuses[10] = 150, 255   # 무효 구역은 무시
        distances[20] = 400
        self.assertEqual(self.device([FakeL5cxData(distances, statuses)]).range, 400)

    def test_raw_quarter_mm_is_converted_to_mm(self):
        data = frame(0)
        data.distance_mm = [3200] * 64  # 원본 3200 = 실제 800mm
        self.assertEqual(self.device([data]).range, 800)

    def test_no_valid_zone_is_no_target(self):
        self.assertEqual(self.device([frame(500, 255)]).range, L5cxDevice.NO_TARGET_MM)

    def test_covered_sensor_is_failure_not_empty_doorway(self):
        # 이슈 #27-1: 손으로 가리면(모든 구역 3cm 미만) 빈 현관이 아니라 측정 실패
        distances = [12] * 64
        distances[5] = 900
        sensor = TofSensor(device=self.device([FakeL5cxData(distances, [5] * 64)]))
        self.assertIsNone(sensor.read_cm())
        self.assertEqual(sensor.last_mm, 12)

    def test_covered_sensor_never_clears_visitor(self):
        sensor = TofSensor(device=self.device([frame(250)] * 3 + [frame(10)] * 45))
        detector = ProximityDetector(30, 40)
        events = [detector.update(sensor.read_cm()) for _ in range(43)]
        self.assertEqual(events.count("APPROACH"), 1)
        self.assertNotIn("CLEAR", events)
        self.assertFalse(visitor_present(sensor.read_cm, 40, sleep=lambda _: None))

    def test_waits_for_new_frame_instead_of_repeating(self):
        # 이슈 #27-2: 새 프레임이 없으면 이전 값을 다시 주지 않고 다음 프레임을 기다린다.
        device = self.device([frame(600), None, None, frame(250)])
        self.assertEqual(device.range, 600)
        self.assertEqual(device.range, 250)
        self.assertEqual(device.sensor.checks, 4)

    def test_long_pause_before_read_is_not_failure(self):
        # 이슈 #27-3: 응대로 오래 읽지 않았어도 읽기 시작부터 기다리므로 정상 센서는 오류가 아니다.
        device = self.device([None, frame(700)])
        with patch("tof_sensor.time.monotonic", side_effect=[1000.0, 1000.0, 1000.1]):
            self.assertEqual(device.range, 700)

    def test_no_frame_within_timeout_is_failure(self):
        device = self.device([])
        with patch("tof_sensor.time.monotonic", side_effect=[0.0, 1.0, 2.5]):
            self.assertIsNone(TofSensor(device=device).read_cm())


if __name__ == "__main__":
    unittest.main()
