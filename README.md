# Splunk 수집(Ingestion) & 쿼리 실험

Splunk Enterprise를 Docker로 띄우고, 데이터를 **수동 업로드 / 파일 자동 모니터링(실시간) / cron 주기 스크립트 / HEC 실시간 푸시 / cron 스케줄 검색** 으로 넣어 본 뒤, SPL 쿼리와 모니터링 화면까지 확인한 실험입니다. 작동 여부 확인과 학습이 목적이라 최소 구성입니다.

- 설치 버전: **Splunk Enterprise 10.6.2** (`splunk/splunk:latest`)
- 라이선스: 무료(Free). 원격 로그인은 `allowRemoteLogin=always`로 열었고, 포트는 `127.0.0.1`에만 바인딩했습니다.

## 접속 정보

| 용도 | URL | 비고 |
|---|---|---|
| 웹 UI (검색, 설정) | http://localhost:8000 | 계정 `admin`, 비밀번호는 `.env`의 `SPLUNK_PASSWORD` |
| **모니터링 (Monitoring Console)** | http://localhost:8000/en-US/app/splunk_monitoring_console/overview | 인덱싱/리소스/라이선스 대시보드 |
| REST API | https://localhost:8089 | 쿼리/설정 자동화용 (자체 서명 인증서, `curl -k`) |
| HEC (실시간 푸시) | https://localhost:8088/services/collector/event | 토큰은 `.env`의 `SPLUNK_HEC_TOKEN` |

## 구성

```
splunk-ingestion-lab/
├── docker-compose.yml          # Splunk 컨테이너 (포트/볼륨)
├── .env                        # 비밀번호·HEC 토큰 (git 제외)
├── apps/lab/                   # Splunk 앱 (컨테이너의 etc/apps/lab 으로 마운트)
│   └── default/
│       ├── indexes.conf        # lab 인덱스
│       ├── inputs.conf         # 파일 모니터(A), 스크립트 cron 입력(B)
│       ├── props.conf          # lab:app(JSON), lab:orders(CSV) 파싱 규칙
│       ├── savedsearches.conf  # cron 스케줄 검색
│       └── server.conf         # 무료 라이선스용 원격 로그인 허용
│   └── bin/metrics.sh          # cron 주기로 실행되는 스크립트 입력
├── scripts/
│   ├── make_manual_csv.py      # 수동 업로드용 CSV 생성
│   ├── gen_live_log.py        # 실시간 JSON 로그 생성 (파일 모니터 대상)
│   ├── send_hec.sh             # HEC로 이벤트 푸시
│   ├── run_queries.sh          # queries.spl 을 REST로 실행 → results/*.csv
│   └── capture_screenshots.py  # headless Chromium으로 화면 캡처
├── queries.spl                 # 실험용 SPL 모음
├── results/                    # 쿼리 실행 결과 CSV
├── data/manual/orders.csv      # 수동 업로드 샘플 (500행)
└── screenshots/                # 아래 본문에서 쓰는 캡처 화면
```

## 실행 방법

```bash
cd splunk-ingestion-lab
docker compose up -d                 # 첫 기동 약 3~5분 (healthy 될 때까지 대기)

python3 scripts/make_manual_csv.py   # 수동 업로드용 CSV 생성
python3 scripts/gen_live_log.py &    # 실시간 로그 생성 (Ctrl+C 또는 kill 로 중지)

# 1) 수동 ingestion (one-shot)
docker exec -u splunk splunk-ingestion-lab /opt/splunk/bin/splunk add oneshot \
  /opt/splunk/var/lab/manual/orders.csv -index lab -sourcetype lab:orders -auth "admin:<PW>"

# 4) HEC 실시간 푸시
./scripts/send_hec.sh

# 쿼리 실행 (결과는 results/ 에 CSV로 저장)
./scripts/run_queries.sh

# 화면 캡처 (screenshots/ 갱신)
python3 scripts/capture_screenshots.py <chromium-binary>
```

정리: `docker compose down` (데이터까지 지우려면 `docker compose down -v`), 생성기는 `kill <pid>`.

## 수집 방식 5가지 (실측)

| # | 방식 | 설정 위치 | 트리거 | 실측 결과 |
|---|---|---|---|---|
| 1 | **수동 업로드** (one-shot) | `splunk add oneshot` 또는 Web UI *Add Data* | 사람이 실행 | `orders.csv` 500행 → `lab:orders` 500건, 필드 자동 추출 |
| 2 | **파일 모니터링** (자동, 실시간에 가까움) | `inputs.conf` `[monitor://...]` | 파일에 새 줄이 추가되면 자동 | 마커 줄을 파일에 append 후 **약 1.6초**에 검색 가능 |
| 3 | **스크립트 입력 + cron 표현식** | `inputs.conf` `[script://...]` `interval = */2 * * * *` | cron 표현식으로 주기 실행 | `lab:metrics` 2분 간격 기록 확인 (타임스탬프 :00, :02, :04 …) |
| 4 | **HEC (HTTP Event Collector)** | Web UI *Settings > Data inputs > HTTP Event Collector* (`.env` 토큰) | 앱이 HTTP로 직접 전송 | 3건 `curl` 전송 → 즉시 검색 가능 (`lab:hec`) |
| 5 | **cron 스케줄 검색** | `savedsearches.conf` `cron_schedule = */5 * * * *` | 검색을 cron으로 주기 실행 | 03:35 UTC 실행, `status=success` (scheduler 로그로 확인) |

정리하면 **"실시간"** 은 파일 모니터(2)와 HEC(4)이고, **"cron"** 은 스크립트 입력(3)과 스케줄 검색(5)입니다. 수동(1)은 한 번 넣는 방식입니다.

### 실시간 지연 측정 방법

`gen_live_log.py`가 쓰는 파일에 마커 줄을 추가하고, 그 마커가 검색에 잡히는 시간을 잽니다.

```
user="LATENCY_<epoch>" 마커 append → REST 검색으로 count=1 될 때까지 폴링 → 1.6 s
```

## 쿼리 실험

전체는 [`queries.spl`](queries.spl), 결과는 [`results/`](results) 에 있습니다. 예시:

**1) 소스타입별 건수와 시간 범위**
```spl
search index=lab | stats count, min(_time) AS first, max(_time) AS last BY sourcetype
```
| sourcetype | count |
|---|---|
| lab:app | 9,255 |
| lab:orders | 500 |
| lab:metrics | 28 |
| lab:hec | 3 |
| csv (수동 업로드, 같은 파일 재업로드) | 500 |

**2) 경로별 5xx 비율 (에러율)**
```spl
search index=lab sourcetype=lab:app | stats count AS total, count(eval(status>=500)) AS errors_5xx, avg(latency_ms) AS avg_ms BY path | eval error_pct=round(errors_5xx*100/total,2) | sort -error_pct
```
→ `/api/orders` 7.05%, `/api/login` 6.64%, `/health` 6.55% … (생성기 설정상 대략 5~7%로 균등)

**3) 경로별 지연 p95**
```spl
search index=lab sourcetype=lab:app | stats perc95(latency_ms) AS p95_ms, median(latency_ms) AS p50_ms BY path | sort -p95_ms
```

**4) 분당 에러 추이**
```spl
search index=lab sourcetype=lab:app level=ERROR | timechart span=1m count AS errors | tail 15
```

**5) 지역별 주문 매출 (CSV 필드 사용)**
```spl
search index=lab sourcetype=lab:orders | stats count AS orders, sum(amount) AS revenue, avg(amount) AS avg_amount BY region | sort -revenue
```
→ busan 147건 / 70,582, seoul 126건 / 57,551, incheon 121건 / 51,486, daegu 106건 / 46,515

**6) 5xx를 많이 받은 사용자 TOP 5**
```spl
search index=lab sourcetype=lab:app status>=500 | top limit=5 user
```

## 화면

### 검색 — 실시간 로그 분당 집계 (level별)
![live timechart](screenshots/02-search-live-log-timechart.png)

### 검색 — 경로별 5xx 집계
![api errors](screenshots/03-search-api-errors-table.png)

### 검색 — 수동 업로드한 주문 CSV 지역별 매출
![orders](screenshots/04-search-orders-by-region.png)

### 검색 — HEC 이벤트와 cron 스크립트 결과
![hec and cron](screenshots/05-search-hec-and-cron.png)

### 설정 — 파일 모니터 입력 (실시간 수집)
![monitor input](screenshots/07-settings-data-inputs-monitor.png)

### 설정 — 스크립트 입력 (cron 표현식 `*/2 * * * *`)
![scripted input](screenshots/08-settings-scripted-inputs-cron.png)

### 설정 — HTTP Event Collector
![hec](screenshots/09-settings-hec-tokens.png)

### 설정 — 인덱스 `lab`
![indexes](screenshots/10-settings-indexes.png)

### Add Data — 수동 업로드 진입 화면
![add data](screenshots/11-add-data-upload.png)

### 모니터링 — Monitoring Console (http://localhost:8000/en-US/app/splunk_monitoring_console/overview)
![monitoring console](screenshots/12-monitoring-console.png)

### 모니터링 — `_internal`로 본 `lab` 인덱스 처리량 (KB/분)
![indexing throughput](screenshots/13-internal-indexing-thruput.png)

## 배운 점 / 함정

- **시간 범위가 결과를 좌우한다.** 처음 `orders` 쿼리를 최근 24시간으로 돌리면 15건만 나옵니다. CSV 날짜는 12월 전체에 퍼져 있어서 범위 밖 데이터가 빠진 것입니다. 쿼리 결과가 적으면 먼저 Time range를 의심하세요.
- **수동 업로드는 중복을 막아 주지 않는다.** 같은 파일을 `csv`와 `lab:orders` 소스타입으로 두 번 올렸더니 `lab` 인덱스에 500건씩 두 벌이 들어갔습니다. `oneshot`은 파일 해시를 보지 않습니다.
- **소스타입을 정의하면 파싱이 명확해진다.** `lab:orders`는 `INDEXED_EXTRACTIONS=csv`와 `TIMESTAMP_FIELDS=order_time`으로 정의했고, `lab:app`은 `KV_MODE=json`과 `TIME_PREFIX`로 시간을 원본 `ts` 값에서 가져옵니다.
- **cron 표현식은 입력 종류에 따라 다르게 쓰인다.** 스크립트 입력은 `interval`에 cron을 넣고, 검색은 `cron_schedule`에 넣습니다. 둘 다 Splunk 스케줄러가 실행하며, `_internal` 로그에서 실행 기록을 볼 수 있습니다.
- **Splunk 재시작에서 누락이 생긴다.** Splunk를 재시작하는 동안 cron 입력 실행이 빠진 구간이 있었습니다(02:22 → 02:36). 운영에서는 재시작 시간대의 공백을 감안해야 합니다.
- **무료 라이선스는 인증이 꺼진다.** 기본값은 원격 로그인이 막히므로 `server.conf`에서 `allowRemoteLogin=always`를 켰습니다. 로컬 실험용이며, 외부에 노출하면 안 됩니다. 포트도 `127.0.0.1`에만 열었습니다.
- **컨테이너 안에서 `splunk restart`를 실행하면 exec 세션과 함께 중단될 수 있다.** 이때는 `docker restart`로 컨테이너째 재시작하는 편이 안전합니다.
- **`docker exec`가 만든 파일의 소유권을 바꿀 수 있다.** 컨테이너의 `splunk` 사용자(uid 41812)가 마운트된 디렉터리 소유권을 가져가서, 호스트에서 쓰려면 같은 uid의 임시 컨테이너가 필요했습니다.

## 참고

- 이 실험의 로그와 주문 데이터는 모두 스크립트로 만든 합성 데이터입니다.
- Enterprise 트라이얼 라이선스 전환은 이미지에 해당 라이선스가 없어서 실패했고, 최종적으로 무료 라이선스 + 원격 로그인 허용으로 진행했습니다.
- 데이터는 `docker compose down -v` 전까지 컨테이너 볼륨에 남고, 생성기는 `data/live/app.log`에 계속 씁니다.
