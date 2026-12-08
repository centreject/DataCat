#!/bin/bash
# 전체 점검: 1~6을 차례로 돌리고 마지막에 응대 프로그램(7)을 다시 켠다.
#   ./all.sh        전체 점검
#   ./all.sh -f     전체 점검 뒤 실시간 로그 계속 보기
cd "$(dirname "$0")"
export DATACAT_KEEP_STOPPED=1
declare -A R
for s in 1_network 2_camera 3_speaker 4_mic 5_lcd 6_distance; do
  ./$s.sh && R[$s]="✅" || R[$s]="❌"
done
echo; echo "=== 점검 요약 ==="
for s in 1_network 2_camera 3_speaker 4_mic 5_lcd 6_distance; do echo "  ${R[$s]} $s"; done
./7_program.sh "$@"
