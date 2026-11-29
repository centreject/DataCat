#!/usr/bin/env bash
# Raspberry Pi 4 (Ubuntu 22.04) 단말 설치. 여러 번 실행해도 된다.
#   cd raspberry-pi && ./setup.sh
set -euo pipefail
cd "$(dirname "$0")"

echo "== 패키지 설치"
sudo apt-get update
sudo apt-get install -y i2c-tools alsa-utils python3-venv python3-rpi.gpio

echo "== I2C 활성화 확인"
CONFIG=/boot/firmware/config.txt
if ! grep -qE '^dtparam=i2c_arm=on' "$CONFIG"; then
    echo "dtparam=i2c_arm=on" | sudo tee -a "$CONFIG" >/dev/null
    echo "   $CONFIG 에 I2C를 켰습니다. 재부팅이 필요합니다."
    NEED_REBOOT=1
fi

echo "== 장치 권한 (I2C=dialout, 웹캠=video, 사운드=audio)"
# 이 Ubuntu 이미지는 /lib/udev/rules.d/99-gpio.rules 가 /dev/i2c-* 를 dialout 그룹에 준다.
MISSING=""
for g in dialout video audio; do
    id -nG "$USER" | tr ' ' '\n' | grep -qx "$g" || MISSING="$MISSING $g"
done
if [ -n "$MISSING" ]; then
    sudo usermod -aG "$(echo $MISSING | tr ' ' ',')" "$USER"
    echo "   그룹 추가:$MISSING  → 다시 로그인해야 적용됩니다."
    NEED_RELOGIN=1
fi

echo "== Python 가상환경"
# apt의 RPi.GPIO를 쓰기 위해 system-site-packages를 켠다.
[ -d .venv ] || python3 -m venv --system-site-packages .venv
.venv/bin/pip install -q -r requirements.txt

echo "== 장치 확인"
# 명령 출력을 먼저 받아 검사한다. `cmd | grep -q`는 grep이 먼저 끝나면 pipefail로 실패(141)가 되어
# 장치가 있어도 없다고 나올 수 있다.
I2C=$(sudo i2cdetect -y 1 2>/dev/null || true)
PLAY=$(sudo aplay -l 2>/dev/null || true)
if grep -q ' 29' <<<"$I2C"; then echo "   ToF(VL53L5CX/VL53L0X): OK (0x29)"; else echo "   ToF: 안 보임 — 배선 확인"; fi
if [ -e /dev/video0 ]; then echo "   웹캠: OK (/dev/video0)"; else echo "   웹캠: 없음"; fi
# 마이크와 스피커 이름이 모두 "USB Audio Device"라 USB ID로 구분한다(audio_input.py, audio_output.py와 같음).
if grep -qx '0c76:160a' /proc/asound/card*/usbid 2>/dev/null; then echo "   USB 마이크: OK"; else echo "   USB 마이크: 없음"; fi
if grep -qx '0d8c:0012' /proc/asound/card*/usbid 2>/dev/null; then echo "   USB 스피커: OK"
elif grep -q 'Headphones' <<<"$PLAY"; then echo "   USB 스피커 없음 → 3.5mm 출력 사용"; else echo "   스피커: 없음"; fi

echo
[ -n "${NEED_REBOOT:-}" ] && echo "※ 재부팅하세요: sudo reboot"
[ -n "${NEED_RELOGIN:-}" ] && [ -z "${NEED_REBOOT:-}" ] && echo "※ 다시 로그인한 뒤 실행하세요."
echo "실행: .venv/bin/python main.py --offline   (장치별 시험은 README 참고)"
