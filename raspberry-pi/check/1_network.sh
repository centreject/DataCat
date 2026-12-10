#!/bin/bash
# 1. 네트워크: Wi-Fi(핫스팟) 연결, IP, 인터넷, 서버(Pi → Cloudflare → Spring)
source "$(dirname "$0")/common.sh"
title "1. 네트워크"
WIFI=$(nmcli -t -f NAME,DEVICE connection show --active | awk -F: '$2=="wlan0"{print $1}')
[ -n "$WIFI" ] && ok "Wi-Fi: $WIFI" || ng "Wi-Fi 연결 없음 (핫스팟 2.4GHz·WPA2인지 확인)"
ip -4 -br addr | awk '$1!="lo" && $1!="docker0" && $2=="UP"{print "     "$1"  "$3}'
curl -sS -m 8 -o /dev/null https://www.cloudflare.com/cdn-cgi/trace && ok "인터넷 연결됨" || ng "인터넷 안 됨"
R=$(curl -sS -m 10 -A DataCat-Pi/1.0 -o /dev/null -w "%{http_code} %{time_total}" "$SERVER/api/v1/presets" 2>&1)
case "$R" in
  200*) ok "서버 $SERVER 응답 200 ($(echo "$R" | awk '{printf "%.2f초", $2}'))";;
  530*) ng "서버 응답 530: 서버 PC의 터널이 꺼져 있어요";;
  *)    ng "서버 응답: $R";;
esac
exit ${FAILED:-0}
