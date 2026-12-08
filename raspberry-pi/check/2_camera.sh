#!/bin/bash
# 2. 카메라: 인식 → 한 장 촬영 → 해상도·밝기 수치만 확인 → 사진 바로 삭제(내용은 열지 않음)
source "$(dirname "$0")/common.sh"
title "2. 카메라"
rpicam-hello --list-cameras 2>/dev/null | grep -q imx708 && ok "Camera Module 3 인식" || { ng "카메라 인식 안 됨 (리본 케이블 방향·고정 확인)"; exit 1; }
stop_service
F=$(mktemp /tmp/camcheck-XXXX.jpg)
if rpicam-still -n -v 0 -t 1000 --width 2304 --height 1296 -o "$F" 2>/dev/null; then
  ok "촬영됨 ($(du -k "$F" | cut -f1)KB)"
  "$PY" - "$F" <<'PYEOF'
import sys
from PIL import Image, ImageStat
im = Image.open(sys.argv[1]).convert("L"); w, h = im.size
m, s = ImageStat.Stat(im).mean[0], ImageStat.Stat(im).stddev[0]
print(f"     해상도 {w}x{h}, 평균 밝기 {m:.0f}/255, 밝기 편차 {s:.0f}")
if m < 20 or s < 5:
    print("  ❌ 거의 검거나 한 가지 색이에요. 렌즈가 가려졌는지(테이프·보호필름) 확인하세요")
else:
    print("  ✅ 실제 장면이 찍혔어요 (렌즈 가림 없음)")
PYEOF
else
  ng "촬영 실패"
fi
rm -f "$F"; echo "     (점검 사진은 삭제했어요)"
exit ${FAILED:-0}
