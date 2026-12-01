# 파마리서치 수출 트래커 data.json 생성 (최초 1회용 — 매달 업데이트는 data.json만 고침)
import json, sys
sys.path.insert(0, "/home/claude/regions")
def ms_from(y, m, n):
    out = []
    for _ in range(n):
        out.append(f"{y}-{m:02d}"); m += 1
        if m == 13: y += 1; m = 1
    return out
M106 = ms_from(2018, 1, 106)
# 1) 강릉 시군구 (천 달러): 2018-01~2024-09 = tradedata 지역별 실적, 2024-10~ = InvestingWiki trade_stats
G = json.load(open("gangneung_early.json"))         # {"330499": {"2018.01": 292, ...}, "300490": {...}}
R330 = [14823,13463,9154,14778,14382,11991,14329,8693,6249,7195,11429,6401,7847,7675,6104,8234,6002,7330,8498,6090,5712,3989,4446,4600,3907]
R300 = [206,834,548,128,622,114,402,329,138,329,233,430,1,0,0,119,0,0,1,55,0,0,4,0,0]
def build_series(hs, recent):
    d = {m: int(round(G[hs].get(m.replace("-", "."), 0))) for m in M106 if m < "2024-10"}
    for m, v in zip(reversed(M106[-25:]), recent): d[m] = v
    return dict(sorted(d.items()))
series = {"화장품·리쥬란(330499)": build_series("330499", R330), "의약품(300490)": build_series("300490", R300)}
# 2) 전국 HS 330499 국가별·권역 (천 달러, tradedata 품목별+국가별 전 국가)
NAT = {}
for l in open("cos_nat.txt", encoding="utf-8"):
    k, v = l.strip().split("="); NAT[k] = [int(x) for x in v.split(",")]
ch = {"전체": dict(zip(M106, NAT["전체"]))}
for c in ["미국", "중국", "일본", "홍콩", "영국", "러시아 연방", "베트남"]:
    ch[c] = dict(zip(M106, NAT[c]))
reg = {r: dict(zip(M106, NAT[r])) for r in ["아시아", "미주", "유럽", "중동"]}
reg["기타"] = {m: ch["전체"][m] - sum(reg[r][m] for r in ["아시아", "미주", "유럽", "중동"]) for m in M106}
from ramen_regions import MAP
# 3) 회사 매출실적(백만원 누적) → 천원
EXP = {"2023Q1":19646,"2023Q2":43998,"2023Q3":68977,"2023Q4":92819,"2024Q1":25957,"2024Q2":57410,"2024Q3":89718,"2024Q4":129084,
       "2025Q1":45263,"2025Q2":97154,"2025Q3":147680,"2025Q4":206940,"2026Q1":58777,"2026Q2":142794,"2026Q3":224403}
DOM = {"2023Q1":35796,"2023Q2":78242,"2023Q3":122069,"2023Q4":168192,"2024Q1":48759,"2024Q2":100413,"2024Q3":157314,"2024Q4":221031,
       "2025Q1":71647,"2025Q2":160363,"2025Q3":245264,"2025Q4":329349,"2026Q1":87323,"2026Q2":182011,"2026Q3":271944}
rev_cum = {q: [v * 1000, None] for q, v in EXP.items()}
dom_cum = {q: v * 1000 for q, v in DOM.items()}
KTC = [("2023Q1",5650000,14356907823,.504),("2023Q2",5258000,18508785513,.374),("2023Q3",5136000,18252269434,.37),("2023Q4",4558000,16189447797,.373),
("2024Q1",4408000,19354812205,.303),("2024Q2",6051000,21994827822,.377),("2024Q3",10229000,22372871585,.619),("2024Q4",12957000,27978511768,.649),
("2025Q1",15846000,34323709077,.67),("2025Q2",21831000,36608344237,.837),("2025Q3",22132000,39007903974,.787),("2025Q4",26341000,34500964916,1.108),
("2026Q1",22933000,37409658633,.899),("2026Q2",41840000,62777439984,1.001),("2026Q3",38905000,61329917863,.9)]
fx_q = {q: round(cov * t / c, 1) for q, c, t, cov in KTC}
ofs = {q: round(t / 1e8, 1) for q, c, t, cov in KTC}
# 4) 본인 엑셀 지표(억원)
U = json.load(open("user_data.json", encoding="utf-8"))
user_m = {}
for nm in ["리쥬란 수출", "내수 카드결제액", "면세점", "리엔톡스"]:
    o = U["m"][nm]; user_m[nm] = {l.replace(".", "-"): float(v) for l, v in zip(o["lab"], o["v"]) if v not in ("", None, "-")}
user_q = []
for key, title, cols, note in [("q_exp", "수출: 회사 실제 vs 관세청", ["#5B9BD5", "#FFCB05"], "회사 = 의료기기+화장품 수출(DART 매출실적, 누적에서 빼서 분기 계산) · 4Q26E = FnGuide 컨센(11/30)·자체 추정"),
                               ("q_dom", "내수: 회사 의료기기 내수 vs 카드결제액", ["#5B9BD5", "#FFCB05"], "회사 의료기기 내수 = DART 매출실적 · 4Q26E = 자체 추정(회사 공식 수치 아님)")]:
    b = U["q"][key]
    user_q.append({"title": title, "note": note, "lab": b["lab"],
                   "s": [{"n": s_["n"], "c": cols[i], "v": [float(x) if x not in ("", None, "-") else None for x in s_["v"]]} for i, s_ in enumerate(b["s"])]})
est_rows = json.load(open("est_rows.json", encoding="utf-8"))
last12 = M106[-12:]
share = sum(sum(series[k][m] for k in series) for m in last12) / sum(ch["전체"][m] for m in last12)
D = {"unit": "천 달러", "updated": "2026-12-01", "latest": "2026-10",
 "series": series, "country_hs10": ch, "region_hs": reg, "region_map": MAP,
 "rev_cum": rev_cum, "dom_cum": dom_cum, "ofs_export_eok": ofs, "fx_q": fx_q,
 "user_m": user_m, "user_q": user_q,
 "user_est": {"title": "4Q26 예상 계산 (12/1 작성 기준)", "head": est_rows[0], "rows": est_rows[1:]},
 "user_eyebrow": "본인 엑셀 지표 · 억원 · 리쥬란 수출·면세점·리엔톡스 = 천 달러 × 월평균 환율 환산, 카드결제액 = 원자료 · YoY 자체 계산(회사 공식 수치 아님)",
 "user_h2": "리쥬란 월별 지표",
 "cfg": {"name": "파마리서치", "title": "파마리서치 수출 트래커", "short": "파마",
   "eyebrow1": "HS 330499(기타 화장품 — 리쥬란 화장품·PN 직수출 일부) + 300490(의약품) / 강원 강릉시 신고분 합산 (파마리서치 본사·공장) · 국내 상사 경유 간접수출은 빠짐",
   "h2_1": "파마리서치 관세청 수출",
   "cat_name": "전국 기초화장품", "h2_0": "전국 기초화장품 수출 (카테고리 전체)",
   "eyebrow0": f"전국 HS 330499(기타 화장품 — 기초·스킨케어 등) / 파마리서치 단독 아님 — 최근 12개월 전국의 {share*100:.1f}%가 파마리서치 강릉 · 지역 통계(15일경)보다 먼저 나옴(12일경)",
   "eyebrow2": "전국 HS 330499(기타 화장품) / 파마리서치 단독 아님 · 범례를 누르면 켜고 끔",
   "countries": ["미국", "중국", "일본", "홍콩", "영국", "러시아 연방", "베트남"], "countries_on": ["미국", "중국", "일본"],
   "eyebrow3": "수출데이터 = 관세청 강릉 HS 330499+300490(달러 → 분기 평균 환율로 원화 환산) · 분기",
   "fx_note": "환율 {fx:,.0f}원/$ (분기 평균)",
   "footer": "자료: 관세청 수출입무역통계(지역별 실적 · 품목별+국가별), 파마리서치 분기·사업보고서(매출실적), 본인 엑셀"},
 "notes": "series = 강릉시 HS 330499·300490 수출(천 달러). 2018-01~2024-09 tradedata 지역별 실적, 2024-10~ trade_stats. country_hs10·region_hs = 전국 HS 330499 tradedata 품목별+국가별 전 국가. fx_q = 회사 카드 커버리지×별도수출추정÷셀달러. user_* = 사용자 엑셀(억원)."}
json.dump(D, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("share", round(share, 4), "fx", fx_q["2026Q3"], {k: len(v) for k, v in series.items()})
q = lambda y, qq: sum(sum(series[r][f"{y}-{m:02d}"] for r in series) for m in range(qq*3-2, qq*3+1))
print("chk 2026Q3", q(2026, 3), "vs 38905 | 2024Q3", q(2024, 3), "vs 10229 | 2023Q1", q(2023, 1), "vs 5650")
