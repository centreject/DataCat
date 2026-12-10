# 점검 스크립트 공통 설정. 각 번호 스크립트가 source 한다.
CHECK_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
RPI_DIR=$(dirname "$CHECK_DIR")
SERVER=${DATACAT_SERVER:-https://api.teamdatacat.com}
# 센서·LCD 라이브러리가 설치된 파이썬. 없으면 시스템 python3.
PY=${DATACAT_PY:-/home/cat/datacat-hw-test/.venv/bin/python}
[ -x "$PY" ] || PY=python3
export DATACAT_LCD_MIRROR=${DATACAT_LCD_MIRROR:-1}   # 이 LCD는 좌우 반전해야 정상으로 보인다

B=$(tput bold 2>/dev/null); N=$(tput sgr0 2>/dev/null)
title(){ echo; echo "${B}=== $* ===${N}"; }
ok(){ echo "  ✅ $*"; }
ng(){ echo "  ❌ $*"; FAILED=1; }
ask(){ read -r -p "  → $* [y/n] " a; [ "$a" = y ] || [ "$a" = Y ]; }

# 카메라·마이크·LCD·거리 센서는 응대 프로그램(datacat 서비스)이 잡고 있어서 점검 동안 멈춘다.
# 스크립트가 끝나면 자동으로 다시 켠다(all.sh는 마지막에 한 번만 켠다).
stop_service(){
  systemctl is-active --quiet datacat || return 0
  echo "  (점검 동안 응대 프로그램을 멈춥니다. Pi 비밀번호를 물을 수 있어요)"
  sudo systemctl stop datacat || { echo "  응대 프로그램을 멈추지 못했어요"; exit 1; }
  [ -n "$DATACAT_KEEP_STOPPED" ] || trap 'echo "  (응대 프로그램 다시 켬)"; sudo systemctl start datacat' EXIT
}
