#!/bin/bash
# 3. 스피커: 삐 소리 → 인사 안내 음성 재생 → 들렸는지 묻기
source "$(dirname "$0")/common.sh"
title "3. 스피커"
aplay -l 2>/dev/null | grep -q "USB Audio" && ok "USB 스피커 연결됨" || ng "USB 스피커 없음 (3.5mm로 재생돼요)"
stop_service
cd "$RPI_DIR"
echo "  삐 소리 → 인사 안내를 재생합니다"
"$PY" audio_output.py >/dev/null 2>&1 && "$PY" audio_output.py 1 >/dev/null 2>&1 || ng "재생 명령 실패"
ask "소리가 들렸나요?" && ok "스피커 정상" || ng "소리 안 들림 (USB 연결·볼륨 확인)"
exit ${FAILED:-0}
