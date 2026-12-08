#!/bin/bash
# 6. 거리 센서(ToF): 초기화(약 25초) 뒤 20초 동안 거리 표시. 손을 가까이 댔다 떼 보세요.
source "$(dirname "$0")/common.sh"
title "6. 거리 센서"
i2cdetect -y 1 2>/dev/null | grep -q " 29 \| 29$\| 52 " && ok "I2C에서 센서 보임" || echo "     (I2C 주소 확인은 건너뜀)"
stop_service
cd "$RPI_DIR"
echo "  센서 초기화에 약 25초 걸려요. 그다음 20초 동안 80cm 안으로 들어왔다 1m 밖으로 나가 보세요"
timeout 50 "$PY" -u distance_sensor.py --sensor tof --threshold-cm 80 --release-cm 100 2>&1 | sed 's/^/     /'
ask "손을 넣었을 때 거리가 줄고 감지(APPROACH)가 찍혔나요?" && ok "거리 센서 정상" || ng "거리 센서 이상 (I2C 배선·센서 가림 확인)"
exit ${FAILED:-0}
