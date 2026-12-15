"""관세청 수출입무역통계(tradedata.go.kr)에서 새 달 수출을 받아 회사별 data.json 을 갱신한다.

GitHub Actions(.github/workflows/update.yml)가 매달 13~18일에 돌린다. 표준 라이브러리만 쓴다.
- 바꾸는 것: country_hs10 · country_recent · region_hs · 시군구 계열(gangnam/cheonan/series) · latest · updated
- 안 건드리는 것: user_m · user_q · user_est · rev_cum · dom_cum 등 나머지 전부
- 지역(시군구) 통계가 나온 달까지만 반영한다(전국은 12일경, 지역은 15일경).
사용: python3 update.py [--check]   (--check 면 파일을 쓰지 않고 차이만 출력)
"""
import json, re, sys, time, urllib.request, urllib.parse, datetime

BASE = "https://tradedata.go.kr/cts/hmpg/"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
KST = datetime.timezone(datetime.timedelta(hours=9))

def post(path, params):
    data = urllib.parse.urlencode(params).encode()
    err = None
    for i in range(4):
        try:
            req = urllib.request.Request(BASE + path, data=data, headers={
                "User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "X-Requested-With": "XMLHttpRequest", "Referer": "https://tradedata.go.kr/cts/index.do"})
            t = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
            j = json.loads(t)
            if "items" not in j or j.get("searchresult", "OK") != "OK":
                raise RuntimeError("응답 이상: %r" % list(j)[:5])
            return [x for x in j["items"] if re.fullmatch(r"\d{4}\.\d{2}", str(x.get("priodTitle") or "").strip())]
        except Exception as e:
            err = e; time.sleep(5 * (i + 1))
    raise RuntimeError("tradedata %s 실패: %s" % (path, err))

def num(s):
    s = str(s or "0").replace(",", "").strip()
    return round(float(s)) if s else 0

def ym(t):  # '2026.11' -> '2026-11'
    return t.strip().replace(".", "-")

def hs_cols(hs):
    c = "HS%d_SGN" % len(hs)
    return {"hsSgnGrpCol": c, "hsSgnWhrCol": c, "hsSgn": hs}

def common(fr, to):
    return {"priodKind": "MON", "priodFr": fr, "priodTo": to, "statsBase": "acptDd",
            "showPagingLine": "5000", "sortColumn": "", "sortOrder": ""}

def total(hs, fr, to):  # 품목별 전국 합계, 천 달러
    rows = post("retrieveTrade.do", dict(common(fr, to), tradeKind="ETS_MNK_1020000A", ttwgTpcd="1000", **hs_cols(hs)))
    return {ym(r["priodTitle"]): num(r["expUsdAmt"]) for r in rows}

def by_country(hs, fr, to):  # 품목별+국가별 전 국가, 천 달러 {월: {국가: 값}}
    rows = post("retrieveTrade.do", dict(common(fr, to), tradeKind="ETS_MNK_1020000E", ttwgTpcd="1000", **hs_cols(hs)))
    out = {}
    for r in rows:
        out.setdefault(ym(r["priodTitle"]), {})[r["cntyNm"].strip()] = num(r["expUsdAmt"])
    return out

def by_sgg(sido, sgg, hs, fr, to):  # 지역별 실적(시군구), 천 달러
    rows = post("retrieveTradeRegion.do", dict(common(fr, to), tradeKind="ETS_MNK_1040000A", sidosggKind="sgg",
                sidoCd=sido, sggCd=sgg, imexTpcd="EXP_TMPR_CD", **hs_cols(hs)))
    return {ym(r["priodTitle"]): num(r["expUsdAmt"]) for r in rows}

# 회사별 설정. local: (data.json 안 위치, 시도, 시군구, HS). 첫 번째가 '지역 통계 나왔나' 기준.
CFG = {
    "inbody": {"hs_nat": "9018198000", "alias": {"러시아": "러시아 연방", "UAE": "아랍에미리트 연합", "사우디": "사우디아라비아"},
               "local": [(("gangnam",), "11", "135", "901819"), (("cheonan",), "44", "330", "901819")]},
    "samyang": {"hs_nat": "190230", "alias": {},
                "local": [(("series", "밀양"), "48", "627", "190230"), (("series", "원주"), "51", "220", "190230"),
                          (("series", "익산"), "52", "570", "190230")]},
    "pharma": {"hs_nat": "330499", "alias": {},
               "local": [(("series", "화장품·리쥬란(330499)"), "51", "210", "330499"),
                         (("series", "의약품(300490)"), "51", "210", "300490")]},
}

def add_m(m, k):
    y, mo = map(int, m.split("-")); n = y * 12 + mo - 1 + k
    return "%04d-%02d" % (n // 12, n % 12 + 1)

def main():
    check = "--check" in sys.argv
    now = datetime.datetime.now(KST)
    last_closed = add_m(now.strftime("%Y-%m"), -1)
    new_latest = []
    for c, cf in CFG.items():
        p = "%s/data.json" % c
        raw = open(p, encoding="utf-8").read(); d = json.loads(raw)
        start = add_m(d["latest"], -3)
        fr, to = start.replace("-", ""), last_closed.replace("-", "")
        loc = [(path, by_sgg(sd, sg, hs, fr, to)) for path, sd, sg, hs in cf["local"]]
        ready = sorted(loc[0][1])
        if not ready:
            print(c, "지역 통계 없음"); continue
        top = ready[-1]
        months = [m for m in (add_m(start, i) for i in range(12)) if m <= top]
        tot = total(cf["hs_nat"], fr, to)
        cty = by_country(cf["hs_nat"], fr, to)
        miss = [m for m in months if m not in tot or m not in cty]
        if miss:
            raise RuntimeError("%s 전국 자료 빠짐: %s" % (c, miss))
        rmap = {n: g for g, names in d["region_map"].items() for n in names}
        changes = []
        def setv(dct, m, v, label):
            if dct.get(m) != v: changes.append("%s %s %s→%s" % (label, m, dct.get(m), v))
            dct[m] = v
        for m in months:
            ch = d["country_hs10"]
            setv(ch["전체"], m, tot[m], "전체")
            for name in ch:
                if name != "전체": setv(ch[name], m, cty[m].get(cf["alias"].get(name, name), 0), name)
            for name in d.get("country_recent", {}):
                setv(d["country_recent"][name], m, cty[m].get(cf["alias"].get(name, name), 0), "recent " + name)
            reg = {g: 0 for g in d["region_hs"]}
            for n, v in cty[m].items():
                g = rmap.get(n, "기타"); reg[g] = reg.get(g, 0) + v
            for g in d["region_hs"]:
                setv(d["region_hs"][g], m, reg.get(g, 0), "지역 " + g)
            for path, vals in loc:
                tgt = d
                for k in path: tgt = tgt[k]
                setv(tgt, m, vals.get(m, 0), "/".join(path))
        if "region_approx" in d:
            d["region_approx"] = [x for x in d["region_approx"] if x not in months]
        moved = top > d["latest"]
        d["latest"] = max(d["latest"], top)
        if changes or moved:
            d["updated"] = now.strftime("%Y-%m-%d")
        print("==", c, "반영 달", months[0], "~", top, "바뀐 값", len(changes))
        for x in changes: print("  ", x)
        if moved: new_latest.append(top)
        if not check and (changes or moved):
            open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
    if new_latest:
        print("NEW_LATEST=" + max(new_latest))

if __name__ == "__main__":
    main()
