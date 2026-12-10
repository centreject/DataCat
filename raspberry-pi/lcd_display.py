#!/usr/bin/env python3
"""응대 단계별 LCD 화면. 3.5" ST7796S(SPI)를 세로 320x480으로 쓴다.

화면: idle(대기 눈) · detect(감지) · recording(녹음 중) · thinking(처리 중) · done(완료) · error(오류)
- lcd/ 폴더에 단계별 그림(01_detect.png … 05_error.png, 320x480)이 있으면 그 그림을 띄운다.
  없으면 같은 디자인을 코드로 그린다(L1 그림 초안 기준).
- LCD 초기화나 전송이 실패해도 응대 흐름은 계속한다. 화면만 꺼진 것으로 보고 로그만 남긴다.

배선(BCM): DC=25(핀22), RST=27(핀13), BL=18(핀12), CS=CE0(핀24). cat 계정은 dialout 그룹이라 sudo 불필요.
화면이 뒤집혀 보이면 DATACAT_LCD_FLIP=1(180도), 좌우가 바뀌어 보이면 DATACAT_LCD_MIRROR=1.
LCD 없이 실행하려면 DATACAT_LCD=off.

시험: python3 lcd_display.py            # 6개 화면을 차례로 표시
      python3 lcd_display.py done       # 한 화면만
      python3 lcd_display.py --save out/  # LCD 없이 PNG로 저장(PC에서 미리보기)
"""

import argparse
import os
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 320, 480
DC, RST, BL = 25, 27, 18
IMAGE_DIR = Path(__file__).resolve().parent / "lcd"
IMAGE_FILES = {"detect": "01_detect.png", "recording": "02_recording.png",
               "thinking": "03_thinking.png", "done": "04_done.png", "error": "05_error.png"}
STATES = ("idle", "detect", "recording", "thinking", "done", "error")

CYAN = (0, 220, 255)
CYAN_MID = (0, 160, 200)
CYAN_DARK = (0, 100, 130)
WHITE = (255, 255, 255)
GRAY = (170, 170, 170)
RED = (240, 60, 60)
GREEN = (60, 210, 120)
YELLOW = (255, 190, 40)
BLACK = (0, 0, 0)

FONT_PATHS = ("/usr/share/fonts/opentype/noto/NotoSansCJK-{}.ttc",
              "/usr/share/fonts/truetype/nanum/NanumGothic{}.ttf")


def _font(size, bold=True):
    """한글 글꼴. Noto CJK 묶음(.ttc)에서는 KR 글꼴을 고른다."""
    weight = "Bold" if bold else "Regular"
    for pattern in FONT_PATHS:
        path = pattern.format(weight if "Noto" in pattern else ("Bold" if bold else ""))
        if not os.path.exists(path):
            continue
        for index in range(10):
            try:
                font = ImageFont.truetype(path, size, index=index)
            except OSError:
                break
            if "KR" in " ".join(font.getname()) or not path.endswith(".ttc"):
                return font
    return ImageFont.load_default()


def _center_text(d, y, text, size, color, bold=True, gap=8):
    """가운데 정렬. 여러 줄은 \\n으로 나눈다. 다음 줄을 쓸 y를 반환한다."""
    font = _font(size, bold)
    for line in text.split("\n"):
        left, top, right, bottom = d.textbbox((0, 0), line, font=font)
        d.text(((W - (right - left)) / 2 - left, y - top), line, font=font, fill=color)
        y += (bottom - top) + gap
    return y


def _eyes(d, cy, size=80, gap=60, color=CYAN):
    for cx in (W / 2 - gap / 2 - size / 2, W / 2 + gap / 2 + size / 2):
        d.rounded_rectangle((cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2),
                            radius=size // 4, fill=color)


def _mic(d, cx, cy):
    d.rounded_rectangle((cx - 18, cy - 50, cx + 18, cy + 10), radius=18, fill=CYAN)
    d.arc((cx - 32, cy - 22, cx + 32, cy + 34), 0, 180, fill=CYAN, width=6)
    d.line((cx, cy + 34, cx, cy + 52), fill=CYAN, width=6)
    d.line((cx - 22, cy + 52, cx + 22, cy + 52), fill=CYAN, width=6)
    for r, w in ((52, 5), (74, 5)):   # 소리 물결
        d.arc((cx - r, cy - 20 - r, cx + r, cy - 20 + r), 150, 210, fill=CYAN, width=w)
        d.arc((cx - r, cy - 20 - r, cx + r, cy - 20 + r), -30, 30, fill=CYAN, width=w)


def _check(d, cx, cy, r=48):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=GREEN, width=8)
    d.line((cx - 22, cy + 2, cx - 6, cy + 18, cx + 24, cy - 16), fill=GREEN, width=9, joint="curve")


def _warning(d, cx, cy, s=110):
    h = s * 0.87
    d.polygon(((cx, cy - h / 2), (cx - s / 2, cy + h / 2), (cx + s / 2, cy + h / 2)), fill=YELLOW)
    d.rounded_rectangle((cx - 6, cy - h / 2 + 32, cx + 6, cy + h / 2 - 30), radius=5, fill=BLACK)
    d.ellipse((cx - 7, cy + h / 2 - 22, cx + 7, cy + h / 2 - 8), fill=BLACK)


def render(state):
    """state 화면을 320x480 RGB 그림으로 그린다(하드웨어 없음)."""
    if state not in STATES:
        raise ValueError(f"알 수 없는 화면: {state}")
    im = Image.new("RGB", (W, H), BLACK)
    d = ImageDraw.Draw(im)
    if state == "idle":
        _eyes(d, H / 2 - 20)
    elif state == "detect":
        _eyes(d, 150)
        y = _center_text(d, 270, "안녕하세요", 40, WHITE)
        _center_text(d, y + 14, "곧 안내가 나옵니다", 20, GRAY, bold=False)
    elif state == "recording":
        d.ellipse((20, 22, 34, 36), fill=RED)
        d.text((42, 29), "녹음 중", font=_font(20), fill=RED, anchor="lm")
        _mic(d, W / 2, 160)
        y = _center_text(d, 270, "말씀해 주세요", 38, WHITE)
        _center_text(d, y + 14, "마이크에 가까이\n용건을 말씀해 주세요", 20, GRAY, bold=False)
    elif state == "thinking":
        for i, color in enumerate((CYAN, CYAN_MID, CYAN_DARK)):
            cx = W / 2 + (i - 1) * 44
            d.ellipse((cx - 13, 160 - 13, cx + 13, 160 + 13), fill=color)
        y = _center_text(d, 250, "확인하고\n있어요", 40, WHITE)
        _center_text(d, y + 14, "잠시만 기다려 주세요", 20, GRAY, bold=False)
    elif state == "done":
        _check(d, W / 2, 160)
        y = _center_text(d, 270, "접수되었습니다", 36, WHITE)
        _center_text(d, y + 14, "감사합니다", 20, GRAY, bold=False)
    elif state == "error":
        _warning(d, W / 2, 160)
        y = _center_text(d, 250, "지금은 접수할 수\n없어요", 34, WHITE)
        _center_text(d, y + 14, "잠시 후 다시\n시도해 주세요", 20, GRAY, bold=False)
    return im


def screen_image(state, image_dir=IMAGE_DIR):
    """lcd/ 폴더에 그림이 있으면 그것을, 없으면 코드로 그린 화면을 반환한다."""
    name = IMAGE_FILES.get(state)
    path = image_dir / name if name else None
    if path and path.exists():
        im = Image.open(path).convert("RGB")
        if im.size == (H, W):        # 가로 그림이면 세로로 돌린다.
            im = im.rotate(90, expand=True)
        if im.size != (W, H):
            im = im.resize((W, H))
        return im
    return render(state)


def to_rgb565(im):
    """RGB 그림 → ST7796S용 RGB565 big-endian bytes(numpy 없이도 동작)."""
    raw = im.convert("RGB").tobytes()
    out = bytearray(len(raw) // 3 * 2)
    for i in range(0, len(raw) // 3):
        r, g, b = raw[3 * i], raw[3 * i + 1], raw[3 * i + 2]
        v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
        out[2 * i] = v >> 8
        out[2 * i + 1] = v & 0xFF
    return bytes(out)


def _to_rgb565_fast(im):
    try:
        import numpy as np
    except ImportError:
        return to_rgb565(im)
    a = np.asarray(im.convert("RGB"), np.uint16)
    p = ((a[..., 0] >> 3) << 11) | ((a[..., 1] >> 2) << 5) | (a[..., 2] >> 3)
    return p.astype(">u2").tobytes()


class LcdDisplay:
    """응대 상태를 LCD에 표시한다. 실패하면 조용히 꺼지고 응대 흐름에는 영향을 주지 않는다."""

    def __init__(self, log=print, flip=None, mirror=None):
        self.log = log
        self.ok = False
        self.state = None
        self._cache = {}
        self.mirror = False
        if os.environ.get("DATACAT_LCD", "").lower() == "off":
            self.log("LCD: 끔(DATACAT_LCD=off)")
            return
        flip = os.environ.get("DATACAT_LCD_FLIP") == "1" if flip is None else flip
        mirror = os.environ.get("DATACAT_LCD_MIRROR") == "1" if mirror is None else mirror
        # MADCTL: 0x08 = 세로 320x480 + BGR. FLIP은 MY|MX(180도).
        # MIRROR는 MX 비트를 쓰면 이 패널에서 화면이 아예 안 나와서(12/5 실기기) 그림을 좌우로 뒤집어 보낸다.
        self.mirror = mirror
        madctl = 0x08 ^ (0xC0 if flip else 0)
        try:
            import RPi.GPIO as G
            import spidev
            self.G = G
            G.setwarnings(False)
            G.setmode(G.BCM)
            for p in (DC, RST, BL):
                G.setup(p, G.OUT)
            self.spi = spidev.SpiDev()
            self.spi.open(0, 0)
            self.spi.max_speed_hz = 32_000_000
            G.output(RST, 0); time.sleep(0.1)
            G.output(RST, 1); time.sleep(0.2)
            self._cmd(0x11); time.sleep(0.2)            # 절전 해제
            self._cmd(0x3A, [0x55])                     # RGB565
            self._cmd(0x36, [madctl])
            self._cmd(0x29)                             # 화면 켜기
            self._cmd(0x2A, [0, 0, (W - 1) >> 8, (W - 1) & 0xFF])
            self._cmd(0x2B, [0, 0, (H - 1) >> 8, (H - 1) & 0xFF])
            G.output(BL, 1)
            self.ok = True
        except Exception as exc:  # 하드웨어 없음, 권한 없음 등
            self.log(f"LCD: 사용 안 함({exc})")

    def _cmd(self, c, data=()):
        self.G.output(DC, 0)
        self.spi.writebytes([c])
        if data:
            self.G.output(DC, 1)
            self.spi.writebytes(list(data))

    def show(self, state):
        if not self.ok or state == self.state:
            return
        try:
            if state not in self._cache:
                im = screen_image(state)
                if self.mirror:
                    im = im.transpose(Image.FLIP_LEFT_RIGHT)
                self._cache[state] = _to_rgb565_fast(im)
            self._cmd(0x2C)
            self.G.output(DC, 1)
            self.spi.writebytes2(self._cache[state])
            self.state = state
        except Exception as exc:
            self.log(f"LCD: 표시 실패 → 화면 끔({exc})")
            self.ok = False

    def close(self):
        if not self.ok:
            return
        try:
            self._cmd(0x2C)
            self.G.output(DC, 1)
            self.spi.writebytes2(bytes(W * H * 2))
            self.G.output(BL, 0)
            self.spi.close()
            self.G.cleanup((DC, RST, BL))
        except Exception:
            pass
        self.ok = False


class NullDisplay:
    """LCD 없이 실행할 때(시험·PC)."""

    def show(self, state):
        pass

    def close(self):
        pass


def main():
    parser = argparse.ArgumentParser(description="LCD 응대 화면 시험")
    parser.add_argument("states", nargs="*", metavar="STATE",
                        help=f"표시할 화면 {STATES} (생략하면 전부 차례로)")
    parser.add_argument("--hold", type=float, default=3.0)
    parser.add_argument("--save", metavar="DIR", help="LCD 대신 PNG로 저장")
    args = parser.parse_args()
    unknown = [s for s in args.states if s not in STATES]
    if unknown:
        parser.error(f"알 수 없는 화면: {unknown}")
    states = args.states or list(STATES)
    if args.save:
        out = Path(args.save)
        out.mkdir(parents=True, exist_ok=True)
        for s in states:
            screen_image(s).save(out / f"{s}.png")
            print(out / f"{s}.png")
        return 0
    lcd = LcdDisplay()
    if not lcd.ok:
        return 1
    try:
        for s in states:
            print(f"{time.strftime('%H:%M:%S')} {s}", flush=True)
            lcd.show(s)
            time.sleep(args.hold)
    except KeyboardInterrupt:
        pass
    finally:
        lcd.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
