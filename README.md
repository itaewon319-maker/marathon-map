# 전국 마라톤 대회 지도

[마라톤온라인 대회일정](http://www.roadrun.co.kr/schedule/list.php)을 크롤링해 국내 마라톤·트레일런 대회를 지도에 표시합니다.

## 데이터 갱신

```
pip install requests beautifulsoup4
python update.py              # 이번 달부터 12개월치 → events.json
python update.py --months 6   # 기간 변경
python update.py --refresh    # 상세 페이지 캐시 무시
```

좌표는 `venues.json` 수동 좌표표와 시도 중심으로 정합니다. 환경변수 `KAKAO_REST_KEY`가 있으면 카카오 로컬 검색으로 장소 좌표를 찾습니다.
갱신 후 `events.json`을 커밋·푸시하면 사이트에 반영됩니다.

## 지도

- 배경 지도: [OpenFreeMap](https://openfreemap.org) (© OpenMapTiles, © OpenStreetMap). WebGL을 쓸 수 없으면 Esri Canvas 지도로 바뀝니다.
- 라이브러리: Leaflet, Leaflet.markercluster, MapLibre GL, maplibre-gl-leaflet

일정과 접수 정보는 반드시 원문에서 확인하세요. 위치는 장소명 기준 근사 좌표입니다.

## 첫 화면 (서재 장면)

사이트에 들어가면 `scene/` 폴더의 서재 이미지가 먼저 나옵니다. 대동여지도 액자를 누르면 지도 앱으로 들어가고, 책상 위 태블릿을 누르면 태블릿이 들려 올라온 뒤 지도 앱의 참가 명단으로 이어집니다. 지구본은 그 자리에서 확대되어 돌려 볼 수 있습니다. 오른쪽 화살표를 누르거나 화면을 왼쪽으로 밀면 메달 선반 화면(`scene/shelf_wide.jpg`, `shelf_tall.jpg`)이 나옵니다.

대동여지도 바탕 지도는 위키미디어 공용의 원본 스캔(퍼블릭 도메인)을 `scene/dd/{z}/{x}/{y}.jpg` 타일로 잘라 두어, 확대하면 그 지역만 선명하게 불러옵니다. 타일은 `marathon-desk/tools/dd_tiles.py`로 다시 만들 수 있습니다.

지도 앱은 대동여지도 바탕으로 시작하며, 오른쪽 위에서 다크·캐주얼로 바꿀 수 있습니다. 대동여지도는 지금 지도와 축척이 곳곳에서 달라서, 대동여지도 바탕에서는 대회 표시를 실제 좌표가 아니라 그림 위의 해당 자리에 놓습니다.

- `scene/wide.jpg`(가로), `scene/tall.jpg`(세로·휴대폰): Blender Cycles 렌더
- `scene/{wide,tall}_{korea,participants,world}.png`: 물건별 실루엣. 클릭 영역과 마우스를 올렸을 때 빛나는 효과에 씁니다.
- `scene/meta.json`(렌더 속 지도·지구본 위치, 경위도→대동여지도 좌표 변환), `scene/daedong.jpg`(확대용 지도), `scene/land.json`(지구본 해안선, Natural Earth)
- 대회 핀은 렌더에 굽지 않고 `events.json`으로 화면에서 그리므로, 대회가 바뀌어도 다시 렌더할 필요가 없습니다.
- 원본 장면과 생성 스크립트는 `marathon-desk/`(`make_heritage.py`, `make_site_assets.py`)에 있습니다. 장면을 바꾼 뒤에는 두 스크립트를 차례로 실행하세요.
- 대동여지도 이미지: 김정호, 1861, 퍼블릭 도메인(위키미디어 공용 `Daedongyeojido-full.jpg`)
- 주소 끝에 `#selftest`나 `#board`를 붙이면 첫 화면을 건너뜁니다.

대회 팝업의 '♨ 주변 사우나 보기'를 누르면 대회장 반경 3km 안의 사우나·찜질방을 카카오 장소 검색으로 찾아 지도에 표시합니다(카카오가 안 되면 OpenStreetMap).

'GPX' 탭에서 로그인한 회원이 GPX 파일을 올리고 받을 수 있습니다. 목록과 간단한 경로는 Firestore `gpx`, 원본 파일(gzip 조각)은 `gpxfile`에 저장되며, 누구나 '지도에 보기'로 코스를 볼 수 있습니다. 규칙은 `firestore.rules`에 있습니다.

이름이 '경기둘레길 부천 55코스'처럼 'OO … N코스' 꼴인 GPX가 2개 이상이면 첫 낱말로 자동으로 묶어 보여 줍니다. 묶음을 누르면 코스가 펼쳐지고, '지도에 모두 보기'로 한꺼번에 볼 수 있습니다.

코스마다 횡단보도 수를 보여 줍니다. OpenStreetMap에 등록된 횡단보도 중 경로가 실제로 건너는 곳만 셉니다. 이미 올라온 코스는 `crossings.json`에 미리 계산해 두었고, 새 코스는 '지도에 보기'를 누를 때 한 번 조회합니다.

## 개인 페이지

첫 화면에서 오른쪽으로 넘겨 메달 선반을 누르면 열립니다. 로그인한 회원이 달렸던 대회·기록과 신발을 등록하고, 종목별 최고 기록이 선반에 걸립니다. Firestore `profiles/{소속_이름}` 문서 하나에 저장하며, 규칙이 게시되기 전에는 그 기기에만 저장했다가 게시 후 자동으로 올립니다.

대회 팝업에 날씨가 나옵니다: 작년 같은 날 출발 시각 날씨, 대회가 2주 안이면 올해 예보, 끝난 대회는 당일 날씨([Open-Meteo](https://open-meteo.com), 키 없음).
