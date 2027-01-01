"""1~10일·1~20일·월 전체 잠정 수출을 공개 텔레그램 채널에서 읽어 flash.json 을 채운다.

GitHub Actions(.github/workflows/flash.yml)가 돌린다. 표준 라이브러리만 쓴다. 로그인 없이 보이는 t.me/s 미리보기만 읽는다.
- 관세청이 직접 공개하는 10일 잠정치에는 라면이 없어서, 증권사 등이 올리는 전국 라면 잠정치를 쓴다.
- 읽는 곳: 교보 권우정(금액) · 간스의 제로부터자가발전(금액) · 유안타 손현정(증감률만 → 우리 과거 값으로 금액 환산)
  · 에픽AI 의 TRASS 요약(정수 증감률만, 1일 오전에 가장 먼저 나온다). 이걸로만 만든 값은 "어림"에 적어 두고, 다른 곳 값이 나오면 바꾼다
- 검사를 통과한 값만 넣는다. 못 읽거나 이상하면 flash.json 을 그대로 두고 까닭을 찍는다.
사용: python3 flash.py [--check]        확인만(파일 안 바꿈)
      python3 flash.py --test 2026-12   그 달 값을 지웠다 치고 다시 읽어 지금 값과 비교(파일 안 바꿈)
"""
import calendar, datetime, html, json, re, sys, time, urllib.parse, urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
KST = datetime.timezone(datetime.timedelta(hours=9))
KEY = "라면"

def add_m(m, k):
    n = int(m[:4]) * 12 + int(m[5:]) - 1 + k
    return f"{n // 12}-{n % 12 + 1:02d}"

def posts(channel, q):
    """[(글 날짜, 글 본문)] — 전달된 글은 뺀다."""
    url = f"https://t.me/s/{channel}?" + urllib.parse.urlencode({"q": q})
    err = None
    for i in range(3):
        try:
            t = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=40).read().decode("utf-8")
            break
        except Exception as e:
            err = e; time.sleep(5 * (i + 1))
    else:
        raise RuntimeError(f"{channel} 못 읽음: {err}")
    out = []
    for b in t.split("tgme_widget_message_wrap")[1:]:
        x = re.search(r'<div class="tgme_widget_message_text js-message_text"[^>]*>(.*?)</div>', b, re.S)
        d = re.search(r'<time[^>]*datetime="([\d-]+)', b)
        if not x or not d or "tgme_widget_message_forwarded_from" in b: continue
        s = re.sub(r"<br\s*/?>", "\n", x.group(1))
        out.append((d.group(1), html.unescape(re.sub(r"<[^>]+>", "", s)).replace("\xa0", " ")))
    return out

PCT = r"([+-]?[\d,.]+)%"
f = lambda s: float(s.replace(",", ""))

def read_kyobo(items):
    """{(달, 10|20|30): (금액 천 달러, YoY%, MoM%)}"""
    out = {}
    for _, t in items:
        h = re.search(r"(20\d\d)년 (\d{1,2})/1~(10|20) 라면 수출", t) or re.search(r"(20\d\d)년 (\d{1,2})월 음식료/담배 수출()", t)
        if not h: continue
        body = t[h.end():].split("일 평균")[0]
        v = re.search(r"라면\s*\n>?\s*전체 \$([\d,.]+)m \(yy " + PCT + r", mm " + PCT, body)
        if v: out[(f"{h[1]}-{int(h[2]):02d}", int(h[3] or 30))] = (f(v[1]) * 1000, f(v[2]), f(v[3]))
    return out

def read_gans(items):
    out = {}
    for _, t in items:
        h = re.search(r"(\d{2})년 (\d{1,2})월 (?:(10|20)일치 )?라면 잠정 수출 데이터\s*\$\s*([\d,]{9,})", t)
        if h: out[(f"20{h[1]}-{int(h[2]):02d}", int(h[3] or 30))] = (f(h[4]) / 1000, None, None)
    return out

def read_yuanta(items):
    """증감률만 있는 글: MoM 먼저, YoY 나중."""
    out = {}
    for day, t in items:
        h = re.search(r"※ (\d{1,2})/1~\d{1,2}/(10|20|28|29|30|31) .*?잠정치", t)
        v = re.search(r"- 라면\s*\n▶ 전체: (?:MoM )?" + PCT + r"\s*, (?:YoY )?" + PCT, t)
        if not h or not v: continue
        y = int(day[:4]) - (1 if int(h[1]) > int(day[5:7]) else 0)
        out[(f"{y}-{int(h[1]):02d}", int(h[2]) if h[2] in ("10", "20") else 30)] = (None, f(v[2]), f(v[1]))
    return out

def read_trass(items):
    """TRASS 전 품목 요약 글: 정수 증감률만. YoY 먼저, MoM 나중."""
    out = {}
    for _, t in items:
        h = re.search(r"\(TRASS-BF\) 잠정 수출 \| (20\d\d)년 (\d{1,2})월 (\d{1,2})일", t)
        v = re.search(r"- 라면: " + PCT + r" Y/Y, " + PCT + r" M/M", t)
        if not h or not v: continue
        y, mo, d = int(h[1]), int(h[2]), int(h[3])
        if d not in (10, 20) and d != calendar.monthrange(y, mo)[1]: continue
        out[(f"{y}-{mo:02d}", d if d in (10, 20) else 30)] = (None, f(v[1]), f(v[2]))
    return out

def read_kmj(items):
    """한투 김명주: 화장품(HS 3304) 월 전체."""
    out = {}
    for _, t in items:
        h = re.search(r"(\d\d)년 (\d{1,2})월 1~(?:28|29|30|31)일 화장품 수출 데이터\(잠정치\)", t)
        v = re.search(r"전체: (?:(\d+)억 ?)?([\d,]+)만달러\(" + PCT + r" MoM\)", t)
        y = re.search(r"전체: [^\n]*만달러\(" + PCT + r" YoY\)", t)
        if h and v and y: out[(f"20{h[1]}-{int(h[2]):02d}", 30)] = ((int(v[1] or 0) * 10000 + f(v[2])) * 10, f(y[1]), f(v[3]))
    return out

def cosmetics(data, now):
    """화장품 월 전체를 더한다(파마리서치 전국 차트용). 못 읽어도 라면은 그대로 간다."""
    fl, done = data["화장품"], []
    try: got = read_kmj(posts("kmj_retailcosmetics", "화장품 수출 데이터(잠정치)"))
    except Exception as e: print("::warning::" + str(e)); return done
    print("한투 화장품 읽은 글", len(got), "최신", max(got) if got else "-")
    for (m, st), (v, yy, mm) in sorted(got.items()):
        if m in fl["30"] or m < max(fl["30"]) or not due(m, st, now.date()): continue
        x, why = check(fl, m, st, v, yy, mm)
        if x: fl["30"][m] = x; done.append(f"화장품 {m} 전체 = {x:,} (한투)")
        else: print(f"::warning::한투 화장품 {m} 버림: {why}")
    return done

ROUGH = "TRASS"
SOURCES = [("간스", "Desperatestudycafe", "라면 잠정 수출 데이터", read_gans),
           ("교보", "kyobofnbcosmetic", "라면 수출", read_kyobo),
           ("유안타", "HJS_YSK", "라면", read_yuanta),
           (ROUGH, "ked_epic_ai", "TRASS-BF 잠정 수출", read_trass)]

def check(fl, m, st, v, yy, mm):
    """금액·YoY·MoM 이 우리가 가진 숫자와 서로 맞는지. (넣을 금액, 까닭)"""
    s = fl[str(st)]
    ly, lm = s.get(add_m(m, -12)), s.get(add_m(m, -1))
    by = ly * (1 + yy / 100) if ly and yy is not None else None
    bm = lm * (1 + mm / 100) if lm and mm is not None else None
    if v is None:                       # 증감률만 있으면 두 길이 맞을 때만
        if by is None or bm is None: return None, "비교할 지난 숫자 없음"
        if abs(by / bm - 1) > .02: return None, f"YoY·MoM 이 서로 안 맞음 {by:,.0f} vs {bm:,.0f}"
        v = by
    elif by is not None and abs(v / by - 1) > .03 and (bm is None or abs(v / bm - 1) > .03):
        return None, f"금액 {v:,.0f} 이 증감률과 안 맞음"
    ref = [s[k] for k in (add_m(m, -i) for i in range(1, 13)) if k in s]
    if ref and not min(ref) * .5 < v < max(ref) * 2: return None, f"평소 범위 밖 {v:,.0f}"
    for lo in (10, 20):                 # 누계는 줄지 않는다
        if lo < st and fl[str(lo)].get(m, 0) > v: return None, f"1~{lo}일보다 작음"
    for hi in (20, 30):
        if hi > st and fl[str(hi)].get(m, 9e18) < v: return None, f"더 긴 기간보다 큼"
    return round(v), ""

def due(m, st, today):
    """그 숫자가 나올 수 있는 날이 됐나 — 달이 다 안 찼는데 '월 전체'로 읽는 실수 막기."""
    end = datetime.date.fromisoformat(f"{m}-{st}") if st < 30 else datetime.date.fromisoformat(add_m(m, 1) + "-01") - datetime.timedelta(1)
    return today > end

def main():
    now = datetime.datetime.now(KST)
    raw = open("flash.json", encoding="utf-8").read(); data = json.loads(raw); fl = data[KEY]
    test = sys.argv[sys.argv.index("--test") + 1] if "--test" in sys.argv else None
    had = {s: fl[s].pop(test, None) for s in ("10", "20", "30")} if test else {}
    rough = set(data.get("어림", []))
    if test: rough = {t for t in rough if not t.startswith(test)}
    got, fails = {}, 0
    for name, ch, q, rd in SOURCES:
        try:
            r = rd(posts(ch, q)); print(name, "읽은 글", len(r), "최신", max(r) if r else "-")
            if not r: fails += 1
            for k, v in r.items(): got.setdefault(k, []).append((name, v))
        except Exception as e:
            fails += 1; print("::warning::" + str(e))
    changes = []
    for (m, st) in sorted(got):
        tag = f"{m}-{st}"
        if tag in rough and any(n != ROUGH for n, _ in got[(m, st)]): pass          # 어림값은 정확한 값이 나오면 바꾼다
        elif m in fl[str(st)] or m < add_m(now.strftime("%Y-%m"), -6): continue     # 이미 있는 값은 안 바꾼다
        if not due(m, st, now.date()): print("아직 안 끝난 기간", m, st); continue
        ok = []
        for name, (v, yy, mm) in got[(m, st)]:
            if tag in rough and name == ROUGH: continue
            x, why = check(fl, m, st, v, yy, mm)
            if x: ok.append((name, x))
            else: print(f"::warning::{name} {m} {st}일 버림: {why}")
        if not ok: continue
        if max(x for _, x in ok) / min(x for _, x in ok) > 1.03:
            print(f"::warning::{m} {st}일 채널끼리 다름, 안 넣음: {ok}"); continue
        if all(n == ROUGH for n, _ in ok): rough.add(tag)
        else: rough.discard(tag)
        fl[str(st)][m] = ok[0][1]
        changes.append(f"{m} {st if st < 30 else '전체'} = {ok[0][1]:,} ({', '.join(n for n, _ in ok)})")
    if not test: changes = cosmetics(data, now) + changes
    # 나왔어야 하는데 아직 없는 것 알림(예전 값으로 계속 간다)
    cur, prev = now.strftime("%Y-%m"), add_m(now.strftime("%Y-%m"), -1)
    for m, st, d in ((prev, 30, 5), (cur, 10, 14), (cur, 20, 24)):
        if now.day >= d and m not in fl[str(st)]: print(f"::warning::{m} {st}일치가 아직 없음 — 예전 값 유지")
    for c in changes: print("새 숫자:", c)
    if changes:
        data["updated"] = now.strftime("%Y-%m-%d")
        data["어림"] = sorted(rough)
        for s in ("10", "20", "30"): fl[s] = dict(sorted(fl[s].items()))
        if test: print("원래 값:", had)
        elif "--check" not in sys.argv:
            hol = data.pop("holidays")
            s = json.dumps(data, ensure_ascii=False, indent=1)
            open("flash.json", "w", encoding="utf-8").write(s[:-2] + ',\n "holidays": ' + json.dumps(hol) + "\n}\n")
        print("FLASH=" + changes[-1])
    else:
        print("새 숫자 없음")
    if fails == len(SOURCES):
        raise SystemExit("채널을 하나도 못 읽음")

if __name__ == "__main__":
    main()
