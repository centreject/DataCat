#!/usr/bin/env python3
"""LCD(ST7796S) 단색 시험. 화면 전체를 색마다 몇 초씩 칠해 배선·색 순서(RGB/BGR)를 확인한다.

실행: python3 lcd_color_test.py [--hold 3]   (cat 계정은 dialout 그룹이라 sudo 없이 된다)
빨강이 파랗게 보이면 MADCTL의 BGR 비트가 반대다. 화면이 하얗기만 하면 초기화·배선 문제다.
"""
import argparse
import time

import RPi.GPIO as G
import spidev

DC, RST, BL = 25, 27, 18
W, H = 480, 320
COLORS = [("빨강", (255, 0, 0)), ("초록", (0, 255, 0)), ("파랑", (0, 0, 255)),
          ("흰색", (255, 255, 255)), ("검정", (0, 0, 0))]


def rgb565(r, g, b):
    v = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
    return bytes((v >> 8, v & 0xFF))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hold", type=float, default=3.0, help="색마다 유지할 초")
    args = parser.parse_args()

    G.setwarnings(False)
    G.setmode(G.BCM)
    for p in (DC, RST, BL):
        G.setup(p, G.OUT)
    s = spidev.SpiDev()
    s.open(0, 0)
    s.max_speed_hz = 32_000_000

    def cmd(c, data=()):
        G.output(DC, 0)
        s.writebytes([c])
        if data:
            G.output(DC, 1)
            s.writebytes(list(data))

    try:
        G.output(BL, 1)
        G.output(RST, 0); time.sleep(0.1)
        G.output(RST, 1); time.sleep(0.2)
        cmd(0x11); time.sleep(0.2)   # 절전 해제
        cmd(0x3A, [0x55])            # RGB565
        cmd(0x36, [0x28])            # 가로 480x320 + BGR (lcd_eyes.py와 같음)
        cmd(0x29)                    # 화면 켜기
        cmd(0x2A, [0, 0, (W - 1) >> 8, (W - 1) & 0xFF])
        cmd(0x2B, [0, 0, (H - 1) >> 8, (H - 1) & 0xFF])
        for name, rgb in COLORS:
            print(f"{time.strftime('%H:%M:%S')} {name}", flush=True)
            cmd(0x2C)
            G.output(DC, 1)
            s.writebytes2(rgb565(*rgb) * (W * H))
            time.sleep(args.hold)
    finally:
        G.output(BL, 0)
        s.close()
        G.cleanup()


if __name__ == "__main__":
    main()
