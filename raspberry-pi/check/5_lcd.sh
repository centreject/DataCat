#!/bin/bash
# 5. LCD: 대기 → 감지 → 녹음 중 → 처리 중 → 완료 → 오류 화면을 2초씩 차례로 표시
source "$(dirname "$0")/common.sh"
title "5. LCD"
ls /dev/spidev0.0 >/dev/null 2>&1 && ok "SPI 켜짐" || { ng "SPI 장치 없음 (SPI 설정 확인)"; exit 1; }
stop_service
cd "$RPI_DIR"
echo "  화면 6개를 2초씩 보여줍니다 (글자가 좌우 정상인지 보세요)"
"$PY" lcd_display.py --hold 2 2>&1 | grep -i "lcd" | sed 's/^/     /'
ask "6개 화면이 정상 방향으로 나왔나요?" && ok "LCD 정상" || ng "LCD 이상 (배선: DC=핀22, RST=핀13, BL=핀12, CS=핀24)"
exit ${FAILED:-0}
