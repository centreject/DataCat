#!/bin/bash
# 7. 응대 프로그램: 다시 켜고 상태·최근 방문 확인. -f를 붙이면 실시간 로그를 계속 보여준다.
source "$(dirname "$0")/common.sh"
title "7. 응대 프로그램"
systemctl is-active --quiet datacat || { echo "  응대 프로그램을 켭니다"; sudo systemctl start datacat; }
sleep 2
systemctl is-active --quiet datacat && ok "실행 중 (시작: $(systemctl show datacat -p ActiveEnterTimestamp --value | cut -d' ' -f2-3))" || ng "실행 안 됨: journalctl -u datacat -n 30 으로 확인"
echo "  최근 기록:"
journalctl -u datacat --since today --no-pager -o cat 2>/dev/null \
  | grep -E "서버:|감시 시작|응대 시작|이벤트 [0-9]+:|안내 재생|녹음 [0-9]|실패|LCD" | tail -10 | sed 's/^/     /'
if [ "$1" = "-f" ]; then
  echo "${B}  [실시간 로그] Pi 앞에 다가가 보세요. Ctrl+C로 종료${N}"
  journalctl -u datacat -f -n 0 -o cat
fi
exit ${FAILED:-0}
