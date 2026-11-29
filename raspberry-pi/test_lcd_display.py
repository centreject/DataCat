"""LCD 화면 그리기와 응대 단계별 화면 순서. LCD 하드웨어는 쓰지 않는다."""

import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image

import main
from api_client import ApiError, SpringClient
from audio_output import AudioOutput
from lcd_display import H, STATES, W, render, screen_image, to_rgb565
from test_session_safety import EVENT_ID, WAV, completion, reception


class RenderTests(unittest.TestCase):
    def test_every_state_is_portrait_and_not_blank(self):
        for state in STATES:
            with self.subTest(state=state):
                im = render(state)
                self.assertEqual(im.size, (W, H))
                self.assertIsNotNone(im.getbbox())

    def test_unknown_state_is_rejected(self):
        with self.assertRaises(ValueError):
            render("party")

    def test_designer_image_wins_and_landscape_is_rotated(self):
        with tempfile.TemporaryDirectory() as tmp:
            Image.new("RGB", (H, W), (255, 0, 0)).save(Path(tmp) / "04_done.png")
            im = screen_image("done", Path(tmp))
            self.assertEqual(im.size, (W, H))
            self.assertEqual(im.getpixel((10, 10)), (255, 0, 0))
            self.assertEqual(screen_image("error", Path(tmp)).size, (W, H))  # 없으면 코드 그림

    def test_rgb565_bytes(self):
        im = Image.new("RGB", (2, 1))
        im.putdata([(255, 0, 0), (0, 0, 255)])
        self.assertEqual(to_rgb565(im), bytes((0xF8, 0x00, 0x00, 0x1F)))


class SessionScreenTests(unittest.TestCase):
    def setUp(self):
        self.sensor = SimpleNamespace(last_mm=250, read_cm=lambda: 25)
        self.server = Mock(spec=SpringClient)
        self.server.create_event.return_value = reception()
        self.server.send_audio.return_value = completion()
        self.out = Mock(spec=AudioOutput)
        self.out.play_preset.return_value = True
        self.out.play_wav_bytes.return_value = True
        self.lcd = Mock()
        for name, value in (("capture_jpeg", b"jpeg"), ("visitor_present", True),
                            ("record_utterance", WAV), ("now_iso", "t"), ("log", None)):
            patcher = patch.object(main, name, return_value=value)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)

    def screens(self):
        main.run_session(self.sensor, 50, self.server, self.out, self.lcd)
        return [c.args[0] for c in self.lcd.show.call_args_list]

    def test_normal_flow(self):
        self.assertEqual(self.screens(), ["detect", "recording", "thinking", "done"])

    def test_recording_screen_only_after_greeting_played(self):
        order = []
        self.out.play_preset.side_effect = lambda p: order.append(f"preset{p}") or True
        self.lcd.show.side_effect = order.append
        self.screens()
        self.assertLess(order.index("preset1"), order.index("recording"))

    def test_greeting_failure_shows_error_without_recording_screen(self):
        self.out.play_preset.return_value = False
        self.assertEqual(self.screens(), ["detect", "error"])

    def test_no_speech_returns_to_idle(self):
        self.record_utterance.return_value = None
        self.assertEqual(self.screens(), ["detect", "recording", "idle"])

    def test_server_error_shows_error(self):
        self.server.send_audio.side_effect = ApiError(503, "MODEL_SERVICE_UNAVAILABLE", "x")
        self.assertEqual(self.screens(), ["detect", "recording", "thinking", "error"])

    def test_visitor_left_returns_to_idle(self):
        self.visitor_present.return_value = False
        self.assertEqual(self.screens(), ["detect", "idle"])

    def test_without_lcd_still_runs(self):
        main.run_session(self.sensor, 50, self.server, self.out)
        self.server.send_audio.assert_called_once_with(EVENT_ID, WAV)


if __name__ == "__main__":
    unittest.main()
