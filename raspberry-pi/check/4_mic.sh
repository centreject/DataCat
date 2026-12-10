#!/bin/bash
# 4. 마이크: 3초 녹음 → 소리 크기 수치 → 녹음한 소리 다시 재생 → 파일 삭제
source "$(dirname "$0")/common.sh"
title "4. 마이크"
CARD=$(arecord -l 2>/dev/null | grep -m1 -i "usb" | sed -E 's/^card ([0-9]+):.*/\1/')
[ -n "$CARD" ] && ok "USB 마이크 (card $CARD)" || { ng "USB 마이크 없음"; exit 1; }
stop_service
F=$(mktemp /tmp/miccheck-XXXX.wav)
echo "  3초 동안 말해 보세요 (예: \"택배 왔어요\")..."
arecord -q -D "plughw:$CARD,0" -f S16_LE -r 16000 -c 1 -d 3 "$F" || ng "녹음 실패"
"$PY" - "$F" <<'PYEOF'
import sys, wave, struct, math
w = wave.open(sys.argv[1]); d = w.readframes(w.getnframes())
x = struct.unpack(f"<{len(d)//2}h", d) or (0,)
peak = max(abs(v) for v in x); rms = math.sqrt(sum(v*v for v in x) / len(x))
print(f"     최대 {peak}/32767, 평균 {rms:.0f}")
print("  ✅ 소리가 잘 들어와요" if peak > 3000 else "  ❌ 소리가 너무 작아요 (마이크 위치·음소거 확인)")
PYEOF
echo "  녹음한 소리를 다시 들려줍니다"
cd "$RPI_DIR"; "$PY" audio_output.py "$F" >/dev/null 2>&1
rm -f "$F"; echo "     (녹음 파일은 삭제했어요)"
exit ${FAILED:-0}
