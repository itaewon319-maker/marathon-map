"""마라톤온라인(roadrun.co.kr) 대회일정을 크롤링해 지도용 events.json을 만듭니다.

사용법:
    python update.py                # 이번 달부터 12개월치
    python update.py --months 6     # 이번 달부터 6개월치
    python update.py --refresh      # 상세 페이지 캐시를 무시하고 다시 받기

좌표 찾는 순서:
    1. venues.json 에서 force: true 인 항목
    2. 카카오 로컬 키워드 검색 (환경변수 KAKAO_REST_KEY 가 있을 때만, 결과는 cache/geocode.json 에 저장)
    3. venues.json 의 나머지 항목
    4. 시도 중심 좌표
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "cache"
BASE = "http://www.roadrun.co.kr/schedule/"
UA = {"User-Agent": "Mozilla/5.0 (marathon-map crawler)"}
DELAY = 0.3

CENTROID = {
    "서울": (37.5665, 126.9780), "부산": (35.1796, 129.0756), "대구": (35.8714, 128.6014),
    "인천": (37.4563, 126.7052), "광주": (35.1595, 126.8526), "대전": (36.3504, 127.3845),
    "울산": (35.5384, 129.3114), "세종": (36.4800, 127.2890), "경기": (37.4138, 127.5183),
    "강원": (37.8228, 128.1555), "충북": (36.8000, 127.7000), "충남": (36.5184, 126.8000),
    "전북": (35.7175, 127.1530), "전남": (34.8679, 126.9910), "경북": (36.4919, 128.8889),
    "경남": (35.4606, 128.2132), "제주": (33.4890, 126.4983),
}
# 카카오 주소의 시도 표기 → 사이트 지역 표기
ADDR_REGION = {
    "서울": "서울", "부산": "부산", "대구": "대구", "인천": "인천", "광주": "광주", "대전": "대전",
    "울산": "울산", "세종": "세종", "경기": "경기", "강원": "강원", "충북": "충북", "충남": "충남",
    "전북": "전북", "전남": "전남", "경북": "경북", "경남": "경남", "제주": "제주",
}

session = requests.Session()
session.headers.update(UA)


def get(url, **kw):
    r = session.request(kw.pop("method", "GET"), url, timeout=20, **kw)
    r.raise_for_status()
    return r.content.decode("cp949", errors="replace")


def list_month(year, month):
    """한 달치 목록에서 대회 번호를 모읍니다. 쪽 나눔이 있으면 따라갑니다."""
    form = {"course1_key": "", "syoil_key": "", "take_key": "", "area_key": "",
            "syear_key": str(year), "smonth_key": str(month), "search_f": "", "search_k": ""}
    ids, page, seen_pages = [], 1, set()
    while True:
        html = get(BASE + "list.php" + (f"?page={page}" if page > 1 else ""), method="POST", data=form)
        for no in re.findall(r"view\.php\?no=(\d+)", html):
            if no not in ids:
                ids.append(no)
        seen_pages.add(page)
        pages = {int(p) for p in re.findall(r"[?&]page=(\d+)", html)} - seen_pages
        nxt = [p for p in sorted(pages) if p > page]
        if not nxt:
            return ids
        page = nxt[0]
        time.sleep(DELAY)


def parse_detail(html):
    soup = BeautifulSoup(html, "html.parser")
    f = {}
    for label in soup.find_all("td", attrs={"bgcolor": re.compile("86B7DF", re.I)}):
        key = label.get_text(" ", strip=True)
        val_td = label.find_next_sibling("td")
        if not key or val_td is None:
            continue
        for br in val_td.find_all("br"):
            br.replace_with("\n")
        text = val_td.get_text("", strip=False).replace("\xa0", " ")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n\s*\n+", "\n", text).strip()
        f[key] = text
    return f


def fetch_detail(no, refresh):
    path = CACHE / "detail" / f"{no}.html"
    if path.exists() and not refresh:
        return path.read_text(encoding="utf-8")
    html = get(BASE + f"view.php?no={no}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    time.sleep(DELAY)
    return html


def to_event(no, f):
    one = lambda k: re.sub(r"\s+", " ", f.get(k, "")).strip()
    when = one("대회일시")
    m = re.search(r"(\d{4})년\s*(\d{1,2})월\s*(\d{1,2})일", when)
    date = f"{m[1]}-{int(m[2]):02d}-{int(m[3]):02d}" if m else ""
    m = re.search(r"출발시간\s*:?\s*([\d:]+)", when)
    hp = one("홈페이지").replace(" ", "")
    hp = re.sub(r"^https?://(?=https?://)", "", hp)  # 원본의 "http://https://..." 같은 중복 접두어 정리
    intro = f.get("기타소개", "").strip()
    return {
        "id": no, "name": one("대회명"), "date": date, "start": m[1] if m else "",
        "region": one("대회지역"), "venue": one("대회장소"), "courses": one("대회종목"),
        "host": one("주최단체"), "phone": one("전화번호"), "reg": one("접수기간"),
        "url": hp if re.match(r"https?://\S+\.\S+", hp) else "",
        "intro": intro[:300] + ("…" if len(intro) > 300 else ""),
    }


class Geocoder:
    def __init__(self):
        data = json.loads((ROOT / "venues.json").read_text(encoding="utf-8"))
        self.venues = data["venues"]
        self.key = os.environ.get("KAKAO_REST_KEY", "").strip()
        self.cache_path = CACHE / "geocode.json"
        self.cache = json.loads(self.cache_path.read_text(encoding="utf-8")) if self.cache_path.exists() else {}

    def save(self):
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1), encoding="utf-8")

    def table(self, hay, force):
        for v in self.venues:
            if bool(v.get("force")) == force and v["key"] in hay:
                return v
        return None

    def kakao(self, venue, region):
        if not self.key or not venue:
            return None
        q = re.sub(r"\(.*?\)|\(.*$", " ", venue)
        q = re.sub(r"일원|일대|앞$|및.*$|주차징|주차장$", " ", q)
        q = re.sub(r"\s+", " ", q).strip()
        if not q:
            return None
        ck = f"{region}|{q}"
        if ck not in self.cache:
            docs = []
            for query in ([q] if q.startswith(region) else [f"{region} {q}", q]):
                try:
                    r = session.get("https://dapi.kakao.com/v2/local/search/keyword.json",
                                    params={"query": query, "size": 5},
                                    headers={"Authorization": f"KakaoAK {self.key}"}, timeout=10)
                except requests.RequestException as ex:
                    print(f"※ 카카오 검색 실패({ex.__class__.__name__}), 수동 좌표표로 계속합니다.")
                    return None
                if r.status_code in (401, 403):
                    # 키가 틀렸거나 카카오맵 사용 설정이 꺼진 경우: 이번 실행은 카카오 없이 진행
                    print(f"※ 카카오 API 거부({r.status_code}): {r.text[:150]}")
                    print("  키 값과 카카오 개발자 콘솔의 '카카오맵' 사용 설정을 확인하세요. 수동 좌표표로 계속합니다.")
                    self.key = ""
                    return None
                if not r.ok:
                    print(f"※ 카카오 검색 오류({r.status_code}), 이 장소는 건너뜁니다.")
                    return None
                docs = r.json().get("documents", [])
                time.sleep(0.1)
                if docs:
                    break
            self.cache[ck] = [{"name": d["place_name"], "addr": d.get("address_name", ""),
                               "lat": float(d["y"]), "lng": float(d["x"])} for d in docs]
        for d in self.cache[ck]:
            if ADDR_REGION.get(d["addr"][:2]) == region:
                return d
        return None

    def locate(self, e):
        hay = f"{e['venue']} {e['name']}"
        region = e["region"]
        v = self.table(hay, force=True)
        if v:
            return v["lat"], v["lng"], v.get("prec", "venue"), v.get("region") or region, "table"
        k = self.kakao(e["venue"], region)
        if k:
            return k["lat"], k["lng"], "venue", region, "kakao"
        v = self.table(hay, force=False)
        if v:
            return v["lat"], v["lng"], v.get("prec", "venue"), v.get("region") or region, "table"
        if region in CENTROID:
            lat, lng = CENTROID[region]
            return lat, lng, "region", region, "centroid"
        return None, None, "none", region, "none"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=12)
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "events.json"))
    a = ap.parse_args()

    today = dt.date.today()
    ids = []
    y, m = today.year, today.month
    for _ in range(a.months):
        got = list_month(y, m)
        print(f"{y}-{m:02d}: {len(got)}건")
        ids += [i for i in got if i not in ids]
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        time.sleep(DELAY)

    geo = Geocoder()
    events, src_count = [], {}
    for i, no in enumerate(ids, 1):
        f = parse_detail(fetch_detail(no, a.refresh))
        e = to_event(no, f)
        if not e["name"] or "대회취소" in e["name"] + e["venue"]:
            continue
        lat, lng, prec, region, src = geo.locate(e)
        e.update(lat=lat, lng=lng, prec=prec, region=region)
        src_count[src] = src_count.get(src, 0) + 1
        events.append(e)
        if i % 20 == 0:
            print(f"  상세 {i}/{len(ids)}")
    geo.save()

    if not events:
        # 차단·사이트 장애로 아무것도 못 받았을 때 기존 지도를 빈 데이터로 덮어쓰지 않도록 중단
        sys.exit("대회를 하나도 받지 못했습니다. events.json 을 바꾸지 않고 종료합니다.")

    events.sort(key=lambda e: (e["date"], e["name"]))
    out = Path(a.out)
    out.write_text("[\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in events) + "\n]\n", encoding="utf-8")

    print(f"\n저장: {out} ({len(events)}개 대회)")
    print("좌표 출처:", ", ".join(f"{k} {v}" for k, v in sorted(src_count.items())))
    if not geo.key:
        print("※ KAKAO_REST_KEY 가 없어 venues.json 수동 좌표표와 시도 중심만 사용했습니다.")
    rough = [e for e in events if e["prec"] in ("region", "none")]
    if rough:
        print("\n정확한 좌표를 못 찾은 대회 (venues.json 에 추가하면 됩니다):")
        for e in rough:
            print(f"  {e['date']} [{e['region']}] {e['venue']} - {e['name']}")


if __name__ == "__main__":
    main()
