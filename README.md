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
