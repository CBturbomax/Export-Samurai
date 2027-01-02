#!/usr/bin/env python3
"""인바디 수출 트래커 HTML 생성기 — 차트만(표·해설 없음). 2018년부터 월별을 3년씩 줄을 나눠 한 화면에.
사용: python3 build.py [data.json] [out.html] — data.json 월별 값(천 달러)에 새 달만 추가하면 됨."""
import json, sys, html, base64, os, math

src = sys.argv[1] if len(sys.argv) > 1 else "data.json"
out = sys.argv[2] if len(sys.argv) > 2 else "index.html"
D = json.load(open(src, encoding="utf-8"))
esc = lambda s: html.escape(str(s))
def fv(v):  # 두 자리 이상은 소수점 없이, 한 자리만 소수 1자리
    return f"{v:,.0f}" if abs(v) >= 9.95 else f"{v:,.1f}"

CFG = {"name": "인바디", "title": "인바디 수출 트래커",
       "eyebrow1": "HS 901819 / 서울 강남구 신고분 · 2018~2019년은 천안 신고분 합산", "h2_1": "인바디 체성분분석기 수출",
       "eyebrow2": "전국 HS 9018198000 / 인바디 단독 아님",
       "countries": ["미국", "네덜란드", "일본", "중국", "브라질"], "countries_on": ["미국", "네덜란드", "일본"],
       "eyebrow3": "수출데이터 = 관세청 강남구 HS 901819(달러 → 회사 장부 환율로 원화 환산) · 분기",
       "fx_note": "환율 {fx:,.0f}원/$ (회사 장부)",
       "footer": "자료: 관세청 수출입무역통계(지역별 실적 · 품목×국가), 인바디 분기·사업보고서(매출실적)",
       "cat_name": "전국 진단기기", "h2_0": "전국 진단기기 수출 (카테고리 전체)",
       "eyebrow0": "전국 HS 9018198000(기타 전기식 진단기기, 체성분분석기 포함) / 인바디 단독 아님 · 지역 통계(15일경)보다 먼저 나옴(12일경)"}
CFG.update(D.get("cfg", {}))
if "series" in D:   # 소재지 여러 곳 합산 (회사 공통)
    _S = D["series"]
    months = sorted(set().union(*[set(v) for v in _S.values()]))
    M = {k: sum(v.get(k, 0) for v in _S.values()) for k in months}  # 천 달러
else:               # 인바디: 강남 + (2019년까지) 천안
    gn, ca = D["gangnam"], D["cheonan"]
    months = sorted(gn.keys())
    M = {k: gn[k] + (ca.get(k, 0) if k < "2020-01" else 0) for k in months}  # 천 달러
latest = months[-1]
LY, LM = int(latest[:4]), int(latest[5:])
years = list(range(2018, LY + 1))

def prior(m): return f"{int(m[:4])-1}{m[4:]}"
def chg(a, b): return None if a is None or not b else (a / b - 1) * 100
def fmt(v, d=0):
    if v is None: return "—"
    v = round(v, d) + 0.0
    return f"{abs(v):,.{d}f}" if v == 0 else f"{v:,.{d}f}"
def date(m): return f"{m[2:4]}년 {int(m[5:])}월"
def full(m): return f"{m[2:4]}년 {int(m[5:])}월"

yoy = {m: chg(M[m], M.get(prior(m))) for m in months}
# ---------- 다음 달 예상치 (지난 흐름만으로: 단순 추정 5가지의 중간값. 잠정 수출이 있으면 아래 FLASH 가 대신함) ----------
def _next(m): y, mo = int(m[:4]), int(m[5:]); return f"{y + mo // 12}-{mo % 12 + 1:02d}"
def estimate_next():
    import statistics as st
    nm = _next(latest); ny, nmo = int(nm[:4]), int(nm[5:])
    py = f"{ny-1}-{nmo:02d}"
    if py not in M: return None
    past = [y for y in range(years[0], ny) if f"{y}-{nmo:02d}" in M and (nmo == 1 or f"{y}-{nmo-1:02d}" in M)]
    cand = []
    if nmo > 1:
        cur = sum(M.get(f"{ny}-{i:02d}", 0) for i in range(1, nmo))
        prv = sum(M.get(f"{ny-1}-{i:02d}", 0) for i in range(1, nmo))
        rat = [M[f"{y}-{nmo:02d}"] / sum(M[f"{y}-{i:02d}"] for i in range(1, nmo)) for y in past]
        cand.append(cur * st.median(rat))                      # 올해 누적 × 과거 (해당월/누적) 비율
        cand.append(M[py] * cur / prv)                         # 작년 같은 달 × 누적 YoY
        mom = [M[f"{y}-{nmo:02d}"] / M[f"{y}-{nmo-1:02d}"] for y in past if M.get(f"{y}-{nmo-1:02d}")]
        cand.append(M[latest] * st.median(mom))                # 지난달 × 과거 전월비 중간값
    l3 = months[-3:]
    cand.append(M[py] * sum(M[k] for k in l3) / sum(M[prior(k)] for k in l3))   # 작년 같은 달 × 최근 3개월 YoY
    cand.append(sum(M[k] for k in months[-12:]) / 12)          # 최근 12개월 평균
    return nm, round(st.median(cand))
_e = estimate_next()
EST_M, EST_V = (_e if _e else (None, None))
# 1~10일·1~20일·월 전체 잠정 수출(../flash.json)이 있으면 그걸로 다시 계산 — data.json 에 "flash" 가 있는 회사만
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
try:
    import flash_est
    FLASH = flash_est.estimate(D, M, EST_M, EST_V) if EST_M else None
    FLASH_N = flash_est.estimate_nat(D)      # 전국 차트용(전국 확정치가 며칠 먼저 나와 달이 다를 수 있음)
except ImportError:      # build.py 만 따로 떼어 쓸 때
    FLASH = FLASH_N = None
if FLASH: EST_V = FLASH["v"]
EST_SRC = FLASH["src"] + "로 계산" if FLASH else "지난 수출 흐름으로 계산"
NPROV = bool(FLASH_N) and FLASH_N["stage"] == 30
def flash_of(vals_k):
    """이 자료(회사 M / 전국)의 잠정 수출 예상 (달, 값, 설명). 없으면 None."""
    if FLASH and vals_k is M: return EST_M, EST_V, EST_SRC
    if FLASH_N and vals_k is D.get("country_hs10", {}).get("전체"): return FLASH_N["m"], FLASH_N["v"], FLASH_N["src"] + "로 계산"

# ---------- 차트 ----------
UNIT, DIV, WORD = "mil USD", 1000, "수출"   # 본인 엑셀 지표(억원) 그릴 땐 잠깐 바꿈
BLUE, YEL, LB, GRID, MUTED = "#5B9BD5", "#FFCB05", "#6FA8DC", "#2a3542", "#9aa7b4"

def nice_max(v):
    if v <= 0: return 1, 1
    raw = v / 4
    mag = 10 ** math.floor(math.log10(raw))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw)
    return math.ceil(v / step) * step, step

def chunks(ms, size):
    """연도 경계 기준으로 size개월씩 줄 나누기"""
    out, cur = [], []
    for m in ms:
        cur.append(m)
        if len(cur) == size: out.append(cur); cur = []
    if cur: out.append(cur)
    return out

TAG = EST_TAG = ("E", " 예상", "E")          # 차트 꼬리표: 날짜 뒤, 설명 말, 폰 월 숫자 뒤
PROV_TAG = (" 잠정", " 잠정", "")            # 전국 한 달이 다 찬 잠정치 — 예상이 아니므로 E 를 안 붙인다
def nat_block(fn, *a, prov=False, **k):
    global TAG
    TAG = PROV_TAG if prov else EST_TAG
    try: return fn(*a, **k)
    finally: TAG = EST_TAG

def bars_svg(ms, vals, top, *, W, n_slots, fs, cls, est_m=None, h=230):
    """ms: 이 줄의 월들, vals: dict m->값(만 달러), top: 전체 공통 y최대"""
    L, R, T, B = (52, 10, 28, 46) if cls == "pc" else (34, 6, 24, 40)
    pw, ph = W - L - R, h
    H = T + ph + B
    slot = pw / n_slots
    bw = min(slot * .68, 34)
    hi, step = nice_max(top)
    y = lambda v: T + ph - ph * v / hi
    o = [f'<svg class="{cls}" viewBox="0 0 {W} {H}" width="100%" role="img">']
    t = 0
    while t <= hi + 1e-9:
        o.append(f'<line x1="{L}" x2="{W-R}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID}"/><text x="{L-6}" y="{y(t)+4:.1f}" text-anchor="end" font-size="{fs*.85:.1f}" fill="{MUTED}">{t:g}</text>')
        t += step
    for i, m in enumerate(ms):
        cx = L + slot * (i + .5)
        v = vals.get(m)
        est = m == est_m
        if v is not None:
            tip = f"{full(m)}{TAG[1] if est else ''} · {fv(v)} {UNIT}"
            if est:
                o.append(f'<rect x="{cx-bw/2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(v)):.1f}" fill="{YEL}" fill-opacity=".18" stroke="{YEL}" stroke-width="2" stroke-dasharray="5 3" data-k="{m}" data-tip="{esc(tip)}"><title>{esc(tip)}</title></rect>')
            else:
                o.append(f'<rect class="bar" x="{cx-bw/2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(v)):.1f}" fill="{YEL if m == latest else BLUE}" data-k="{m}" data-tip="{esc(tip)}"><title>{esc(tip)}</title></rect>')
            o.append(f'<text x="{cx:.1f}" y="{y(v)-6:.1f}" text-anchor="middle" font-size="{fs}" font-weight="700" fill="{YEL if (est or m == latest) else "#fff"}">{fv(v)}</text>')
        mo = int(m[5:])
        o.append(f'<text x="{cx:.1f}" y="{T+ph+fs*1.25:.1f}" text-anchor="middle" font-size="{fs*.9:.1f}" fill="{YEL if est or m == latest else MUTED}" font-weight="{800 if est or m == latest else 400}">{mo}{TAG[2] if est else ""}</text>')
        if mo in (4, 7, 10) and i: o.append(qline(L + slot * i, T, T + ph))
        if mo == 1 or i == 0:
            x0 = L + slot * i
            if i: o.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="{T}" y2="{H-4}" stroke="#46525f"/>')
            o.append(f'<text x="{x0+4:.1f}" y="{H-8}" font-size="{fs}" font-weight="800" fill="#fff">{m[:4]}</text>')
    return "".join(o) + "</svg>"

def ylabs(pts, y, fs, lo, bottom):
    """폰 전년비 숫자 자리: 서로도, 아래 날짜와도 안 겹치게 위아래로 엇갈림. pts=[(x, 값)]"""
    put, out = [], []
    for j, (x, v) in enumerate(pts):
        w = (len(fmt(v)) + 1.3) * fs * .6
        nb = [pts[k][1] for k in (j - 1, j + 1) if 0 <= k < len(pts)]
        up = [y(v) - 8 - fs * k for k in range(4)]; dn = [y(v) + fs + 5 + fs * k for k in range(3)]
        c = [dn[0]] + up + dn[1:] if v >= lo and nb and v < min(nb) else up[:1] + dn[:1] + up[1:] + dn[1:]
        c = [q for q in c if fs * .8 <= q <= bottom] or up[:1]
        q = next((q for q in c if all(abs(a - x) >= (b + w) / 2 or abs(z - q) >= fs * .92 for a, z, b in put)), c[0])
        put.append((x, q, w)); out.append(q)
    return out

def yoy_svg(ms, vals, *, W, n_slots, fs, cls, est_m=None, lo=-100, hi=200, h=200):
    L, R, T, B = (52, 10, 22, 46) if cls == "pc" else (34, 6, 20, 40)
    pw, ph = W - L - R, h
    H = T + ph + B
    slot = pw / n_slots
    clamp = lambda v: max(lo, min(hi, v))
    y = lambda v: T + ph - ph * (clamp(v) - lo) / (hi - lo)
    o = [f'<svg class="{cls}" viewBox="0 0 {W} {H}" width="100%" role="img">']
    _st = (20 if hi - lo <= 160 else 40) * (1 if cls == "pc" else 2)
    for t in [t for t in range(lo, hi + 1, 20) if t % _st == 0]:
        o.append(f'<line x1="{L}" x2="{W-R}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{"#5f6b77" if t == 0 else GRID}"/><text x="{L-6}" y="{y(t)+4:.1f}" text-anchor="end" font-size="{fs*.85:.1f}" fill="{MUTED}">{t}%</text>')
    pts = [(L + slot * (i + .5), m, vals.get(m)) for i, m in enumerate(ms)]
    seg = [(x, y(v)) for x, m, v in pts if v is not None and m != est_m]
    if seg:
        o.append(f'<polyline fill="none" stroke="{LB}" stroke-width="2.6" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in seg)}"/>')
    real = [(x, m, v) for x, m, v in pts if v is not None]
    if est_m and len(real) > 1 and real[-1][1] == est_m:
        (x1, _, v1), (x2, _, v2) = real[-2], real[-1]
        o.append(f'<line x1="{x1:.1f}" y1="{y(v1):.1f}" x2="{x2:.1f}" y2="{y(v2):.1f}" stroke="{YEL}" stroke-width="2.2" stroke-dasharray="5 3"/>')
    yl = ylabs([(x, v) for x, m, v in real], y, fs * .92, lo, T + ph - 1)
    for j, (x, m, v) in enumerate(real):
        est, last = m == est_m, m == latest
        col = YEL if est or last else '#ED7D31' if v < 0 else LB
        tip = f"{full(m)}{TAG[1] if est else ''} · {fmt(v)}%"
        o.append(f'<circle cx="{x:.1f}" cy="{y(v):.1f}" r="{5 if est or last else 3.6}" fill="{"#161d25" if est else col}" stroke="{YEL if est else "#fff" if v != clamp(v) else "none"}" stroke-width="2" data-k="{m}" data-y="{fmt(v)}%" data-tip="{esc(tip)}"><title>{esc(tip)}</title></circle>')
        o.append(f'<text x="{x:.1f}" class="pl" y="{yl[j]:.1f}" text-anchor="middle" font-size="{fs*.92:.1f}" font-weight="700" fill="{col}">{fmt(v)}%</text>')
    for i, m in enumerate(ms):
        cx = L + slot * (i + .5); mo = int(m[5:]); est = m == est_m
        o.append(f'<text x="{cx:.1f}" y="{T+ph+fs*1.25:.1f}" text-anchor="middle" font-size="{fs*.9:.1f}" fill="{YEL if est or m == latest else MUTED}" font-weight="{800 if est or m == latest else 400}">{mo}{TAG[2] if est else ""}</text>')
        if mo in (4, 7, 10) and i: o.append(qline(L + slot * i, T, T + ph))
        if mo == 1 or i == 0:
            x0 = L + slot * i
            if i: o.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="{T}" y2="{H-4}" stroke="#46525f"/>')
            o.append(f'<text x="{x0+4:.1f}" y="{H-8}" font-size="{fs}" font-weight="800" fill="#fff">{m[:4]}</text>')
    return "".join(o) + "</svg>"

SRC = "자료: 관세청"
YNOTE = "▲▼ = 그래프 밖 값(80% 초과, -20% 미만), 숫자는 실제 값"
def card(title, unit, badge, inner, note="", attr="", legend=""):
    """어두운 카드 안에는 제목·차트·자료만. 범례와 설명은 카드 밖 아래로 (사용자 지정 2026-12-22)."""
    n = f'<div class="cnote">{esc(note)}</div>' if note else ""
    src_ = f'<div class="csrc">{esc(SRC)}</div>' if SRC else ""
    return f'<div class="cwrap"><div class="ccard"{attr}><div class="ctitle"><b>{esc(title)}</b><span class="cunit">{esc(unit)}</span></div>{inner}{src_}</div>{legend}{n}</div>'

def bc_attr(keys, x, full_, yr, v, y, est):
    """PC 막대·전년비 차트에 넘길 자료(그리는 건 LJS 의 BC)"""
    r = lambda a, d: None if a is None else round(a, d)
    return f' data-bc="{esc(json.dumps({"k": keys, "x": x, "full": full_, "yr": yr, "v": [r(a, 3) for a in v], "y": [r(a, 1) for a in y], "est": est, "w": TAG[1], "unit": UNIT}, ensure_ascii=False))}"'

QCOL = "#5a6673"
def qline(x, y1, y2):
    return f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y1:.1f}" y2="{y2:.1f}" stroke="{QCOL}" stroke-width="1" stroke-dasharray="3 4"/>'
QEND = ("03", "06", "09", "12")

def yrange(vals):
    """YoY 축은 모든 차트 -20% ~ +80% 고정(사용자 원칙). 밖은 끝에 표시."""
    return -20, 80, 20

def series_block(name, vals_k, yoys, est_m=None, est_v=None, est_y=None):
    """vals_k: dict m->천 달러. PC: 2018~최신 한 줄로 쭉, 폰: 1년씩 줄."""
    ms = [m for m in months if m >= "2019-01"] + ([est_m] if est_m else [])
    v = {m: vals_k[m] / DIV for m in months if m in vals_k}
    yv = {m: yoys.get(m) for m in months}
    if est_m: v[est_m] = est_v / DIV; yv[est_m] = est_y
    top = max(v.values())
    by_year = {}
    for m in ms: by_year.setdefault(m[:4], []).append(m)
    yrs = sorted(by_year)
    bars_m = "".join(f'<div class="row rm">{bars_svg(by_year[y], v, top, W=360, n_slots=12, fs=14, cls="m", est_m=est_m, h=125)}</div>' for y in yrs)
    yoy_ms = [m for m in ms if m >= "2019-01"]
    ylo, yhi, _ = yrange([yv.get(m) for m in ms if m >= "2019-01"])
    yoy_m = "".join(f'<div class="row rm">{yoy_svg(by_year[y], yv, W=360, n_slots=12, fs=13.5, cls="m", est_m=est_m, lo=ylo, hi=yhi, h=120)}</div>' for y in yrs if any(yv.get(m) is not None for m in by_year[y]))
    sub = f'<div class="subt"><b>{esc(name)} {WORD + " " if WORD == "수출" else ""}성장률</b><span>(YoY)</span></div>'
    attr = bc_attr(ms, [date(m) + (TAG[0] if m == est_m else "") for m in ms], [full(m) for m in ms], [m[:4] if m[5:] == "01" else "" for m in ms], [v.get(m) for m in ms], [yv.get(m) for m in ms], est_m)
    en = f" · 점선 = {date(est_m)} {TAG[1].strip()}({(flash_of(vals_k) or (0, 0, EST_SRC))[2]}, 회사 공식 수치 아님)" if est_m else ""
    return card(f"{name} 월별 {WORD}액" if WORD == "수출" else f"{name} 월별 금액", f"(단위: {UNIT})", "",
                '<div class="rpc bc" data-k="v"></div>' + bars_m + sub + '<div class="rpc bc" data-k="y"></div>' + yoy_m, YNOTE + en, attr)


# ---------- 분기별 (달력 분기, 3개월 다 찬 분기만) ----------
def quarters_of(vals_k):
    qs = {}
    for m in months:
        y, mo = int(m[:4]), int(m[5:])
        qs.setdefault((y, (mo - 1) // 3 + 1), []).append(vals_k.get(m, 0))
    return {k: sum(v) for k, v in qs.items() if len(v) == 3}


def estimate_quarter(vals_k):
    """진행 중 분기(1~2개월만 나온 분기) 예상: 계절성 고려 4가지 방법의 중간값(천 달러)."""
    import statistics as st
    y, mo = int(latest[:4]), int(latest[5:])
    q = (mo - 1) // 3 + 1; first = (q - 1) * 3 + 1
    have = [f"{y}-{m:02d}" for m in range(first, mo + 1)]
    rest = [f"{y}-{m:02d}" for m in range(mo + 1, first + 3)]
    if not rest: return None                                    # 분기 다 참
    act = sum(vals_k.get(m, 0) for m in have)
    py = lambda m: f"{int(m[:4])-1}{m[4:]}"
    lyq = sum(vals_k.get(py(m), 0) for m in have + rest)
    lyhave = sum(vals_k.get(py(m), 0) for m in have)
    if not lyq or not lyhave: return None
    shares = []
    for yy in range(years[0], y):
        tot = sum(vals_k.get(f"{yy}-{m:02d}", 0) for m in range(first, first + 3))
        part = sum(vals_k.get(f"{yy}-{m:02d}", 0) for m in range(first, mo + 1))
        if tot: shares.append(part / tot)
    l3 = months[-3:]
    g3 = sum(vals_k.get(m, 0) for m in l3) / max(1, sum(vals_k.get(py(m), 0) for m in l3))
    ytd_c = sum(vals_k.get(f"{y}-{m:02d}", 0) for m in range(1, mo + 1))
    ytd_p = sum(vals_k.get(f"{y-1}-{m:02d}", 0) for m in range(1, mo + 1))
    gy = ytd_c / ytd_p if ytd_p else 1
    cand = [
        act / st.median(shares) if shares else None,           # 나온 달 ÷ 예년 그 달들이 분기에서 차지한 비중
        lyq * act / lyhave,                                     # 작년 같은 분기 × 나온 달 YoY
        lyq * g3,                                               # 작년 같은 분기 × 최근 3개월 YoY
        act + sum(vals_k.get(py(m), 0) for m in rest) * gy,     # 나온 달 + 남은 달(작년 같은 달 × 누적 YoY)
    ]
    fe = flash_of(vals_k)
    if fe and fe[0] == rest[0]:                                 # 잠정 수출로 본 예상: 나온 달 + 이번 달 예상 + 남은 달(작년 × 최근 3개월 YoY)
        l2 = months[-2:]
        g = (sum(vals_k.get(m, 0) for m in l2) + fe[1]) / (sum(vals_k.get(py(m), 0) for m in l2) + vals_k.get(py(fe[0]), 0))
        return (y, q), round(act + fe[1] + sum(vals_k.get(py(m), 0) for m in rest[1:]) * g), len(have), lyq
    if vals_k is M and rest == [EST_M]:                         # 한 달만 남았으면 월별 화면의 예상과 똑같이: 나온 두 달 + 이번 달 예상
        return (y, q), round(act + EST_V), len(have), lyq
    if vals_k is M and EST_M in rest:                           # 다음 달 예상치가 있으면 그것도 반영
        cand.append(act + EST_V + sum(vals_k.get(py(m), 0) for m in rest if m != EST_M) * gy)
    cand = [c for c in cand if c]
    return (y, q), round(st.median(cand)), len(have), lyq

def qlabel(k): return f"{k[1]}Q{str(k[0])[2:]}"

def qchart(keys, vals, kind, W, fs, cls, h, top=None, est_k=None, est_note=""):
    """kind='bar'(백만 달러) | 'yoy'(%). 값 라벨 가로, 분기 라벨 세로, 연도 구분선, 마우스 올리면 노랑."""
    L, R, T, B = (52, 8, 44, 60) if cls == "pc" else (34, 6, 36, 46)
    n = len(keys); pw = W - L - R; slot = pw / n; bw = min(slot * .7, 30)
    H = T + h + B
    if kind == "bar":
        hi, step = nice_max(top or max(vals[k] for k in keys)); lo = 0
        ticks = []; t = 0
        while t <= hi + 1e-9: ticks.append(t); t += step
    else:
        lo, hi, st_ = yrange([vals[k] for k in keys])
        ticks = [t for t in range(lo, hi + 1, 20) if t % (st_ * (1 if cls == "pc" else 2)) == 0]
    clamp = lambda v: max(lo, min(hi, v))
    y = lambda v: T + h - h * (clamp(v) - lo) / (hi - lo)
    o = [f'<svg class="{cls}" viewBox="0 0 {W} {H}" width="100%" role="img">']
    for t in ticks:
        lab = f"{t:g}" if kind == "bar" else f"{t}%"
        o.append(f'<line x1="{L}" x2="{W-R}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{"#5f6b77" if (kind != "bar" and t == 0) else GRID}"/><text x="{L-6}" y="{y(t)+4:.1f}" text-anchor="end" font-size="{fs*.85:.1f}" fill="{MUTED}">{lab}</text>')
    for i, k in enumerate(keys):
        x0 = L + slot * i
        if k[1] == 1 or i == 0:
            if i: o.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="{T-26}" y2="{H-2}" stroke="#46525f"/>')
            o.append(f'<text x="{x0+4:.1f}" y="{T-23}" font-size="{fs*1.05:.1f}" font-weight="800" fill="#9aa7b4">{k[0]}</text>')
    pts = [(L + slot * (i + .5), k, vals.get(k)) for i, k in enumerate(keys)]
    if kind == "yoy":
        seg = [(x, y(v)) for x, k, v in pts if v is not None and k != est_k]
        o.append(f'<polyline fill="none" stroke="{LB}" stroke-width="2.6" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in seg)}"/>')
        if est_k and len(pts) > 1 and pts[-1][1] == est_k and pts[-2][2] is not None and pts[-1][2] is not None:
            o.append(f'<line x1="{pts[-2][0]:.1f}" y1="{y(pts[-2][2]):.1f}" x2="{pts[-1][0]:.1f}" y2="{y(pts[-1][2]):.1f}" stroke="{YEL}" stroke-width="2.2" stroke-dasharray="5 3"/>')
    if kind == "yoy": yl = dict(zip([k for _, k, v in pts if v is not None], ylabs([(x, v) for x, _, v in pts if v is not None], y, fs * .95, lo, T + h - 1)))
    for j, (x, k, v) in enumerate(pts):
        est = k == est_k
        inner = ""
        if v is not None:
            if kind == "bar":
                tip = f"{k[0]}년 {k[1]}분기{TAG[1] if est else ''} · {fv(v)} {UNIT}{(' (' + est_note + ')') if est else ''}"
                inner = ((f'<rect x="{x-bw/2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(v)):.1f}" fill="{YEL}" fill-opacity=".18" stroke="{YEL}" stroke-width="2" stroke-dasharray="5 3"/>' if est
                          else f'<rect class="b" x="{x-bw/2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(v)):.1f}" fill="{BLUE}"/>')
                         + f'<text class="v" x="{x:.1f}" y="{y(v)-6:.1f}" text-anchor="middle" font-size="{fs}" font-weight="700" fill="{YEL if est else "#fff"}">{fv(v)}</text>')
            else:
                tip = f"{k[0]}년 {k[1]}분기{TAG[1] if est else ''} · {fmt(v)}%"
                out = v != clamp(v)
                inner = (f'<circle class="d" cx="{x:.1f}" cy="{y(v):.1f}" r="{5 if est else 4}" fill="{"#161d25" if est else LB}" stroke="{YEL if est else "#fff" if out else "none"}" stroke-width="2"/>'
                         f'<text class="v pl" x="{x:.1f}" y="{yl[k]:.1f}" text-anchor="middle" font-size="{fs*.95:.1f}" font-weight="700" fill="{YEL if est else "#ED7D31" if v < 0 else LB}">{fmt(v)}%</text>')
        else:
            tip = f"{k[0]}년 {k[1]}분기 · —"
        o.append(f'<g class="slot" data-k="{qlabel(k)}"{f' data-y="{fmt(v)}%"' if kind != "bar" and v is not None else ''} data-tip="{esc(tip)}"><rect x="{x-slot/2:.1f}" y="{T-30}" width="{slot:.1f}" height="{h+30+B}" fill="transparent"/>{inner}'
                 f'<text class="x" transform="translate({x+fs*.32:.1f},{T+h+6}) rotate(-90)" text-anchor="end" font-size="{fs*.9:.1f}" fill="{YEL if est else MUTED}" font-weight="{800 if est else 400}">{qlabel(k)}{TAG[0] if est else ""}</text></g>')
    return "".join(o) + "</svg>"

def quarter_block(name, vals_k, with_est=False):
    q = quarters_of(vals_k)
    keys = sorted(q)
    qv = {k: q[k] / DIV for k in keys}                       # 백만 달러
    qy = {k: chg(q[k], q.get((k[0] - 1, k[1]))) for k in keys}
    ek, note = None, ""
    if with_est:
        e = estimate_quarter(vals_k)
        if e:
            ek, ev, nh, lyq = e
            keys = keys + [ek]; qv[ek] = ev / DIV; qy[ek] = chg(ev, lyq)
            fm = (ek[1] - 1) * 3 + 1
            note = f"{'·'.join(str(m) for m in range(fm, fm + nh))}월 실적 + {'·'.join(str(m) for m in range(fm + nh, fm + 3))}월 예상"
            fe = flash_of(vals_k)
            if fe: note = note.split(" + ")[0] + f" + {fe[2]}" if nh == 2 else note + f", {fe[2]}"
    ykeys = [k for k in keys if qy[k] is not None]
    keys = [k for k in keys if k[0] >= 2019]
    rows = [keys[i:i + 12] for i in range(0, len(keys), 12)]
    yrows = [ykeys[i:i + 12] for i in range(0, len(ykeys), 12)]
    top = max(qv[k] for k in keys)
    bars = ('<div class="rpc bc" data-k="v"></div>'
            + "".join(f'<div class="row rm">{qchart(r, qv, "bar", 360, 12.5, "m", 125, top, ek, note)}</div>' for r in rows))
    yoys = ('<div class="rpc bc" data-k="y"></div>'
            + "".join(f'<div class="row rm">{qchart(r, qy, "yoy", 360, 12.5, "m", 120, None, ek, note)}</div>' for r in yrows))
    en = f" · 점선 = {qlabel(ek)}{TAG[1]}({note}, 회사 공식 수치 아님)" if ek else ""
    sub = f'<div class="subt"><b>{esc(name)} 분기 {WORD + " " if WORD == "수출" else ""}성장률</b><span>(YoY)</span></div>'
    return card(f"{name} 분기 {WORD}액" if WORD == "수출" else f"{name} 분기 금액", f"(단위: {UNIT})", "", bars + sub + yoys, YNOTE + en,
                bc_attr([qlabel(k) for k in keys], [qlabel(k) + (TAG[0] if k == ek else "") for k in keys], [f"{k[0]}년 {k[1]}분기" for k in keys], [str(k[0]) if k[1] == 1 else "" for k in keys], [qv.get(k) for k in keys], [qy.get(k) for k in keys], qlabel(ek) if ek else None))

# ---------- 패널 U: 본인 엑셀 지표(억원, 사용자 제공) — 있을 때만 ----------
pU = ""
UM = D.get("user_m")
if UM:
    _RM2, _RL2, _RY2 = months, latest, years
    _all = sorted(set().union(*[set(v) for v in UM.values()]))
    months = _all; latest = months[-1]; years = list(range(int(months[0][:4]), int(latest[:4]) + 1))
    USER_LATEST = latest
    UNIT, DIV, WORD = "억원", 1, "금액"
    SRC = ""
    blocks = ""
    for nm in UM:
        vk = UM[nm]
        yy = {m: chg(vk.get(m), vk.get(prior(m))) for m in months}
        blocks += f'<div class="vm">{series_block(nm, vk, yy)}</div><div class="vq">{quarter_block(nm, vk, with_est=True)}</div>'
    UNIT, DIV, WORD = "mil USD", 1000, "수출"
    SRC = "자료: 관세청"
    months, latest, years = _RM2, _RL2, _RY2
    UQ = D.get("user_q", [])
    cmp_html = ""
    for blk in UQ:
        labs = blk["lab"]
        def _ql(l):
            y, q = l[:4], l[5]
            return f"{q}Q{y[2:]}" + ("E" if "예상" in l else "")
        names = [s_["n"] for s_ in blk["s"]]
        ser = {s_["n"]: s_["v"] for s_ in blk["s"]}
        yo = {n: [None if i < 4 or not ser[n][i - 4] or ser[n][i] is None else round((ser[n][i] / ser[n][i - 4] - 1) * 100) for i in range(len(labs))] for n in names}
        q = {"x": [_ql(l) for l in labs], "yr": [l[:4] if l[5] == "1" else "" for l in labs],
             "full": [f"{l[:4]}년 {l[5]}분기" + (" 예상" if "예상" in l else "") for l in labs],
             "unit": "억 원", "div": 1, "dg": 0, "cap": [-20, 80], "s": ser, "y": yo}
        CDu = {"q": q, "m": q, "names": names, "col": {s_["n"]: s_["c"] for s_ in blk["s"]}, "off": []}
        lg = '<div class="lg out">' + "".join(f'<button class="lgi" data-n="{esc(n)}"><i style="background:{CDu["col"][n]}"></i>{esc(n)}</button>' for n in names) + "</div>"
        cmp_html += (f'<div class="cwrap" data-lc="{esc(json.dumps(CDu, ensure_ascii=False))}"><div class="ccard"><div class="ctitle"><b>{esc(blk["title"])}</b><span class="cunit">(단위: 억 원, 분기)</span></div>'
                     f'<div class="lc" data-k="val"></div><div class="subt"><b>분기 YoY</b><span>(%)</span></div><div class="lc" data-k="yoy"></div></div>{lg}'
                     f'<div class="cnote">{esc(blk.get("note", ""))}</div></div>')
    est = D.get("user_est")
    est_html = ""
    if est:
        est_html = ('<div class="ccard"><div class="ctitle"><b>' + esc(est["title"]) + '</b><span class="cunit">(단위: 억 원)</span></div><div class="tw"><table class="et"><tr>'
                    + "".join(f"<th>{esc(h)}</th>" for h in est["head"]) + "</tr>"
                    + "".join("<tr>" + "".join(f"<td>{esc(c)}</td>" for c in r) + "</tr>" for r in est["rows"]) + "</table></div></div>")
    pU = f'''<section class="panel" id="sec-user"><div class="eyebrow">{esc(D.get("user_eyebrow", "본인 엑셀 지표"))}</div><h2>{esc(D.get("user_h2", "월별 지표"))}</h2>
{blocks}
<div class="subh">회사 실제 매출 vs 트래킹 데이터</div>{cmp_html}{est_html}
</section>'''

# ---------- 패널 1: 인바디 ----------
p1 = f'''<section class="panel"><div class="eyebrow">{esc(CFG["eyebrow1"])}</div><h2>{esc(CFG["h2_1"])}</h2>
<div class="vm">{series_block(CFG["name"], M, yoy, EST_M, EST_V, chg(EST_V, M.get(prior(EST_M))) if EST_M else None)}</div>
<div class="vq">{quarter_block(CFG["name"], M, with_est=True)}</div>
</section>'''

# ---------- 패널 0: 카테고리 전체(전국) — 지역보다 며칠 먼저 나옴 ----------
_RM, _RL, _RY = months, latest, years
CAT = D["country_hs10"]["전체"]
months = sorted(CAT); latest = months[-1]; years = list(range(2018, int(latest[:4]) + 1))
CAT_LATEST = latest
cat_yoy = {m: chg(CAT[m], CAT.get(prior(m))) for m in months}
p0 = f'''<section class="panel" id="sec-cat"><div class="eyebrow">{esc(CFG["eyebrow0"])}</div><h2>{esc(CFG["h2_0"])}</h2>
<div class="vm">{nat_block(series_block, CFG["cat_name"], CAT, cat_yoy, prov=NPROV, *((FLASH_N["m"], FLASH_N["v"], chg(FLASH_N["v"], CAT.get(prior(FLASH_N["m"])))) if FLASH_N else ()))}</div>
<div class="vq">{nat_block(quarter_block, CFG["cat_name"], CAT, with_est=True, prov=NPROV and FLASH_N["m"][5:] in QEND)}</div>
</section>'''

# ---------- 패널 2: 국가별 — 전 국가 한 차트 꺾은선(범례 눌러 켜고 끄기) ----------
CH = D["country_hs10"]
CORDER = [c for c in CFG["countries"] if c in CH]
CCOL = {"미국": "#FFCB05", "네덜란드": "#5B9BD5", "일본": "#ED7D31", "중국": "#E15759", "브라질": "#59A14F",
        "인도": "#B07AA1", "필리핀": "#59A14F", "베트남": "#59A14F", "영국": "#B07AA1", "독일": "#9C755F", "멕시코": "#76B7B2", "호주": "#FF9DA7", "홍콩": "#F28E2B", "러시아 연방": "#9C755F", "기타": "#A0AAB4"}
cser = {c: [CH[c].get(m, 0) for m in months] for c in CORDER}
cser["기타"] = [CH["전체"].get(m, 0) - sum(cser[c][i] for c in CORDER) for i, m in enumerate(months)]
NAMES = CORDER + ["기타"]
_pal = ["#4DD0E1", "#C792EA", "#F06292", "#8CD17D", "#FABFD2"]
for _n in NAMES:
    if _n not in CCOL: CCOL[_n] = _pal.pop(0) if _pal else "#A0AAB4"
_used = [CCOL[n] for n in CORDER]
for _i, _n in enumerate(CORDER):   # 같은 색 겹치면 바꿈
    if _used.count(CCOL[_n]) > 1 and _used.index(CCOL[_n]) != _i: CCOL = dict(CCOL, **{_n: ["#4DD0E1", "#C792EA", "#F06292", "#8CD17D"][_i % 4]}); _used[_i] = CCOL[_n]
def _yoy_list(vals, lag):
    return [None if i < lag or not vals[i - lag] else round((vals[i] / vals[i - lag] - 1) * 100, 1) for i in range(len(vals))]
qkeys = sorted(quarters_of({m: 0 for m in months}))
def _q(vals):
    d = {m: v for m, v in zip(months, vals)}
    q = quarters_of(d); return [q[k] for k in qkeys]
CDATA = {
    "m": {"x": [date(m) for m in months], "yr": [m[:4] if m[5:] == "01" else "" for m in months],
          "full": [full(m) for m in months], "unit": "mil USD", "div": 1000, "dg": 1,
          "s": {n: cser[n] for n in NAMES}, "y": {n: _yoy_list(cser[n], 12) for n in NAMES}, "cap": [-100, 300]},
    "q": {"x": [qlabel(k) for k in qkeys], "yr": [str(k[0]) if k[1] == 1 else "" for k in qkeys],
          "full": [f"{k[0]}년 {k[1]}분기" for k in qkeys], "unit": "mil USD", "div": 1000, "dg": 1,
          "s": {n: _q(cser[n]) for n in NAMES}, "y": {n: _yoy_list(_q(cser[n]), 4) for n in NAMES}, "cap": [-100, 200]},
    "names": NAMES, "col": CCOL, "off": [n for n in NAMES if n not in CFG["countries_on"]],
}
RH = D.get("region_hs")
RNAMES = ["아시아", "미주", "유럽", "중동", "기타"]
RCOL = {"아시아": "#E15759", "미주": "#FFCB05", "유럽": "#5B9BD5", "중동": "#B07AA1", "기타": "#A0AAB4"}
RDATA = None
if RH:
    rser = {r: [RH[r].get(m) for m in months] for r in RNAMES if r != "기타"}   # 권역 값이 아직 없는 달 = 빈칸
    rser["기타"] = [None if any(rser[r][i] is None for r in RNAMES[:4]) else CH["전체"].get(m, 0) - sum(rser[r][i] for r in RNAMES[:4]) for i, m in enumerate(months)]
    def _qn(vals):
        q = {}
        for m, v in zip(months, vals): q.setdefault((int(m[:4]), (int(m[5:]) - 1) // 3 + 1), []).append(v)
        return [None if k not in q or len(q[k]) < 3 or None in q[k] else sum(q[k]) for k in qkeys]
    def _yn(vals, lag):
        return [None if i < lag or vals[i] is None or not vals[i - lag] else round((vals[i] / vals[i - lag] - 1) * 100, 1) for i in range(len(vals))]
    RDATA = {"m": dict(CDATA["m"], s={r: rser[r] for r in RNAMES}, y={r: _yn(rser[r], 12) for r in RNAMES}),
             "q": dict(CDATA["q"], s={r: _qn(rser[r]) for r in RNAMES}, y={r: _yn(_qn(rser[r]), 4) for r in RNAMES}),
             "names": RNAMES, "col": RCOL, "off": []}
rlegend = '<div class="lg out">' + "".join(f'<button class="lgi" data-n="{n}"><i style="background:{RCOL[n]}"></i>{n}</button>' for n in RNAMES) + '<button class="lgall">전체</button></div>'
legend_html = '<div class="lg out">' + "".join(f'<button class="lgi" data-n="{esc(n)}"><i style="background:{CCOL[n]}"></i>{esc(n)}</button>' for n in NAMES) + '<button class="lgall">전체</button></div>'
p2 = f'''<section class="panel" id="sec-country"><div class="eyebrow">{esc(CFG["eyebrow2"].replace(" · 범례를 누르면 켜고 끔", ""))}</div><h2>{"권역·국가별 수출" if RDATA else "국가별 수출"}</h2>
<div class="vbar">{'<div class="vtog gtog"><button class="on" data-g="r">권역별</button><button data-g="c">국가별</button></div>' if RDATA else ''}<div class="vtog ctog"><button class="on" data-v="q">분기별</button><button data-v="m">월별</button></div></div>
{f'''<div id="cg-r"><div class="ccard"><div class="ctitle"><b>권역별 수출액</b><span class="cunit">(단위: mil USD)</span></div><div class="lc" data-k="val"></div>
<div class="subt"><b>권역별 수출 성장률</b><span>(YoY)</span></div><div class="lc" data-k="yoy"></div><div class="csrc">자료: 관세청</div></div>{rlegend}<div class="cnote">권역 = 미주(북·중남미) · 유럽(러시아 포함) · 아시아(중앙·남아시아 포함) · 중동(튀르키예 포함) · 기타(오세아니아·아프리카) · {YNOTE}</div></div>''' if RDATA else ''}
<div id="cg-c"{' style="display:none"' if RDATA else ''}><div class="ccard"><div class="ctitle"><b>국가별 수출액</b><span class="cunit">(단위: mil USD)</span></div><div class="lc" data-k="val"></div>
<div class="subt"><b>국가별 수출 성장률</b><span>(YoY)</span></div><div class="lc" data-k="yoy"></div><div class="csrc">자료: 관세청</div></div>{legend_html}<div class="cnote">{YNOTE} · 국가별은 한 번에 크게 선적하는 달이 많아 들쭉날쭉</div></div>
</section>'''

months, latest, years = _RM, _RL, _RY   # 이후는 회사 지역 기준

# ---------- 패널 3: 관세청 수출 vs 인바디 수출 매출 (억 원, 분기) ----------
# 사업보고서 '매출실적' 표 수출 합계(연결 기준, 누적) — 천원, 달러
REV_CUM = D.get("rev_cum", {})
rev_q = {}
for y in range(2020, LY + 1):
    prev = (0, 0)
    for qn in (1, 2, 3, 4):
        c = REV_CUM.get(f"{y}Q{qn}")
        if not c: break
        rev_q[(y, qn)] = (c[0] - prev[0], (c[1] or 0) - (prev[1] or 0)); prev = c
cq = quarters_of(M)
cmp_keys = [k for k in sorted(cq) if k in rev_q]
FXQ = {tuple(map(int, k.split("Q"))): v for k, v in D.get("fx_q", {}).items()}
if FXQ: cmp_keys = [k for k in cmp_keys if k in FXQ]
fx = {k: FXQ[k] if k in FXQ else rev_q[k][0] * 1000 / rev_q[k][1] for k in cmp_keys}   # 원/달러(분기 환율 or 회사 장부 환율)
eok = lambda krw: krw / 1e8
cust = {k: eok(cq[k] * 1000 * fx[k]) for k in cmp_keys}
cons = {k: eok(rev_q[k][0] * 1000) for k in cmp_keys}
ofs = {tuple(map(int, k.split("Q"))): v for k, v in D.get("ofs_export_eok", {}).items()}
ek = None
eq = estimate_quarter(M)
if eq and cmp_keys:
    ek, ev = eq[0], eq[1]
    cust[ek] = eok(ev * 1000 * fx[cmp_keys[-1]])
    import statistics as _st
    last4 = cmp_keys[-4:]
    r_cons = _st.median(cust[k] / cons[k] for k in last4)          # 최근 4개 분기 '관세청 ÷ 매출' 비율 중간값
    cons[ek] = cust[ek] / r_cons
    o4 = [k for k in last4 if k in ofs]
    if o4:
        r_ofs = _st.median(cust[k] / ofs[k] for k in o4)
        ofs[ek] = cust[ek] / r_ofs
keys3 = cmp_keys + ([ek] if ek else [])
def _ser(d): return [round(d[k]) if k in d else None for k in keys3]
def _yy(d): return [round((d[k] / d[(k[0]-1, k[1])] - 1) * 100) if k in d and (k[0]-1, k[1]) in d and d[(k[0]-1, k[1])] else None for k in keys3]
N1, N2, N3 = "수출데이터", "실제 연결 수출", "실제 별도 수출 (추정)"
CMP = {"q": {"x": [qlabel(k) + ("E" if k == ek else "") for k in keys3], "yr": [str(k[0]) if k[1] == 1 else "" for k in keys3],
             "full": [f"{k[0]}년 {k[1]}분기" + (" 예상" if k == ek else "") for k in keys3],
             "unit": "억 원", "div": 1, "dg": 0, "cap": [-60, 120],
             "s": {N1: _ser(cust), N2: _ser(cons), N3: _ser(ofs)},
             "y": {N1: _yy(cust), N2: _yy(cons), N3: _yy(ofs)},
             "r": {N2: [round(cust[k] / cons[k] * 100) if k in cons and k in cust and k != ek else None for k in keys3],
                   N3: [round(cust[k] / ofs[k] * 100) if k in ofs and k in cust and k != ek else None for k in keys3]},
             "note": [CFG["fx_note"].format(fx=fx[k]) if k in fx else "관세청 예상치로 계산한 자체 추정" for k in keys3]},
       "names": [N1, N2, N3], "col": {N1: "#FFCB05", N2: "#5B9BD5", N3: "#ED7D31"}, "off": []}
def _lg(names, col, allbtn=True):
    return '<div class="lg out">' + "".join(f'<button class="lgi" data-n="{esc(n)}"><i style="background:{col[n]}"></i>{esc(n)}</button>' for n in names) + ('<button class="lgall">전체</button>' if allbtn else "") + "</div>"
_cl = _lg(CMP["names"], CMP["col"], False)
_rl = _lg([N2, N3], CMP["col"], False)
p3 = f'''<section class="panel" id="sec-cmp"><div class="eyebrow">{esc(CFG["eyebrow3"])}</div><h2>수출데이터 vs 실제 수출</h2>
<div class="ccard"><div class="ctitle"><b>분기 금액</b><span class="cunit">(단위: 억 원)</span></div><div class="lc" data-k="val"></div>
<div class="subt"><b>분기 YoY</b><span>(%)</span></div><div class="lc" data-k="yoy"></div><div class="csrc">자료: 관세청, 회사 공시</div></div>{_cl}
<div class="ccard"><div class="ctitle"><b>수출데이터 ÷ 실제 수출</b><span class="cunit">(%)</span></div><div class="lc" data-k="ratio"></div><div class="csrc">자료: 관세청, 회사 공시</div></div>{_rl}
<div class="cnote">실제 연결 수출 = 해외 법인 판매가(마진 포함)라 수출데이터보다 큼 · 실제 별도 수출 (추정) 계산 방법은 맨 아래 · {qlabel(ek) + "E = " + (EST_SRC + "한 " if FLASH else "관세청 예상치로 계산한 ") + "자체 추정(회사 공식 수치 아님)" if ek else ""}</div>
</section>'''

# ---------- 패널 4: 실제 별도 수출(추정) 계산 방법 도식 ----------
DOM = D.get("dom_cum", {})
def _dom_q(k):
    y, n = k
    c = DOM.get(f"{y}Q{n}"); p = DOM.get(f"{y}Q{n-1}") if n > 1 else 0
    return None if c is None or p is None else (c - p) * 1000 / 1e8
mk = next((k for k in reversed(cmp_keys) if k in ofs and _dom_q(k) is not None), None)
def mech_svg(W, fs, cls):
    dom, ex, cn, cu = _dom_q(mk), ofs[mk], cons[mk], cust[mk]
    L = 150 if cls == "pc" else 76
    sc = (W - L - 20) / (dom + cn)
    bh, gap = (54 if cls == "pc" else 40), (46 if cls == "pc" else 40)
    y1, y2, y3 = 20, 20 + bh + gap, 20 + 2 * (bh + gap)
    def box(x, y, w, col, txt, dark=False):
        return (f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{bh}" fill="{col}"/>'
                f'<text x="{x + w/2:.1f}" y="{y + bh/2 + fs*.36:.1f}" text-anchor="middle" font-size="{fs}" font-weight="800" fill="{"#0f1419" if dark else "#fff"}">{txt}</text>')
    o = [f'<svg class="{cls}" viewBox="0 0 {W} {y3 + bh + 20}" width="100%" style="font-family:inherit">']
    for yy, lab in ((y1, "본사 매출"), (y2, "연결 매출"), (y3, "수출데이터")):
        o.append(f'<text x="0" y="{yy + bh/2 + fs*.36:.1f}" font-size="{fs}" font-weight="800" fill="#fff">{lab}</text>')
    o.append(box(L, y1, dom * sc, "#46525f", f"국내 {dom:,.0f}" if cls == "pc" else f"{dom:,.0f}"))
    o.append(box(L + dom * sc + 2, y1, ex * sc - 2, "#ED7D31", f"별도 수출 {ex:,.0f}" if cls == "pc" else f"{ex:,.0f}", True))
    o.append(box(L, y2, dom * sc, "#46525f", f"국내 {dom:,.0f}" if cls == "pc" else f"{dom:,.0f}"))
    o.append(box(L + dom * sc + 2, y2, cn * sc - 2, "#5B9BD5", f"연결 수출 {cn:,.0f} (해외 법인 판매가)" if cls == "pc" else f"연결 수출 {cn:,.0f}", True))
    o.append(box(L + dom * sc + 2, y3, cu * sc - 2, "#FFCB05", f"수출데이터 {cu:,.0f}" if cls == "pc" else f"{cu:,.0f}", True))
    xm = L + dom * sc / 2
    o.append(f'<line x1="{xm:.1f}" y1="{y1 + bh}" x2="{xm:.1f}" y2="{y2}" stroke="#9aa7b4" stroke-width="2" stroke-dasharray="5 4"/>')
    o.append(f'<text x="{xm + 10:.1f}" y="{y1 + bh + gap/2 + fs*.36:.1f}" font-size="{fs*.85:.1f}" fill="#9aa7b4">국내는 둘이 같음(공시된 연결 내수 사용)</text>')
    return "".join(o) + "</svg>"
if mk:
    _d, _e, _cu = _dom_q(mk), ofs[mk], cust[mk]
    p4 = f'''<section class="panel" id="sec-mech"><div class="eyebrow">{qlabel(mk)} 실제 숫자 · 억 원</div><h2>실제 별도 수출 (추정) 계산 방법</h2>
<div class="ccard">{mech_svg(1000, 19, "pc")}{mech_svg(360, 12.5, "m")}
<ol class="steps">
<li><b>본사 매출</b> = 국내 판매 + 해외로 보낸 수출 · DART 별도 재무제표에 나옴 ({_d + _e:,.0f})</li>
<li><b>국내 판매</b>는 연결 내수와 거의 같음 · DART 매출실적 표에 나옴 ({_d:,.0f})</li>
<li><b>실제 별도 수출 (추정)</b> = 본사 매출 − 연결 내수 = {_d + _e:,.0f} − {_d:,.0f} = <b class="o">{_e:,.0f}</b></li>
<li>수출데이터(관세청)도 본사가 배에 실은 값이라 같은 기준 → {_cu:,.0f} ÷ {_e:,.0f} = <b class="y">{_cu / _e * 100:.0f}%</b></li>
<li>실제 연결 수출은 해외 법인이 현지에서 다시 판 값(마진 포함)이라 훨씬 큼 → 비교 기준으로 안 씀</li>
</ol></div></section>'''
else:
    p4 = ""

CSS = """:root{color-scheme:dark;--bg:#0f1419;--panel:#161d25;--line:#2a3542;--muted:#9aa7b4;--yellow:#FFCB05}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:#fff;font-family:'42dot Sans',sans-serif;font-size:19px;line-height:1.55}
a{color:var(--muted);text-decoration:none}
header,main{max-width:1116px;margin:auto;padding:0 28px}
header{padding-top:10px;padding-bottom:6px;margin-bottom:0}
.brandline{display:flex;justify-content:space-between;font-size:15px;letter-spacing:.08em;color:var(--muted)}
h1{font-size:38px;line-height:1.2;letter-spacing:-1.2px;margin:6px 0 4px;display:flex;align-items:center;gap:14px}
.flag{font-size:17px;color:var(--bg);background:var(--yellow);padding:4px 10px}
.statusline{display:flex;gap:18px;flex-wrap:wrap;color:var(--muted);font-size:17px}.badge{color:var(--yellow);font-weight:700}
.panel{margin-bottom:40px}
.eyebrow{color:var(--muted);font-size:15px;margin-bottom:2px}
.panel h2{font-size:26px;letter-spacing:-1px;margin:0 0 2px;border-left:5px solid var(--yellow);padding-left:14px}
.ccard{background:#161d25;border:1px solid var(--line);padding:12px 20px 8px;margin-top:14px;scroll-margin-top:62px}
.csrc{text-align:right;color:#c5cdd6;font-size:15px;font-weight:600;line-height:1.3;margin-top:0}
.bc svg,.lc svg{display:block;font-family:inherit}.bc svg text,.lc svg text{font-family:inherit}.row svg .pl{stroke-width:3px}.pl{paint-order:stroke;stroke:#161d25;stroke-width:4px;stroke-linejoin:round}.enm{cursor:pointer}.zs{cursor:ew-resize;touch-action:pan-y}svg{user-select:none;-webkit-user-select:none}
.ctitle{display:flex;align-items:center;gap:12px;flex-wrap:wrap;line-height:1.25;margin-bottom:0}
.ctitle b{font-size:30px;font-weight:800;letter-spacing:-.6px}.cunit{color:#fff;font-size:19px;font-weight:600}
.cbadge{border:1px solid #3d6a99;color:#8cc0f0;font-size:16px;font-weight:700;padding:2px 10px;border-radius:4px}
.row{border-bottom:1px dashed #233040;padding:6px 0}.row:last-child{border-bottom:0}
.row svg{display:block;width:100%;height:auto;font-family:inherit}.row svg text{font-family:inherit}
.rm{display:none}
.ccard rect.bar:hover{fill:var(--yellow)}.slot{cursor:pointer}.slot:hover .b{fill:var(--yellow)}.slot:hover .v,.slot:hover .x{fill:var(--yellow)}.slot:hover .d{fill:var(--yellow);r:6px}.slot:hover rect[fill=transparent]{fill:#ffffff0d}.hl .b[fill="#5B9BD5"],rect.bar.hl{fill:var(--yellow)!important}.hl .v,.hl .x{fill:var(--yellow)!important}.hl .d,circle.hl{fill:var(--yellow)!important}.hl rect[fill=transparent]{fill:#ffffff12}.vh{display:none}.subh{font-size:24px;font-weight:800;margin:26px 0 10px}.tw{overflow-x:auto}table.et{border-collapse:collapse;width:100%;font-size:17px;font-variant-numeric:tabular-nums}table.et th{color:#9aa7b4;font-weight:700;text-align:right;padding:6px 10px;border-bottom:1px solid #2a3542}table.et td{text-align:right;padding:6px 10px;border-bottom:1px solid #2a3542}table.et th:first-child,table.et td:first-child,table.et th:last-child,table.et td:last-child{text-align:left}table.et td:last-child{color:#9aa7b4;font-size:15px}table.et td:nth-child(5){color:#FFCB05;font-weight:800}.hl .vh{display:inline}
.cnote{color:var(--muted);font-size:15px;margin-top:12px;text-align:center}
.vsticky{position:sticky;top:0;z-index:30;background:rgba(15,20,25,.95);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);border-bottom:1px solid var(--line);margin:0 0 14px}
.vsticky h1{font-size:32px;margin:0}.vsticky .statusline{font-size:16px}.vsp{flex:1}.subt{display:flex;align-items:center;gap:10px;line-height:1.25;margin:6px 0 0}.subt b{font-size:25px;font-weight:800;letter-spacing:-.4px}.subt span{color:#fff;font-size:18px;font-weight:600}
.vsticky .vbar{max-width:1116px;margin:auto;padding:8px 28px}
.vbar{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin:14px 0 4px}
.vlab{font-size:18px;font-weight:800;color:var(--yellow);letter-spacing:.02em}
.vhint{font-size:16px;color:var(--muted)}
.vtog{display:flex;gap:0;border:2px solid var(--yellow)}.vtog button{background:transparent;color:#fff;border:0;padding:8px 30px;font-size:20px;font-weight:800;font-family:inherit;cursor:pointer}.vtog button:not(.on):hover{background:#1b232c;color:var(--yellow)}.vtog button.on{background:var(--yellow);color:#0f1419;border-color:var(--yellow)}body.q .vm{display:none}body:not(.q) .vq{display:none}.lg{display:flex;flex-wrap:wrap;justify-content:center;gap:4px 26px;margin:14px 0 0}.lgi,.lgall{background:none;border:0;color:#fff;padding:6px 2px;font-size:21px;font-weight:800;font-family:inherit;cursor:pointer;display:flex;align-items:center;gap:10px}.lgi i{width:30px;height:5px;display:inline-block;border-radius:3px}.lgi.off{opacity:.38}.lgall{color:var(--muted);font-size:17px;font-weight:700}.lc{min-height:120px}.ltip{position:absolute;display:none;pointer-events:none;background:#fff;color:#0f1419;padding:12px 14px;font-size:17px;min-width:190px;box-shadow:0 4px 20px #0009;z-index:5}.ltip b{display:block;margin-bottom:4px}.ltip div{display:flex;align-items:center;gap:6px;line-height:1.5}.ltip i{width:10px;height:10px;display:inline-block;border-radius:2px}.ltip span{margin-left:auto;padding-left:14px;font-weight:700}.ltip em{font-style:normal;padding-left:12px;color:#555;font-weight:700;min-width:84px;text-align:right}.back{display:inline-block;color:#9aa7b4;font-size:15px;font-weight:700;text-decoration:none;letter-spacing:0}.back:hover{color:#FFCB05}.steps{margin:18px 0 4px;padding-left:26px;font-size:19px;line-height:1.9}.steps b{color:#fff}.steps b.o{color:#ED7D31}.steps b.y{color:#FFCB05}#sec-mech svg.m{display:none}.chips{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 0}
.chip{background:var(--bg);color:#fff;border:1px solid var(--line);padding:10px 18px;font-size:18px;font-family:inherit;cursor:pointer}
.chip.on{border-color:var(--yellow);color:var(--yellow);font-weight:800}
footer{color:var(--muted);padding:18px 0 40px;font-size:15px}
.tooltip{position:fixed;pointer-events:none;background:#fff;color:#0f1419;padding:12px 16px;font-size:19px;font-weight:700;z-index:10;box-shadow:0 4px 20px #0008;display:none}
@media(max-width:900px){header,main{padding:0 16px}h1{font-size:40px}}
@media(max-width:600px){
 .lg{gap:0 16px;margin-top:10px}.lgi,.lgall{font-size:16px;gap:7px}.lgi i{width:20px;height:4px}.lgall{font-size:14px}.ltip{font-size:13px;min-width:140px}
 header,main{padding:0 10px}.vsticky{position:static}.vsticky h1{font-size:22px;width:100%}.vsticky .statusline{font-size:12px}.vsp{display:none}.vsticky .vbar{padding:8px 10px;gap:10px}.vtog button{padding:9px 22px;font-size:17px}.vlab{font-size:15px}.vhint{font-size:13px}header{padding-top:20px}h1{font-size:32px}.brandline{font-size:12px}.statusline{font-size:15px}
 .panel{margin-bottom:40px}.panel h2{font-size:26px}.eyebrow{font-size:14px}
 .ccard{padding:10px 8px 6px}.ctitle{gap:4px 8px}.ctitle b{font-size:22px}.cunit{font-size:15px}.subt b{font-size:20px}.subt span{font-size:15px}.csrc{font-size:12px}.cbadge{font-size:13px}
 .rpc{display:none}.rm{display:block}
 #sec-mech svg.pc{display:none}#sec-mech svg.m{display:block}.steps{font-size:15px;padding-left:20px}
 .chip{padding:8px 12px;font-size:16px}.cnote{font-size:13px}
}"""

JS = """{const tt=document.createElement('div');tt.className='tooltip';document.body.appendChild(tt);
const show=(x,y,t)=>{tt.textContent=t;tt.style.display='block';tt.style.whiteSpace='nowrap';tt.style.left='0px';const w=tt.offsetWidth,cw=document.documentElement.clientWidth;tt.style.left=(x+14+w>cw-8?Math.max(4,x-14-w):x+14)+'px';tt.style.top=Math.max(5,y-52)+'px'};
let HL=[];const link=t=>{HL.forEach(x=>x.classList.remove('hl'));HL=[];const k=t.dataset.k,c=t.closest('.ccard');if(!k||!c)return t.dataset.tip;HL=[...c.querySelectorAll('[data-k="'+k+'"]')];HL.forEach(x=>x.classList.add('hl'));const v=HL.find(x=>!x.dataset.y),y=HL.find(x=>x.dataset.y);return (v?v.dataset.tip:t.dataset.tip.split(' · ')[0])+(y?' · YoY '+y.dataset.y:'')};document.addEventListener('mousemove',e=>{const t=e.target.closest&&e.target.closest('[data-tip]');if(!t){tt.style.display='none';HL.forEach(x=>x.classList.remove('hl'));HL=[];return}show(e.clientX,e.clientY,link(t))});
document.addEventListener('touchstart',e=>{const t=e.target.closest&&e.target.closest('[data-tip]');if(!t){tt.style.display='none';return}const p=e.touches[0];show(p.clientX,p.clientY,link(t))},{passive:true});
document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(x=>x.classList.toggle('on',x===b));document.body.classList.toggle('q',b.dataset.v==='q')}));document.querySelectorAll('.chip').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(x=>x.classList.toggle('on',x===b));document.body.classList.toggle('q',b.dataset.v==='q')}));document.querySelectorAll('.chip').forEach(x=>x.classList.toggle('on',x===b));document.querySelectorAll('.cpane').forEach(p=>p.hidden=p.dataset.c!==b.dataset.c)}));}"""

LJS = r'''const FN={
 num(v,d){if(v==null)return '—';v=+v.toFixed(d)+0;if(d>0&&Math.abs(v)>=9.95)d=0;return v.toLocaleString('ko-KR',{minimumFractionDigits:d,maximumFractionDigits:d})},
 tick:(v,st)=>+v.toFixed(2)===Math.round(v)?FN.num(Math.round(v),0):v.toFixed(st<.1?2:1),
 nice(hi){const raw=(hi||1)/5,mag=Math.pow(10,Math.floor(Math.log10(raw)));const st=[1,2,2.5,5,10].map(s=>s*mag).find(s=>s>=raw*.999);return {lo:0,hi:Math.ceil(hi/st-1e-9)*st||st,st}},
 cw:c=>c>'\u2e80'?.88:/[0-9]/.test(c)?.62:/[.,:·'|ijl ]/.test(c)?.32:/[()\/frt-]/.test(c)?.4:/[A-ZmwMW%]/.test(c)?.87:.61,   // 42dot Sans 굵은 글씨 실측 폭
 w(t,fs){return [...String(t)].reduce((a,c)=>a+FN.cw(c),0)*fs},
 T:(x,y,t,fs,c,o='')=>`<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="${fs}" font-weight="800" fill="${c}" ${o}>${t}</text>`,
 // 긴 이름은 두 줄로
 wrap(t,fs,max){if(FN.w(t,fs)<=max||!/ /.test(t))return [t];const p=t.split(' ');let best=null;for(let i=1;i<p.length;i++){const a=p.slice(0,i).join(' '),b=p.slice(i).join(' '),m=Math.max(FN.w(a,fs),FN.w(b,fs));if(!best||m<best.m)best={m,l:[a,b]}}return best.l},
 // 선 끝 이름: 끝 높이에 두고, 붙으면 위아래로 벌림
 spread(E,y0,y1,fs){E.sort((a,b)=>a.y-b.y);const tot=E.reduce((a,e)=>a+e.l.length*fs*1.18,0),k=Math.min(1,(y1-y0)/tot),h=e=>e.l.length*fs*1.18*k;E.forEach(e=>e.p=Math.max(y0+h(e)/2,Math.min(y1-h(e)/2,e.y)));
  for(let r=0;r<300;r++){let mv=0;for(let i=1;i<E.length;i++){const d=(h(E[i])+h(E[i-1]))/2-(E[i].p-E[i-1].p);if(d>.1){E[i-1].p-=d/2;E[i].p+=d/2;mv=1}}
   let c=y0;E.forEach(e=>{e.p=Math.max(e.p,c+h(e)/2);c=e.p+h(e)/2});c=y1;[...E].reverse().forEach(e=>{e.p=Math.min(e.p,c-h(e)/2);c=e.p-h(e)/2});if(!mv)break}return fs*k},
 // x축: 연도 구분선 + 날짜(칸이 넉넉하면 가로, 좁으면 세로)
 axis(X,sl,x0,xs,yr,T,yb,mob,line){let s='';const fs=mob?12:14,n=xs.length,flat=Math.max(...xs.map(t=>FN.w(t,fs)))+6<sl,every=flat?1:Math.max(1,Math.ceil((fs+1)/sl)),last=n-1;
  yr.forEach((y,i)=>{if(!y||!i)return;const x=X(i)-sl/2;s+=`<line x1="${x.toFixed(1)}" x2="${x.toFixed(1)}" y1="${T}" y2="${yb}" stroke="#fff" stroke-opacity=".13"/>`});
  xs.forEach((t,i)=>{const e=/(E|잠정)$/.test(t),show=every===1||i===last||(i%every===(last%every)&&last-i>=every);if(!show)return;const c=e||i===last?'#FFCB05':'#c5cdd6';
   s+=flat?FN.T(X(i),yb+fs+8,t,fs,c,'text-anchor="middle"'):`<text transform="translate(${(X(i)+fs*.36).toFixed(1)},${yb+9}) rotate(-90)" text-anchor="end" font-size="${fs}" font-weight="700" fill="${c}">${t}</text>`});
  return {s,h:flat?fs+14:Math.max(...xs.map(t=>FN.w(t,fs)))+12}},
 // 날짜 줄 끌기: 왼→오 = 그 기간 확대, 오→왼 = 바로 전 기간, 두 번 누르기 = 전체
 zoom(st,svg,strip,N,at,redraw){if(!strip)return;let a=null,box=null;const px=e=>{const r=svg.getBoundingClientRect();return (e.clientX-r.left)*(svg.viewBox.baseVal.width/r.width)};
  strip.addEventListener('pointerdown',e=>{a=px(e);try{strip.setPointerCapture(e.pointerId)}catch(_){}box=document.createElementNS('http://www.w3.org/2000/svg','rect');box.setAttribute('y',strip.getAttribute('data-t'));box.setAttribute('height',+strip.getAttribute('y')+ +strip.getAttribute('height')-strip.getAttribute('data-t'));box.setAttribute('fill','#FFCB05');box.setAttribute('fill-opacity','.14');box.setAttribute('width',0);svg.appendChild(box)});
  strip.addEventListener('pointermove',e=>{if(a==null)return;const b=px(e);box.setAttribute('x',Math.min(a,b));box.setAttribute('width',Math.abs(b-a))});
  const end=e=>{if(a==null)return;const b=px(e),d=b-a;const i=at(Math.min(a,b)),j=at(Math.max(a,b));a=null;box.remove();if(Math.abs(d)<12)return;
   if(d>0){if(j-i<1)return;st.hist.push(st.z);st.z=[st.z[0]+i,st.z[0]+j]}else st.z=st.hist.pop()||[0,N-1];redraw()};
  strip.addEventListener('pointerup',end);strip.addEventListener('pointercancel',()=>{a=null;box&&box.remove()});
  strip.addEventListener('dblclick',()=>{st.z=[0,N-1];st.hist=[];redraw()})},
 // 그래프 높이: 금액과 전년비 두 장이 화면 하나에 같이 들어오게(위 고정 줄 58px 빼고), fix = 그래프 말고 드는 높이
 fit:(fix,lo,hi)=>Math.round(Math.max(lo,Math.min(hi,((window.innerHeight||900)-58-fix)/2))),
 strip:(x,y,w,h,t)=>`<rect class="zs" x="${x}" y="${y}" width="${w}" height="${h}" data-t="${t}" fill="transparent"/>`,
};
/* 막대(금액)·꺾은선(YoY) — 숫자는 전부 가로. D={k,x,full,yr,v,y,est,unit} */
function BC(card){const D=JSON.parse(card.dataset.bc),N=D.k.length,st={z:[0,N-1],hist:[]},els=[...card.querySelectorAll('.bc')];
 const esc=t=>String(t).replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;');
 const draw=el=>{const W=el.clientWidth;if(!W)return;const [a,b]=st.z,cut=q=>q.slice(a,b+1),K=cut(D.k),xs=cut(D.x),V=cut(el.dataset.k==='y'?D.y:D.v),FL=cut(D.full),yr=cut(D.yr),n=K.length,yoy=el.dataset.k==='y';
  const L=58,R=14,T=yoy?28:32,pw=W-L-R,sl=pw/n,X=i=>L+sl*(i+.5),xh=FN.axis(X,sl,L,xs,yr,0,0,false).h,ph=FN.fit(166+2*xh,165,215),yb=T+ph;let s='',t='',o='';
  const ax=FN.axis(X,sl,L,xs,yr,T-14,yb,false),H=yb+ax.h;
  const nm=v=>yoy?FN.num(v,0)+'%':FN.num(v,D.dg??1);
  const ew=Math.max(...V.map(v=>v==null?0:FN.w(nm(v),1))),fs=Math.min(20,Math.max(n>70?12.5:n>40?14:16,(sl-3)/ew));
  const t0=yoy?{lo:-20,hi:80,st:20}:FN.nice(Math.max(...V.filter(v=>v!=null),0)*1.04),pad=yoy?26:0,cl=v=>Math.max(t0.lo,Math.min(t0.hi,v)),Y=v=>yb-pad-(ph-2*pad)*(cl(v)-t0.lo)/(t0.hi-t0.lo);
  for(let v=t0.lo;v<=t0.hi+1e-9;v+=t0.st)s+=`<line x1="${L}" x2="${W-R}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="#fff" stroke-opacity="${Math.abs(v)<1e-9?.32:.08}"/>`+FN.T(L-9,Y(v)+5,FN.tick(v,t0.st)+(yoy?'%':''),14.5,'#c5cdd6','text-anchor="end"');
  s+=ax.s;const put=[],P=V.map((v,i)=>v==null?null:{x:X(i),y:Y(v)}),lastR=(()=>{for(let i=n-1;i>=0;i--)if(V[i]!=null&&K[i]!==D.est)return i;return -1})();
  const col=i=>K[i]===D.est||i===lastR&&b===N-1||i===lastR&&i===n-1?'#FFCB05':yoy?(V[i]<0?'#ED7D31':'#8FC0EE'):'#fff';
  const hitT=(x,y,w,f)=>put.some(q=>Math.abs(q.x-x)<(q.w+w)/2+1.5&&Math.abs(q.y-y)<Math.max(f,q.f)*.84);
  const lineY=x=>{for(let i=1;i<n;i++){const p=P[i-1],q=P[i];if(p&&q&&x>=p.x&&x<=q.x)return p.y+(q.y-p.y)*(x-p.x)/(q.x-p.x)}return null};
  const lab={};
  if(yoy){let d='',on=false,dl='';P.forEach((p,i)=>{if(!p){on=false;return}if(K[i]===D.est){if(P[i-1])dl=`<path d="M${P[i-1].x} ${P[i-1].y}L${p.x} ${p.y}" stroke="#FFCB05" stroke-width="2.6" stroke-dasharray="6 4" fill="none"/>`;return}d+=(on?'L':'M')+p.x.toFixed(1)+' '+p.y.toFixed(1);on=true});
   s+=`<path d="${d}" fill="none" stroke="#5B9BD5" stroke-width="3" stroke-linejoin="round"/>`+dl;
   // 꼭짓점·최신부터 자리를 잡고, 나머지는 빈 자리에
   const ord=P.map((p,i)=>i).filter(i=>P[i]).sort((i,j)=>{const w=q=>q===n-1||q===lastR?1e9:Math.abs(V[q]-((V[q-1]??V[q])+(V[q+1]??V[q]))/2);return w(j)-w(i)});
   ord.forEach(i=>{const p=P[i],v=V[i],big=i===lastR||K[i]===D.est,f=big?fs*1.18:fs,tx=nm(v),w=FN.w(tx,f),x=Math.max(L+w/2,Math.min(p.x,W-w/2-2)),l=P[i-1]||P[i+1]||p,r=P[i+1]||P[i-1]||p,low=v<t0.lo||(v<=t0.hi&&(l.y+r.y)/2<p.y);let best=null;
    for(const [y,c0] of [[p.y-11,low?3:0],[p.y+f+7,low?0:3],[p.y-11-f*.95,6],[p.y+f*1.95+7,6],[p.y-11-f*1.9,9],[p.y+f*2.9+7,9],[p.y-11-f*2.85,14],[p.y+f*3.85+7,14]]){let c=c0;if(y-f<T-27||y>yb-2)c+=40;if(hitT(x,y,w,f))c+=100;for(const dx of [-w/2,-w/4,0,w/4,w/2]){const ly=lineY(x+dx);if(ly!=null&&ly>y-f*.85&&ly<y+3)c+=3}if(!best||c<best.c)best={y,c}}
    if(best.c>=100){lab[i]=`<g class="vh">${FN.T(x,p.y-11,tx,f,col(i),'class="v pl" text-anchor="middle"')}</g>`;return}
    put.push({x,y:best.y,w,f});lab[i]=FN.T(x,best.y,tx,+f.toFixed(1),col(i),'class="v pl" text-anchor="middle"')})}
  else V.map((v,i)=>i).sort((i,j)=>(K[j]===D.est)-(K[i]===D.est)).forEach(i=>{const v=V[i];if(v==null)return;const big=i===lastR||K[i]===D.est,f=big&&sl>16?fs*1.12:fs,tx=nm(v),w=FN.w(tx,f),x=Math.min(X(i),W-w/2-2);let y=Y(v)-7;for(let k=0;k<6;k++){if(!hitT(x,y,w,f))break;const c=put.find(q=>Math.abs(q.x-x)<(q.w+w)/2+1.5&&Math.abs(q.y-y)<Math.max(f,q.f)*.84);y=c.y-f*.86}put.push({x,y,w,f});lab[i]=FN.T(x,y,tx,+f.toFixed(1),col(i),'class="v pl" text-anchor="middle"')});
  const bw=Math.min(sl*.8,46),r=sl<13?3.4:sl<24?4.6:6;
  const top=[];V.forEach((v,i)=>{const e=K[i]===D.est,x=X(i),tip=`${FL[i]}${e?D.w:''} · ${v==null?'—':nm(v)+(yoy?'':' '+D.unit)}`;let m='';
   if(v!=null){const c=col(i);if(yoy){const y=Y(v),up=v>t0.hi,dn=v<t0.lo,q=r*1.25;m=up?`<path class="d" d="M${x-q} ${y+q}L${x+q} ${y+q}L${x} ${y-q}Z" fill="#fff"/>`:dn?`<path class="d" d="M${x-q} ${y-q}L${x+q} ${y-q}L${x} ${y+q}Z" fill="#fff"/>`:`<circle class="d" cx="${x}" cy="${y}" r="${r}" fill="${e?'#161d25':c==='#8FC0EE'?'#5B9BD5':c}" stroke="${e?'#FFCB05':'none'}" stroke-width="2.4"/>`}
    else m=e?`<rect class="b" x="${x-bw/2}" y="${Y(v)}" width="${bw}" height="${Math.max(1,yb-Y(v))}" fill="#FFCB05" fill-opacity=".2" stroke="#FFCB05" stroke-width="2" stroke-dasharray="5 3"/>`:`<rect class="b" x="${(x-bw/2).toFixed(1)}" y="${Y(v).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(1,yb-Y(v)).toFixed(1)}" fill="${c==='#FFCB05'?c:'#5B9BD5'}"/>`}
   s+=`<g data-g="${i}">${m}</g>`;
   t+=`<g data-g="${i}" pointer-events="none">${lab[i]||''}</g>`;
   o+=`<rect x="${(x-sl/2).toFixed(1)}" y="${T-26}" width="${sl.toFixed(1)}" height="${ph+26}" fill="transparent" data-i="${i}" data-k="${K[i]}"${yoy&&v!=null?` data-y="${nm(v)}"`:''} data-tip="${esc(tip)}"/>`});
  el.innerHTML=`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">${s}${t}${o}${FN.strip(L,yb+1,pw,H-yb-1,T-14)}</svg>`;
  FN.zoom(st,el.firstChild,el.querySelector('.zs'),N,x=>Math.max(0,Math.min(n-1,Math.floor((x-L)/sl))),()=>els.forEach(draw));
  const G=i=>el.querySelectorAll(`[data-g="${i}"]`);el.__hl=i=>{el.__clr();G(i).forEach(g=>g.classList.add('hl'))};el.__clr=()=>el.querySelectorAll('.hl').forEach(g=>g.classList.remove('hl'));
  const mv=e=>{const q=e.target.closest('[data-i]');els.forEach(x=>q?x.__hl&&x.__hl(q.dataset.i):x.__clr&&x.__clr())};
  el.onmousemove=mv;el.onmouseleave=()=>els.forEach(x=>x.__clr&&x.__clr())};
 const re=()=>els.forEach(draw);re();(window.__lcr=window.__lcr||[]).push(re)}
/* 여러 선 — 선 끝에 이름, 점마다 숫자(선 색), 범례는 카드 밖 */
function LC(root,CD,CV){const on={},ST={};CD.names.forEach(n=>on[n]=!CD.off.includes(n));
function draw(el){const view=CV,D0=CD[view],N=D0.x.length,st=ST[view]=ST[view]||{z:[el.clientWidth<600&&view==='m'?Math.max(0,N-24):0,N-1],hist:[]},[za,zb]=st.z,cut=o=>o&&Object.fromEntries(Object.entries(o).map(([k,v])=>[k,v.slice(za,zb+1)]));
 const D={...D0,x:D0.x.slice(za,zb+1),yr:D0.yr.slice(za,zb+1),full:D0.full.slice(za,zb+1),note:D0.note&&D0.note.slice(za,zb+1),s:cut(D0.s),y:cut(D0.y),r:cut(D0.r)};
 const kind=el.dataset.k,pct=kind!=='val',suf=pct?'%':'',W=el.clientWidth;if(!W)return;const mob=W<600,n=D.x.length,dg=pct?0:(D.dg??1);
 const src=kind==='val'?D.s:(kind==='yoy'?D.y:D.r),names=CD.names.filter(x=>on[x]&&src[x]),ser={};names.forEach(x=>ser[x]=src[x].map(v=>v==null?null:(kind==='val'?v/D.div:v)));
 const T=mob?26:28,L=mob?44:62,fn=mob?14:20,fv=mob?13:n>40?14:n>14?15.5:17,fl=mob?16:21,nmax=mob?84:190,lines={};CD.names.forEach(x=>lines[x]=FN.wrap(x,fn,nmax));
 const all=names.flatMap(x=>ser[x]).filter(v=>v!=null),t=kind==='yoy'?{lo:-20,hi:80,st:20}:FN.nice(Math.max(1,...all)*1.05),cl=v=>Math.max(t.lo,Math.min(t.hi,v));
 const lastI=x=>{for(let i=n-1;i>=0;i--)if(ser[x][i]!=null)return i;return -1};
 const lw=Math.max(0,...names.map(x=>{const i=lastI(x);return i<0?0:FN.w(FN.num(ser[x][i],dg)+suf,fl)}))/2+6;
 const ly=names.map(x=>{const i=lastI(x);return i<0?null:(cl(ser[x][i])-t.lo)/(t.hi-t.lo)*(mob?220:200)}).filter(v=>v!=null).sort((a,b)=>a-b),side=names.length>1&&((!mob&&(W-L-200)/n<20)||ly.some((v,i)=>i&&v-ly[i-1]<fl*1.25));   // 점이 촘촘하면 최신 숫자를 이름 옆에
 const nw=Math.max(0,...names.flatMap(x=>lines[x].map((l,j)=>FN.w(l+(side&&j===lines[x].length-1&&lastI(x)>=0?' '+FN.num(ser[x][lastI(x)],dg)+suf:''),fn)))),R=Math.min(W*.42,(side?12:lw)+nw+4);
 const pw=W-L-R,sl=n>1?pw/(n-1):pw,X=i=>n===1?L+pw/2:L+pw*i/(n-1),xh=FN.axis(X,sl,L,D.x,D.yr,0,0,mob).h,nh=names.reduce((a,x)=>a+lines[x].length,0)*fn*1.18-22,   // nh: 끝 이름이 다 들어갈 높이
  ph=Math.max(nh,mob?(kind==='val'?230:200):kind==='ratio'?220:FN.fit(166+2*xh,165,215)+(kind==='val'?15:-5)),yb=T+ph,pad=kind==='yoy'?20:0,Y=v=>yb-pad-(ph-2*pad)*(cl(v)-t.lo)/(t.hi-t.lo);
 const ax=FN.axis(X,sl,L,D.x,D.yr,T-14,yb,mob),H=yb+ax.h;let s='',lb='';
 for(let v=t.lo;v<=t.hi+1e-9;v+=t.st)s+=`<line x1="${L}" x2="${L+pw}" y1="${Y(v)}" y2="${Y(v)}" stroke="#fff" stroke-opacity="${Math.abs(v)<1e-9?.32:.08}"/>`+FN.T(L-9,Y(v)+5,FN.tick(v,t.st)+suf,mob?12:14.5,'#c5cdd6','text-anchor="end"');
 s+=ax.s;
 const put=[],P={};names.forEach(x=>P[x]=ser[x].map((v,i)=>v==null?null:{x:X(i),y:Y(v)}));
 const lineY=(x,px)=>{const q=(px-L)/sl,a=Math.floor(q),A=P[x][a],B=P[x][a+1];return A&&B?A.y+(B.y-A.y)*(q-a):null};
 const r=sl<(mob?9:12)?0:sl<22?4:5.5;
 names.forEach(x=>{const c=CD.col[x];let d='',pen=false,de='';P[x].forEach((p,i)=>{if(!p){pen=false;return}if(/E$/.test(D.x[i])&&P[x][i-1]){de=`M${P[x][i-1].x} ${P[x][i-1].y}L${p.x} ${p.y}`;return}d+=(pen?'L':'M')+p.x.toFixed(1)+' '+p.y.toFixed(1);pen=true});
  s+=`<path d="${d}" fill="none" stroke="${c}" stroke-width="${mob?2.6:3.4}" stroke-linejoin="round"/>`+(de?`<path d="${de}" fill="none" stroke="${c}" stroke-width="3" stroke-dasharray="6 5"/>`:'')});
 names.forEach(x=>{const c=CD.col[x],li=lastI(x);P[x].forEach((p,i)=>{if(!p)return;const v=ser[x][i],e=/E$/.test(D.x[i]),q=Math.max(r,3.4)*1.3;if(v>t.hi)s+=`<path d="M${p.x-q} ${p.y+q}L${p.x+q} ${p.y+q}L${p.x} ${p.y-q}Z" fill="${c}"/>`;else if(v<t.lo)s+=`<path d="M${p.x-q} ${p.y-q}L${p.x+q} ${p.y-q}L${p.x} ${p.y+q}Z" fill="${c}"/>`;else if(r||i===li)s+=`<circle cx="${p.x}" cy="${p.y}" r="${i===li?Math.max(r,mob?4:5)+1:r}" fill="${e?'#161d25':c}" stroke="${e?c:'none'}" stroke-width="2.6"/>`})});
 // 숫자: 최신 → 꼭짓점 순으로 자리를 잡음. 다른 숫자와는 겹치지 않게
 const Q=[];names.forEach((x,j)=>{const li=lastI(x);P[x].forEach((p,i)=>{if(!p||side&&i===li)return;const v=ser[x][i],a=ser[x][i-1]??v,b=ser[x][i+1]??v;Q.push({x,i,p,v,last:i===li,w:i===li?1e9:Math.abs(v-(a+b)/2)/(t.hi-t.lo)+(i===0?.3:0)-j*.01})})});
 // full = 선이 셋 이하인 분기 비교: 숫자를 하나도 빼지 않음. 한 번 잡은 자리를 서로 비켜 가며 여러 번 다시 고름
 const full=!mob&&names.length<=3&&sl>=.72*Q.reduce((a,q)=>a+FN.w(FN.num(q.v,dg)+suf,fv),0)/(Q.length||1);   // 칸이 숫자보다 훨씬 좁으면(태블릿) 아래 방식으로
 if(full){Q.sort((a,b)=>b.w-a.w).forEach(q=>{const f=q.f=q.last?fl:fv,w=q.w=FN.w(q.tx=FN.num(q.v,dg)+suf,f),l=P[q.x][q.i-1]||P[q.x][q.i+1]||q.p,rr=P[q.x][q.i+1]||P[q.x][q.i-1]||q.p,low=q.v<t.lo||(q.v<=t.hi&&(l.y+rr.y)/2<q.p.y),C=[[q.p.y+f*.36,7,1],[q.p.y+f*.36,7,-1]];
  [0,1,2,3,4].forEach(k=>[[-1,low],[1,!low]].forEach(([d,far])=>[0,.45,-.45].forEach(sx=>C.push([d<0?q.p.y-9-f*.92*k:q.p.y+f+6+f*.92*k,(far?3:0)+(sx?4:0)+k*8,sx]))));
  q.C=C.map(([y,c,sx])=>{const x=Math.max(L+w/2-6,Math.min(q.p.x+sx*(w/2+8),L+pw+(side?12:lw)-3-w/2));if(y-f<T-27||y>yb-2)c+=90;
   names.forEach(z=>{for(const dx of [-w/2,-w/4,0,w/4,w/2]){const ly=lineY(z,x+dx);if(ly!=null&&ly>y-f*.85&&ly<y+3)c+=z===q.x?3.4:4.6}
    P[z].forEach(o=>{if(o&&Math.abs(o.x-x)<w/2+r-1&&o.y>y-f*.78-r+1&&o.y<y+r-1)c+=9});
    if(z!==q.x){const o=P[z][q.i];if(o&&o.y>Math.min(q.p.y,y-f*.6)&&o.y<Math.max(q.p.y,y-f*.2))c+=14}});return {x,y,c}})});
  const clash=(q,a,o)=>Math.abs(o.at.x-a.x)<(o.w+q.w)/2+2&&Math.abs(o.at.y-a.y)<Math.max(q.f,o.f)*.86;
  for(let k=0;k<14;k++)Q.forEach(q=>{let best=null;q.at=null;q.C.forEach(a=>{let c=a.c;Q.forEach(o=>{if(o!==q&&o.at&&clash(q,a,o))c+=k<3?25:100});if(!best||c<best.c)best={x:a.x,y:a.y,c}});q.at=best});
  Q.forEach(q=>{if(put.some(o=>clash(q,q.at,o)))return;put.push(q);lb+=FN.T(q.at.x,q.at.y,q.tx,q.f,CD.col[q.x],'class="pl" text-anchor="middle"')})}
 else
 Q.sort((a,b)=>b.w-a.w).forEach(q=>{const f=q.last?fl:fv,tx=FN.num(q.v,dg)+suf,w=FN.w(tx,f),l=P[q.x][q.i-1]||P[q.x][q.i+1]||q.p,rr=P[q.x][q.i+1]||P[q.x][q.i-1]||q.p,low=q.v<t.lo||(q.v<=t.hi&&(l.y+rr.y)/2<q.p.y);let best=null;
  for(const [y,c0,sx] of [[q.p.y-9,low?3:0,0],[q.p.y+f+6,low?0:3,0],[q.p.y-9-f*.92,11,0],[q.p.y+f*1.92+6,11,0],[q.p.y-9,5,.45],[q.p.y-9,5,-.45],[q.p.y+f+6,5,.45],[q.p.y+f+6,5,-.45],[q.p.y+f*.36,7,1],[q.p.y+f*.36,7,-1]]){const x=Math.max(L+w/2-6,Math.min(q.p.x+sx*(w/2+8),L+pw+(side?12:lw)-3-w/2));let c=c0;if(y-f<T-27||y>yb-2)c+=40;if(put.some(o=>Math.abs(o.x-x)<(o.w+w)/2+2&&Math.abs(o.y-y)<Math.max(f,o.f)*.86))c+=100;
   names.forEach(z=>{for(const dx of [-w/2,-w/4,0,w/4,w/2]){const ly=lineY(z,x+dx);if(ly!=null&&ly>y-f*.85&&ly<y+3)c+=z===q.x?2:3.2}if(z!==q.x){const o=P[z][q.i];if(o&&o.y>Math.min(q.p.y,y-f*.6)&&o.y<Math.max(q.p.y,y-f*.2))c+=14}});if(!best||c<best.c)best={x,y,c}}
  if(best.c>=100||(!q.last&&best.c>(mob&&sl<9?7:sl<14?12:38)))return;put.push({x:best.x,y:best.y,w,f});lb+=FN.T(best.x,best.y,tx,f,CD.col[q.x],'class="pl" text-anchor="middle"')});
 if(names.length){const E=names.filter(x=>lastI(x)>=0).map(x=>{const i=lastI(x),l=[...lines[x]];if(side)l[l.length-1]+=' '+FN.num(ser[x][i],dg)+suf;return {x,l,y:P[x][i].y}}),f=FN.spread(E,T-24,yb,fn);
  E.forEach(e=>e.l.forEach((l,j)=>lb+=FN.T(L+pw+(side?12:lw),e.p+f*.36+(j-(e.l.length-1)/2)*f*1.12,l,+f.toFixed(1),CD.col[e.x],`class="pl enm" data-n="${e.x}"`)))}
 el.innerHTML=`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img">${s}${lb}<g class="hv" pointer-events="none"></g><rect class="ov" x="${L-6}" y="${T-24}" width="${pw+12}" height="${ph+24}" fill="transparent"/>${FN.strip(L,yb+1,pw,H-yb-1,T-14)}</svg><div class="ltip"></div>`;
 el.style.position='relative';const svg=el.firstChild,ov=el.querySelector('.ov'),hv=el.querySelector('.hv'),tip=el.querySelector('.ltip');
 FN.zoom(st,svg,el.querySelector('.zs'),N,x=>Math.max(0,Math.min(n-1,Math.round((x-L)/sl))),redraw);
 el.querySelectorAll('.enm').forEach(b=>b.addEventListener('click',()=>tog(b.dataset.n)));
 el.__hl=i=>{const x=X(i);let g=`<line x1="${x}" x2="${x}" y1="${T}" y2="${yb}" stroke="#FFCB05" stroke-dasharray="3 3"/>`;const rows=names.map(z=>({z,v:ser[z][i]})).filter(o=>o.v!=null).sort((a,b)=>b.v-a.v),lab=[],f=fv+1;
  rows.forEach(o=>{const c=CD.col[o.z],yy=Y(o.v);g+=`<circle cx="${x}" cy="${yy}" r="7" fill="${c}" stroke="#fff" stroke-width="2.2"/>`;let ty=yy+5;if(lab.length&&ty-lab[lab.length-1]<f+8)ty=lab[lab.length-1]+f+8;lab.push(ty);const tx=FN.num(o.v,dg)+suf,bw=FN.w(tx,f)+12,bx=x+bw+16<W?x+11:x-11-bw;g+=`<rect x="${bx}" y="${ty-f-1}" width="${bw}" height="${f+8}" rx="3" fill="#0f1419" stroke="${c}" stroke-width="1.5"/>`+FN.T(bx+bw/2,ty+2,tx,f,c,'text-anchor="middle"')});hv.innerHTML=g};
 el.__clr=()=>{hv.innerHTML=''};
 const sib=()=>{const c=el.closest('.ccard');return c?[...c.querySelectorAll('.lc')]:[el]};
 const move=(cx,cy)=>{const b=el.getBoundingClientRect(),i=Math.max(0,Math.min(n-1,Math.round((cx-b.left-L)/sl)));sib().forEach(e=>e.__hl&&e.__hl(i));
  const rows=names.map(z=>({z,v:ser[z][i],s:D.s[z]?D.s[z][i]:null,y:D.y&&D.y[z]?D.y[z][i]:null})).filter(o=>o.v!=null).sort((a,b)=>b.v-a.v),both=kind!=='ratio';
  tip.innerHTML=`<b>${D.full[i]}</b>`+rows.map(o=>`<div><i style="background:${CD.col[o.z]}"></i>${o.z}<span>${both?(o.s==null?'—':FN.num(o.s/D.div,D.dg??1)+' '+D.unit):FN.num(o.v,dg)+'%'}</span>${both?`<em>YoY ${o.y==null?'—':FN.num(o.y,0)+'%'}</em>`:''}</div>`).join('')+(D.note&&D.note[i]?`<div style="color:#666;font-size:12px">${D.note[i]}</div>`:'');
  tip.style.display='block';const tw=tip.offsetWidth;let lx=cx-b.left+16;if(lx+tw>W)lx=cx-b.left-tw-16;tip.style.left=Math.max(0,lx)+'px';tip.style.top=Math.max(0,cy-b.top-40)+'px'};
 ov.addEventListener('mousemove',e=>move(e.clientX,e.clientY));ov.addEventListener('mouseleave',()=>{sib().forEach(e=>e.__clr&&e.__clr());tip.style.display='none'});
 const th=e=>{const p=e.touches[0];move(p.clientX,p.clientY)};ov.addEventListener('touchstart',th,{passive:true});ov.addEventListener('touchmove',th,{passive:true});
}
const charts=[...root.querySelectorAll('.lc')],redraw=()=>charts.forEach(draw);
const syncLg=()=>root.querySelectorAll('.lgi').forEach(b=>b.classList.toggle('off',!on[b.dataset.n]));
const tog=x=>{on[x]=!on[x];syncLg();redraw()};
root.querySelectorAll('.lgi').forEach(b=>b.addEventListener('click',()=>tog(b.dataset.n)));
root.querySelectorAll('.lgall').forEach(b=>b.addEventListener('click',()=>{const v=CD.names.some(x=>!on[x]);CD.names.forEach(x=>on[x]=v);syncLg();redraw()}));
const sec=root.closest('section')||root;sec.querySelectorAll('.ctog button').forEach(b=>b.addEventListener('click',()=>{CV=b.dataset.v;sec.querySelectorAll('.ctog button').forEach(x=>x.classList.toggle('on',x.dataset.v===CV));redraw()}));
syncLg();redraw();(window.__lcr=window.__lcr||[]).push(redraw)}
document.querySelectorAll('[data-bc]').forEach(BC);
LC(document.getElementById('cg-c'),__CDATA__,'q');
document.querySelectorAll('[data-lc]').forEach(el=>LC(el,JSON.parse(el.dataset.lc),'q'));
if(document.getElementById('cg-r'))LC(document.getElementById('cg-r'),__RDATA__,'q');
document.querySelectorAll('.gtog button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.gtog button').forEach(x=>x.classList.toggle('on',x===b));const r=b.dataset.g==='r';document.getElementById('cg-r').style.display=r?'':'none';document.getElementById('cg-c').style.display=r?'none':'';(window.__lcr||[]).forEach(f=>f())}));
LC(document.getElementById('sec-cmp'),__CMP__,'q');
{const all=()=>(window.__lcr||[]).forEach(f=>f());let rt,pw=innerWidth,phh=innerHeight;addEventListener('resize',()=>{if(innerWidth===pw&&(innerWidth<=600||innerHeight===phh))return;pw=innerWidth;phh=innerHeight;clearTimeout(rt);rt=setTimeout(all,80)});document.fonts&&document.fonts.ready.then(all);
document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(b=>b.addEventListener('click',()=>setTimeout(all)))}'''.replace('__CDATA__', json.dumps(CDATA, ensure_ascii=False)).replace('__CMP__', json.dumps(CMP, ensure_ascii=False)).replace('__RDATA__', json.dumps(RDATA, ensure_ascii=False))

page = f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(CFG["title"])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=42dot+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet"><style>{CSS}</style><script async src="https://shogun-cb.github.io/common/motion.js"></script></head><body>
<header><div class="brandline"><a class="back" href="../">← 수출사무라이</a><a href="https://tradedata.go.kr/cts/index.do" target="_blank" rel="noopener">관세청 수출입무역통계 ↗</a></div></header><div class="vsticky"><div class="vbar"><h1>{esc(CFG["title"])}<span class="flag">KR</span></h1><div class="statusline"><span class="badge">● 최신: {"엑셀 " + date(USER_LATEST) + " · " if UM else ""}지역 {date(latest)} · 전국 {date(CAT_LATEST)}</span><span>업데이트 {esc(max(D["updated"], FLASH["updated"]) if FLASH else D["updated"])}</span></div><span class="vsp"></span><span class="vlab">보기</span><div class="vtog"><button class="on" data-v="m">월별</button><button data-v="q">분기별</button></div></div></div>
<main>{pU}{p1}{p0}{p3}{p2}{p4}<footer>{esc(CFG["footer"])}</footer></main>
<script>{JS}</script><script>{LJS}</script></body></html>'''

# 다음 업데이트용: 데이터와 생성기를 페이지 안에 base64로 같이 넣어 둠
_b = lambda t: base64.b64encode(t.encode("utf-8")).decode()
embed = (f'<script type="text/plain" id="src-data-json">{_b(json.dumps(D, ensure_ascii=False, indent=1))}</script>'
         f'<script type="text/plain" id="src-build-py">{_b(open(os.path.abspath(__file__), encoding="utf-8").read())}</script>')
page = page.replace("</body></html>", embed + "</body></html>")
open(out, "w", encoding="utf-8").write(page)
print("written", out, len(page))
