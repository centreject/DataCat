#!/usr/bin/env bash
# 목업 데모용 재실행 스크립트. 실제 Spring 실행은 README-server.md를 따른다.
# 사용: ./deploy.sh
set -euo pipefail
cd "$(dirname "$0")"
git pull --ff-only || echo "git pull 건너뜀 (git 저장소가 아니거나 로컬 변경 있음)"
[ -f .env ] || { cp .env.example .env; echo ".env 를 새로 만들었어요. 비밀번호를 바꿔 주세요."; }
docker compose up -d --build
docker image prune -f >/dev/null
docker compose ps
