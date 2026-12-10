# Raspberry Pi 단말

방문객 접근 감지(ToF), 사진 촬영, 안내 음성 출력, 발화 녹음을 맡는 현관 단말 코드다. Spring 서버에 연결해 실행하거나(`main.py --server URL`), 서버 없이 Pi 단독으로 실행한다(`main.py --offline`).

| 파일 | 역할 |
| --- | --- |
| `main.py` | 응대 흐름: 접근 감지 → 촬영 → 이벤트 생성 → 재확인 게이트 → 안내 → 녹음 → 완료 안내 |
| `api_client.py` | Spring 단말 API 클라이언트(명세 6장). 표준 라이브러리만 사용 |
| `distance_sensor.py` | 거리 측정, 접근(`APPROACH`)·이탈(`CLEAR`) 판정. `--sensor hcsr04\|tof` |
| `tof_sensor.py` | ToF(I2C) 측정. VL53L5CX(기본) 또는 VL53L0X(`DATACAT_TOF=l0x`). 범위 밖은 최대 거리, 통신 오류만 측정 실패로 넘긴다 |
| `gate.py` | 재확인 게이트. 안내 재생 직전 방문객이 아직 있는지 판단(명세 5.3) |
| `camera.py` | JPEG 촬영(메모리로 반환). Camera Module 3(`rpicam-still`) 또는 USB 웹캠, `DATACAT_CAMERA=auto\|csi\|usb` |
| `audio_output.py` | 안내 음성 출력(ALSA). `presetId` → `sounds/*.wav`, 재생이 끝나야 반환. USB 스피커를 USB ID로 찾는다 |
| `audio_input.py` | VAD 녹음. 16kHz/16bit/mono WAV를 메모리로 반환, 파일 저장 안 함 |
| `cam_preview.py` | USB 웹캠 실시간 미리보기(설치 각도 맞추기용) |
| `lcd_display.py` | 3.5" LCD(ST7796S) 응대 단계별 화면(세로 320×480). `main.py`가 단계마다 호출, LCD가 없거나 실패해도 응대는 계속 |
| `lcd_color_test.py` | LCD 단색 시험(배선·색 순서 확인) |
| `lcd_eyes.py` | 3.5" LCD 눈 애니메이션(가로, 단독 실행용 이전 시안) |
| `SERVER_SETUP.md` | Raspberry Pi 4 환경 설정과 RTX 3090 서버 연동 구성 |

## 장비

| 항목 | 구성 | 상태(2026-10-18) |
| --- | --- | --- |
| 보드 | Raspberry Pi 4, Ubuntu 22.04, Python 3.10 | |
| 거리 센서 | VL53L5CX ToF(8×8 멀티존), I2C 0x29 | 동작 확인(2026-11-22) |
| 거리 센서(이전) | VL53L0X ToF 모듈(VL53LXX-V2), I2C | 코드 유지(`DATACAT_TOF=l0x`) |
| 거리 센서(이전) | HC-SR04 초음파 | 코드 유지(`--sensor hcsr04`) |
| 카메라 | Camera Module 3 Wide(imx708), 2304×1296 | 동작 확인(2026-11-10), 아래 "Camera Module 3" 참고 |
| 카메라(이전) | USB 웹캠(GEMBIRD AX2311), 640×480 | 코드 유지(`--camera usb`) |
| 마이크 | USB 핀마이크(JMTek) | 동작 확인 |
| 스피커 | USB 스피커(C-Media `0d8c:0012`) | 동작 확인(2026-11-22), 볼륨 60% |
| 스피커(이전) | 3.5mm 이어폰 | USB 스피커가 없으면 자동으로 사용 |
| 화면 | 3.5" SPI LCD 480×320(ST7796S), 세로로 사용 | 응대 흐름 연결 확인(2026-11-29) |
| 스피커(예정) | MAX98357A I2S 앰프 | 납땜 손상 의심으로 보류 |

거리 센서는 기획서대로 VL53L5CX(8×8 멀티존)로 바꿨다. 64구역 중 측정 상태가 정상(5, 9)인 구역의 가장 가까운 거리를 한 값으로 쓴다. 서버에는 `triggerType=TOF`, 그 mm 값을 `distanceMm`으로 보낸다.

## 배선

전원을 끈 상태에서 연결한다.

### VL53L5CX (I2C)

| 센서 | Raspberry Pi |
| --- | --- |
| VIN | 3.3V |
| GND | GND |
| SDA | GPIO2(SDA), 물리 핀 3 |
| SCL | GPIO3(SCL), 물리 핀 5 |

VL53L0X와 같은 I2C 버스, 같은 주소 `0x29`다. LCD(SPI)와는 핀이 겹치지 않는다.

### VL53L0X (I2C, 이전 구성)

| 센서 | Raspberry Pi |
| --- | --- |
| VIN | 3.3V, 물리 핀 1 |
| GND | GND, 물리 핀 9 |
| SDA | GPIO2(SDA), 물리 핀 3 |
| SCL | GPIO3(SCL), 물리 핀 5 |

`sudo i2cdetect -y 1`에서 `29`가 보이면 인식된 것이다.

### LCD (SPI, ST7796S)

| LCD | Raspberry Pi |
| --- | --- |
| VCC | 3.3V, 물리 핀 17 |
| GND | GND, 물리 핀 9 |
| BL | GPIO18, 물리 핀 12 (코드에서 켠다) |
| RST | GPIO27, 물리 핀 13 |
| MOSI | GPIO10(MOSI), 물리 핀 19 |
| MISO | GPIO9(MISO), 물리 핀 21 |
| DC | GPIO25, 물리 핀 22 |
| SCLK | GPIO11(SCLK), 물리 핀 23 |
| CS | GPIO8(CE0), 물리 핀 24 |

SPI 활성화(`dtparam=spi=on`)가 필요하다. `cat` 계정은 `dialout` 그룹이라 sudo 없이 SPI·GPIO를 쓸 수 있다. 눈 애니메이션 실행: `python3 lcd_eyes.py` (apt: `python3-spidev python3-rpi.gpio python3-pil python3-numpy`). 지금은 초당 약 5프레임이다.

### HC-SR04 (이전 구성)

| HC-SR04 | Raspberry Pi |
| --- | --- |
| VCC | 5V, 물리 핀 2 |
| GND | GND, 물리 핀 6 |
| TRIG | GPIO24, 물리 핀 18 |
| ECHO | 분압 회로를 거쳐 GPIO23, 물리 핀 16 |

**5V ECHO 신호를 Pi GPIO에 직접 연결하면 안 된다.** ECHO–분기점 330Ω, 분기점–GND 470Ω으로 낮춰 GPIO23에 연결한다(약 2.94V). 배선 참고: [GPIO Zero DistanceSensor](https://gpiozero.readthedocs.io/en/stable/api_input.html#distancesensor-hc-sr04).

```text
HC-SR04 ECHO ── [330Ω] ──┬── GPIO23 (물리 핀 16)
                        │
                      [470Ω]
                        │
Pi GND ──────────────────┴── HC-SR04 GND
```

MAX98357A는 GPIO18·19·21(I2S)을 쓰므로 센서 핀과 겹치지 않는다.

## 설치

새 Pi에서는 설치 스크립트 한 번이면 아래 수동 설치와 같은 결과가 된다(패키지, I2C, 그룹 권한, 가상환경, 장치 확인).

```bash
cd raspberry-pi && ./setup.sh
```

수동 설치:

```bash
# I2C 활성화: /boot/firmware/config.txt 에 dtparam=i2c_arm=on (Ubuntu Pi 이미지 기본값)
sudo apt install -y i2c-tools python3-venv python3-rpi.gpio

# 장치 권한. 이 Ubuntu 이미지는 /dev/i2c-*를 i2c가 아니라 dialout 그룹에 준다(/lib/udev/rules.d/99-gpio.rules)
sudo usermod -aG dialout,video,audio $USER
# 다시 로그인해야 적용된다. 재로그인 전에 시험하려면 명령 앞에 sg <그룹> -c "..."를 붙인다.

python3 -m venv --system-site-packages .venv   # RPi.GPIO(apt)를 venv에서 쓰기 위해
.venv/bin/pip install -r requirements.txt
```

권한 문제는 증상이 서로 달라 헷갈린다.

| 증상 | 원인 |
| --- | --- |
| `PermissionError: '/dev/i2c-1'` | `dialout` 그룹 없음 |
| `arecord: no soundcards found` (카드가 있는데도) | `audio` 그룹 없음 |
| 웹캠 `/dev/video0`를 열 수 없음 | `video` 그룹 없음 |

## Docker로 실행

Pi에 Docker가 있으면 가상환경 없이 컨테이너로 실행할 수 있다. 호스트의 I2C 활성화(`dtparam=i2c_arm=on`)는 그대로 필요하다. Pi 4 실기에서 빌드(약 4분, 이미지 약 820MB)와 장치 동작(ToF·웹캠·마이크·3.5mm 출력)을 확인했다.

```bash
docker compose up -d --build                                       # main.py --offline 상시 실행
docker compose logs -f
docker compose run --rm pi python distance_sensor.py --sensor tof  # 장치별 시험
```

- 장치는 `/dev/i2c-1`, `/dev/gpiomem`, `/dev/video0`, `/dev/snd`를 넘긴다. 컨테이너는 root로 돌아 그룹 권한이 필요 없다.
- 컨테이너에서는 보드 자동 감지가 실패할 수 있어 `BLINKA_FORCEBOARD=RASPBERRY_PI_4B`로 지정한다.
- 프리셋 음원은 이미지에 넣지 않고 `./sounds`를 읽기 전용으로 붙인다.

참고: 이 이미지는 일반 PC Docker에서 그대로 실행되지 않는다.

- Pi에서 빌드한 이미지는 ARM64용이라 x86 PC에서는 `exec format error`(에뮬레이션 시 느리게 동작). 같은 Dockerfile을 PC에서 다시 빌드하면 PC용 이미지는 만들어진다.
- I2C·GPIO·웹캠·사운드 장치를 컨테이너에 넘기는 구성이라 해당 장치가 없는 PC에서는 컨테이너가 시작되지 않는다.
- PC에서는 단위 테스트(`python3 -m unittest`)로 로직을 확인하고, 서버 쪽 시험은 `datacat-stack/pi-sim.ps1`(feature/app-design)로 Pi 요청을 흉내 낸다.

## 장치별 시험

모든 명령은 이 폴더에서 실행한다. USB 마이크와 USB 스피커는 둘 다 이름이 "USB Audio Device"라 카드 번호와 이름(`Device`, `Device_1`)이 연결 순서로 바뀔 수 있다. 그래서 코드는 USB ID로 카드를 찾는다(마이크 JMTek `0c76:160a`, 스피커 C-Media `0d8c:0012`). 직접 정하려면 `DATACAT_AUDIO_IN`, `DATACAT_AUDIO_OUT`에 ALSA 장치 이름을 넣는다.

```bash
# 장치 확인
i2cdetect -y 1                      # ToF: 29
arecord -l; aplay -l                # 마이크·스피커: USB Audio Device
grep . /proc/asound/card*/usbid     # 0c76:160a 마이크, 0d8c:0012 스피커
rpicam-hello --list-cameras        # Camera Module 3: imx708_wide
ls /dev/video*                      # USB 웹캠(CSI 카메라를 달면 video0은 unicam이 차지)

# 거리 센서: 거리만 출력 / 접근·이탈 판정
.venv/bin/python distance_sensor.py --sensor tof
.venv/bin/python distance_sensor.py --sensor tof --threshold-cm 30 --release-cm 50

# 카메라: 한 장 저장(기본 auto) / USB 웹캠 강제 / USB 웹캠 실시간 미리보기(브라우저 http://localhost:8090)
.venv/bin/python camera.py cam_test.jpg
.venv/bin/python camera.py --camera usb --device 1 cam_test.jpg
.venv/bin/python cam_preview.py

# 스피커: 삐 소리 / WAV 파일 / 프리셋(sounds/ 음원 필요)
.venv/bin/python audio_output.py
.venv/bin/python audio_output.py some.wav
.venv/bin/python audio_output.py 1

# 마이크: VAD 녹음 후 바로 재생(파일로 남기지 않음)
.venv/bin/python audio_input.py

# LCD: 단색 시험(빨강→초록→파랑→흰색→검정) / 응대 화면 6개 차례로 / 한 화면 / LCD 없이 PNG로 저장
python3 lcd_color_test.py
.venv/bin/python lcd_display.py
.venv/bin/python lcd_display.py done
.venv/bin/python lcd_display.py --save /tmp/lcd

# 스피커 볼륨(USB 스피커 60% = -15dB가 현관에서 적당했다). 재부팅 후에도 유지하려면 store
amixer -c Device_1 sset PCM 60% && sudo alsactl store
```

## 응대 흐름

```bash
.venv/bin/python main.py --server http://<Spring IP>:8080 [--threshold-cm 30 --release-cm 50]
.venv/bin/python main.py --offline   # 서버 없이
```

1. 감지 거리 안쪽 3회 연속 → `APPROACH`, 웹캠 촬영
2. 이벤트 생성 → (서버 흉내) `START_RECEPTION`
3. 재확인 게이트. 방문객이 떠났으면 안내 없이 `VISITOR_LEFT`로 종료
4. 안내 재생(presetId 1). **안내 멘트 재생이 성공한 뒤에만 마이크를 연다**(명세 5.3). 실패하면 삐 소리의 성공 여부와 관계없이 녹음하지 않고 `DEVICE_CANCELLED`로 종료한다.
5. VAD 녹음. 5초 안에 발화가 없으면 `TIMEOUT`으로 종료
6. 음성 전송 → (서버 흉내) 녹음을 다시 들려줌 → 완료 안내(presetId 2)
7. 방문객이 떠나 `CLEAR`가 나올 때까지 다음 응대를 하지 않음

### LCD 화면 (2026-11-29)

| 단계 | 화면 |
| --- | --- |
| 대기, `CLEAR` 뒤 | 대기 눈 |
| `APPROACH` | 안녕하세요 |
| 안내가 끝나고 마이크를 열 때 | 녹음 중(말씀해 주세요). 안내 재생 전에는 띄우지 않는다 |
| 녹음 끝, 음성 전송 중 | 확인하고 있어요 |
| 완료 안내 | 접수되었습니다 |
| 이벤트 생성·음성 전송 실패, 안내 실패, 마이크 오류 | 지금은 접수할 수 없어요 |
| 발화 없음(`TIMEOUT`), 방문객 이탈, 응대 안 함, 409 | 대기 눈 |

- 그림은 L1 그림 초안(김민중, 세로 320×480)을 보고 코드로 그린 것이다. 원본 PNG(`01_detect.png`~`05_error.png`)를 `lcd/`에 넣으면 그 그림을 쓴다. 대기 눈은 원본이 없어 코드 그림을 쓴다.
- 방향: 외함에 위아래로 설치한 지금 시제품은 `DATACAT_LCD_FLIP=1 DATACAT_LCD_MIRROR=1`(180도 + 좌우 반전). LCD를 쓰지 않으려면 `DATACAT_LCD=off`.
- 실장비 확인(2026-11-29, `--offline`): 21.4cm 접근 → 안녕하세요 → 안내 → 녹음 중 → 2.2초 녹음 → 확인하고 있어요 → 접수되었습니다 → 이탈 3초 뒤 대기 눈. 마이크를 뺀 상태와 출력 장치를 없는 장치로 지정한 상태에서는 녹음 없이 `DEVICE_CANCELLED`, 오류 화면.

서버 요청 대기는 10초. 이벤트 생성·음성 전송이 실패하면(연결 실패, 503 등) 오류 안내(presetId 3)를 재생한다. `/audio`가 409이면 현재 응대를 끝내고, 같은 녹음을 다시 보내거나 완료 안내를 재생하지 않는다. 이후에는 `CLEAR`를 기다리는 기존 감시 흐름으로 돌아간다.
마이크 `OSError`도 `DEVICE_CANCELLED`로 종료한다. 종료 알림 실패는 로그만 남기며, 서버의 대기 방문 자동 만료가 후속 정리를 맡는다(기본 120초).

`--offline`의 서버 응답은 `main.py`의 `OfflineServer`가 명세의 정상 응답을 흉내 낸 것이다. 프리셋 음원(`sounds/greeting.wav`, `completion.wav`, `fallback.wav`)은 `model-service/preset-audio/final/`의 음원을 복사한 것이다. 팀 투표로 완료 안내는 B안(`completion_alt.wav`, blind4 L)을 `completion.wav`로 쓴다. 재생 실패 시 삐 소리는 오류 표시용이며, 녹음 안내를 대신하지 않는다.

## VL53L5CX 참고 (2026-11-22)

- 라이브러리: `sparkfun_qwiic_vl53l5cx` 2.0.0. 시작할 때 펌웨어(86KB)를 I2C로 올려 초기화에 약 24초 걸린다(I2C 100kHz).
- 이 라이브러리는 4×4(16구역)로 바꾸면 데이터가 오지 않아 8×8(64구역)을 쓴다.
- 15Hz로 설정해도 I2C 100kHz에서는 초당 약 2.7회 읽힌다. 읽을 때마다 새 프레임을 기다려 받는다(최대 2초). 같은 프레임을 접근 3회·게이트 확인에 여러 번 세지 않기 위해서다(이슈 #27).
- 센서를 손이나 물체로 가리면 3cm 미만 값이 나온다. 이 값을 버리지 않고 가장 가까운 거리로 써서 측정 실패로 처리한다. 빈 현관(400cm)으로 보면 방문객이 있는데도 `CLEAR`가 나오기 때문이다.
- 시야가 넓어(대각 약 63°) 센서 옆의 책상·벽도 가까운 값으로 잡힌다. 설치할 때 해제 거리(기본 100cm) 안쪽에 고정물이 없게 둔다.
- **거리 단위:** 센서 원본은 1/4mm 단위인데 라이브러리가 4로 나누지 않아 실제의 4배로 읽혔다. 2026-12-09에 `tof_sensor.py`에서 보정하고 기본값을 감지 80cm/해제 100cm로 바꿨다. 이 문서에서 그 전에 잰 VL53L5CX 거리는 실제로는 약 1/4이다.
- 2026-11-22 서버 연동 확인: 이벤트 33, 26.4cm 접근 → 안내 → "택배였습니다" → 배송 > 택배, 완료 안내.

## 판정 규칙

- **접근:** 감지 거리 이내 값이 3회 연속(`--samples`) → `APPROACH` 한 번
- **이탈:** 해제 거리 이상이 3초(`--clear-s`) 이어지면 `CLEAR`. 기획서 복귀 안정화 시간(권장 3~5초). 측정 횟수가 아니라 시간으로 재므로 센서의 측정 주기와 관계없다(이전에는 30회로 세어 VL53L5CX에서 약 14초 걸렸다).
- 두 거리 사이에서는 상태 유지. 중간에 한 번이라도 다시 가까워지면 처음부터 센다.
- **ToF 범위 밖:** 앞이 비면 VL53L0X는 약 8190mm를 준다. VL53L5CX는 측정 상태가 정상(5, 9)인 구역이 하나도 없을 때 같은 값으로 바꾼다. 이것을 측정 실패로 두면 이탈을 확인하지 못하므로 최대 거리(400cm)로 바꾼다. 그래서 tof의 해제 거리는 400cm보다 작아야 한다.
- **측정 실패:** I2C 오류, 응답 지연(VL53L0X 0.5초, VL53L5CX 읽기 시작 후 2초 동안 새 프레임 없음), 3cm 미만(센서 가림) / 응답 없음, 2~400cm 밖(HC-SR04). 실패는 이탈로 보지 않는다. VL53L5CX의 2초는 읽기를 시작한 때부터 재므로, 응대(촬영·녹음)로 한동안 읽지 않았어도 정상 센서를 오류로 보지 않는다.
- **재확인 게이트:** 새 측정 3회(VL53L5CX 약 1.1초), 유효값의 과반이 해제 거리 안쪽이면 방문객 있음. 유효값이 없으면 이탈로 본다.

실측(손, 감지 30cm/해제 50cm): 접근·이탈 모두 정상. 손이 50cm 가까이 멀어지면 가끔 범위 밖(120cm)으로 튀지만 이탈은 3초 동안 이어져야 해서 영향 없음. 사람 몸 기준 감지·해제 거리는 설치 위치에서 다시 정한다.

## VAD 녹음 규칙

| 항목 | 값 | 근거 |
| --- | --- | --- |
| 형식 | WAV, PCM 16-bit, 16kHz, mono | 명세 6.3 |
| 종료 | 발화 뒤 침묵 800ms | 명세 6.3(700~1,000ms) |
| 발화 시작 | 최근 300ms 중 180ms 이상 음성 | 문 닫는 소리 같은 짧은 잡음 무시 |
| 발화 없음 | 마이크 개방 후 5초 → `TIMEOUT` | 명세 6.4 |
| 최대 길이 | 30초 | 모델이 앞 30초만 전사(명세 7.2) |
| 저장 | 메모리에서만 처리, 오류 시에도 마이크 즉시 닫음 | Zero-Storage, 명세 11장 |

## 테스트

```bash
python3 -m unittest -v
```

GPIO·센서 없이 일반 PC에서도 판정 로직, ToF 값 변환, 재확인 게이트, VAD 종료 조건, 음성 출력 오류 처리, USB 사운드카드 찾기, API 요청 형식을 검사한다. 기존 38개에 응대 오류 흐름 13개, 거리 센서 판정(이슈 #27) 5개, LCD 화면(그리기·응대 단계별 화면 순서) 11개를 추가해 총 67개다.
`test_session_safety.py`는 안내 실패 시 녹음 차단, 마이크 오류 종료, 정상 무발화와 구분, HTTP 409 처리를 검사한다. 2개는 로컬 시험용 HTTP 서버와 실제 `SpringClient`를 사용하며, 실제 Spring·DB·하드웨어 시험은 아니다.
검토 범위·실장비 확인 절차는 [응대 오류 처리 검토안](docs/session-safety-review.md)을 따른다.

## 실서버 연동 시험 (2026-10-18)

Pi 4 → 3090 서버(Spring `feature/image-upload` + 실제 모델 `lite` + MySQL, `datacat-stack` compose)로 응대 흐름 전체를 실행했다.

| 단계 | 결과 |
| --- | --- |
| ToF 접근 감지 → 촬영 | 정상. 접근 후 촬영 완료까지 1.1~2.2초 |
| `POST /device/events` | 정상. 서버 응답 0.08~1.2초 |
| 사람 사진 | `START_RECEPTION` → 재확인 게이트 → 안내 → 마이크 개방 → VAD 녹음(2.2초) 정상 |
| 사람 없는 사진 | `SILENT_STANDBY`, 응대 안 함 |
| `POST /device/events/{id}/audio` | 404(Spring 미구현) → 오류 안내(presetId 3) 재생 |
| 이탈 | `CLEAR` 후 감시 상태 복귀 |

- 카메라 방향이 틀어지면(책상을 향함, 뒤집힘) 사람이 있어도 `SILENT_STANDBY`. 설치 시 카메라를 똑바로, 센서와 같은 방향으로 둔다.
- 사람 피규어는 감지되지 않았고, 휴대폰 화면의 사람 얼굴 사진은 감지됐다.
- 같은 기기의 30초 이내 재요청은 서버가 기존 이벤트에 합친다(명세 6.1). 경우를 바꿔 시험할 때는 30초 간격을 둔다.
- 시험 사진·녹음은 저장소에 올리지 않는다(Zero-Storage, 촬영 공간 노출).

## 다음 작업

1. 최신 main의 Spring `/audio`·`/end`와 응대 오류 처리 재시험. 서버 구현은 완료됐으며, Pi 수정안의 안내 실패·마이크 오류·409를 [검토 절차](docs/session-safety-review.md)로 확인
2. 준비된 프리셋 음원 3개(인사·완료·오류 안내)를 실제 스피커에서 청취하고 녹음 순서 확인
3. 설치 위치에서 감지·해제 거리 결정
4. MAX98357A 복구 시 `audio_output.py`의 `DEFAULT_DEVICE`만 I2S 카드로 변경
5. 촬영 지연 단축(실서버 시험에서 접근 후 촬영까지 약 2초, 카메라를 미리 열어 두는 방식 검토)

## Camera Module 3 (Ubuntu 22.04)

Ubuntu 22.04의 5.15 커널에는 imx708 드라이버가 없어 OS를 바꾸지 않고 따로 넣었다(2026-11-10, Pi 4 실기 확인).

- 드라이버: 라즈베리파이 커널 `rpi-5.15.y`의 `imx708.c`, `dw9807-vcm.c`(오토포커스)를 DKMS(`imx708/1.0`, 소스 `/usr/src/imx708-1.0`)로 설치. 커널이 바뀌면 자동으로 다시 빌드된다.
- 오버레이: 같은 브랜치의 `imx708-overlay.dts`를 컴파일해 `/boot/firmware/overlays/imx708.dtbo`에 넣음(사본 `/usr/local/share/imx708/`). `config.txt`는 `camera_auto_detect=0`, `dtoverlay=imx708`.
- 사용자 공간: `raspberrypi/libcamera`(rpi/vc4만)와 `rpicam-apps`를 소스 빌드해 `/usr/local`에 설치.
- 확인: `rpicam-hello --list-cameras`에 `imx708_wide`, `python3 camera.py`가 약 1.3초에 2304×1296 JPEG 저장.
- 렌즈 방향: `DATACAT_CAMERA_ROTATION=180`(0/180만 가능). 해상도는 `DATACAT_CAMERA_WIDTH`/`HEIGHT`.
- Docker 이미지에는 libcamera가 없어 컨테이너에서는 아직 CSI 카메라를 쓸 수 없다. 당분간 가상환경으로 실행한다.
