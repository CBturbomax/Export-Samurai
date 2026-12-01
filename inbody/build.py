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
       "eyebrow2": "전국 HS 9018198000 / 인바디 단독 아님 · 범례를 누르면 켜고 끔",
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
# ---------- 다음 달 예상치 (단순 추정 5가지의 중간값, 회사 공식 수치 아님) ----------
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
            tip = f"{full(m)}{' 예상' if est else ''} · {fv(v)} {UNIT}"
            if est:
                o.append(f'<rect x="{cx-bw/2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(v)):.1f}" fill="{YEL}" fill-opacity=".18" stroke="{YEL}" stroke-width="2" stroke-dasharray="5 3" data-k="{m}" data-tip="{esc(tip)}"><title>{esc(tip)}</title></rect>')
            else:
                o.append(f'<rect class="bar" x="{cx-bw/2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(v)):.1f}" fill="{YEL if m == latest else BLUE}" data-k="{m}" data-tip="{esc(tip)}"><title>{esc(tip)}</title></rect>')
            o.append(f'<text x="{cx:.1f}" y="{y(v)-6:.1f}" text-anchor="middle" font-size="{fs}" font-weight="700" fill="{YEL if (est or m == latest) else "#fff"}">{fv(v)}</text>')
        mo = int(m[5:])
        o.append(f'<text x="{cx:.1f}" y="{T+ph+fs*1.25:.1f}" text-anchor="middle" font-size="{fs*.9:.1f}" fill="{YEL if est or m == latest else MUTED}" font-weight="{800 if est or m == latest else 400}">{mo}{"E" if est else ""}</text>')
        if mo in (4, 7, 10) and i: o.append(qline(L + slot * i, T, T + ph))
        if mo == 1 or i == 0:
            x0 = L + slot * i
            if i: o.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="{T}" y2="{H-4}" stroke="#46525f"/>')
            o.append(f'<text x="{x0+4:.1f}" y="{H-8}" font-size="{fs}" font-weight="800" fill="#fff">{m[:4]}</text>')
    return "".join(o) + "</svg>"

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
    for j, (x, m, v) in enumerate(real):
        est, last = m == est_m, m == latest
        nb = [real[k][2] for k in (j - 1, j + 1) if 0 <= k < len(real)]
        below = v < 0 or (nb and v < min(nb))
        col = YEL if est or last else LB
        tip = f"{full(m)}{' 예상' if est else ''} · {fmt(v)}%"
        o.append(f'<circle cx="{x:.1f}" cy="{y(v):.1f}" r="{5 if est or last else 3.6}" fill="{"#161d25" if est else col}" stroke="{YEL if est else "#fff" if v != clamp(v) else "none"}" stroke-width="2" data-k="{m}" data-y="{fmt(v)}%" data-tip="{esc(tip)}"><title>{esc(tip)}</title></circle>')
        o.append(f'<text x="{x:.1f}" y="{y(v) + (fs + 6 if below else -8):.1f}" text-anchor="middle" font-size="{fs*.92:.1f}" font-weight="700" fill="{col}">{fmt(v)}%</text>')
    for i, m in enumerate(ms):
        cx = L + slot * (i + .5); mo = int(m[5:]); est = m == est_m
        o.append(f'<text x="{cx:.1f}" y="{T+ph+fs*1.25:.1f}" text-anchor="middle" font-size="{fs*.9:.1f}" fill="{YEL if est or m == latest else MUTED}" font-weight="{800 if est or m == latest else 400}">{mo}{"E" if est else ""}</text>')
        if mo in (4, 7, 10) and i: o.append(qline(L + slot * i, T, T + ph))
        if mo == 1 or i == 0:
            x0 = L + slot * i
            if i: o.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="{T}" y2="{H-4}" stroke="#46525f"/>')
            o.append(f'<text x="{x0+4:.1f}" y="{H-8}" font-size="{fs}" font-weight="800" fill="#fff">{m[:4]}</text>')
    return "".join(o) + "</svg>"

def card(title, unit, badge, inner, note=""):
    b = f'<span class="cbadge">{esc(badge)}</span>' if badge else ""
    n = f'<div class="cnote">{esc(note)}</div>' if note else ""
    return f'<div class="ccard"><div class="ctitle"><b>{esc(title)}</b><span class="cunit">{esc(unit)}</span>{b}</div>{inner}{n}</div>'

QCOL = "#5a6673"
def qline(x, y1, y2):
    return f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{y1:.1f}" y2="{y2:.1f}" stroke="{QCOL}" stroke-width="1" stroke-dasharray="3 4"/>'
QEND = ("03", "06", "09", "12")

def strip_bars(ms, v, est_m=None, W=1240, h=175, fs=14):
    """2018~최신을 한 줄로 쭉: 막대 위 세로 값 라벨, 아래 세로 날짜 라벨, 연도 구분선. 마우스 올리면 노랑+툴팁."""
    L, R, T, B = 50, 8, 62, 78
    n = len(ms); pw = W - L - R; slot = pw / n; bw = slot * .74
    H = T + h + B
    hi, step = nice_max(max(v.values()))
    y = lambda val: T + h - h * val / hi
    o = [f'<svg class="pc strip" viewBox="0 0 {W} {H}" width="100%" role="img">']
    t = 0
    while t <= hi + 1e-9:
        o.append(f'<line x1="{L}" x2="{W-R}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{GRID}"/><text x="{L-6}" y="{y(t)+4:.1f}" text-anchor="end" font-size="14" fill="{MUTED}">{t:g}</text>')
        t += step
    for i, m in enumerate(ms):
        x0 = L + slot * i; cx = x0 + slot / 2
        if m[5:] == "01":
            if i: o.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="14" y2="{H-2}" stroke="#46525f"/>')
            o.append(f'<text x="{x0+4:.1f}" y="20" font-size="18" font-weight="800" fill="#fff">{m[:4]}</text>')
        elif m[5:] in ("04", "07", "10"): o.append(qline(x0, T - 30, T + h))
        val = v.get(m)
        if val is None: continue
        est = m == est_m
        tip = f"{full(m)}{' 예상' if est else ''} · {fv(val)} {UNIT}"
        bar = (f'<rect x="{cx-bw/2:.1f}" y="{y(val):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(val)):.1f}" fill="{YEL}" fill-opacity=".2" stroke="{YEL}" stroke-width="1.5" stroke-dasharray="4 2"/>' if est
               else f'<rect class="b" x="{cx-bw/2:.1f}" y="{y(val):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(val)):.1f}" fill="{BLUE}"/>')
        o.append(f'<g class="slot" data-k="{m}" data-tip="{esc(tip)}"><rect x="{x0:.1f}" y="{T-40}" width="{slot:.1f}" height="{h+40+B}" fill="transparent"/>{bar}'
                 f'<text class="v" transform="translate({cx+fs*.36:.1f},{y(val)-4:.1f}) rotate(-90)" font-size="{fs}" font-weight="700" fill="{YEL if est else "#fff"}">{fv(val)}</text>'
                 f'<text class="x" transform="translate({cx+4:.1f},{T+h+6}) rotate(-90)" text-anchor="end" font-size="11.5" fill="{YEL if est else "#d5dde5" if m[5:] in QEND else MUTED}" font-weight="{800 if est else 700 if m[5:] in QEND else 400}">{date(m)}{" E" if est else ""}</text></g>')
    return "<div class=\"rpc\">" + "".join(o) + "</svg></div>"

def yrange(vals):
    """YoY 축은 모든 차트 -20% ~ +80% 고정(사용자 원칙). 밖은 끝에 표시."""
    return -20, 80, 20

def strip_yoy(ms, yv, est_m=None, W=1240, h=150, fs=14, lo=None, hi=None, xlab=False):
    """월별 YoY: 중요 구간만 확대(밖은 끝에 ▲▼), 값 라벨은 분기 끝달·최신만 가로로(나머지는 마우스 올리면)."""
    if lo is None: lo, hi, step = yrange([yv.get(m) for m in ms])
    else: step = 20
    L, R, T, B = 50, 8, 46, (78 if xlab else 30)
    n = len(ms); pw = W - L - R; slot = pw / n
    H = T + h + B
    clamp = lambda val: max(lo, min(hi, val))
    y = lambda val: T + h - h * (clamp(val) - lo) / (hi - lo)
    o = [f'<svg class="pc strip" viewBox="0 0 {W} {H}" width="100%" role="img">']
    o.append(f'<rect x="{L}" y="{y(0):.1f}" width="{pw:.1f}" height="{y(lo)-y(0):.1f}" fill="#ED7D31" fill-opacity=".07"/>')
    for t in range(lo, hi + 1, step):
        o.append(f'<line x1="{L}" x2="{W-R}" y1="{y(t):.1f}" y2="{y(t):.1f}" stroke="{"#7d8a97" if t == 0 else GRID}" stroke-width="{1.4 if t == 0 else 1}"/><text x="{L-6}" y="{y(t)+4:.1f}" text-anchor="end" font-size="14" fill="{"#fff" if t == 0 else MUTED}">{t}%</text>')
    for i, m in enumerate(ms):
        x0 = L + slot * i
        if m[5:] == "01":
            if i: o.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="14" y2="{H-2}" stroke="#46525f"/>')
            o.append(f'<text x="{x0+4:.1f}" y="20" font-size="18" font-weight="800" fill="#fff">{m[:4]}</text>')
        elif m[5:] in ("04", "07", "10"): o.append(qline(x0, T - 30, T + h))
    pts = [(L + slot * (i + .5), m, yv.get(m)) for i, m in enumerate(ms)]
    act = [(x, y(val)) for x, m, val in pts if val is not None and m != est_m]
    o.append(f'<polyline fill="none" stroke="{LB}" stroke-width="2.2" stroke-linejoin="round" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in act)}"/>')
    real = [(x, m, val) for x, m, val in pts if val is not None]
    if est_m and len(real) > 1 and real[-1][1] == est_m:
        (x1, _, v1), (x2, _, v2) = real[-2], real[-1]
        o.append(f'<line x1="{x1:.1f}" y1="{y(v1):.1f}" x2="{x2:.1f}" y2="{y(v2):.1f}" stroke="{YEL}" stroke-width="2" stroke-dasharray="4 3"/>')
    last_real = [m for _, m, v in real if m != est_m][-1:] or [None]
    for j, (x, m, val) in enumerate(pts):
        est = m == est_m
        dot = lab = ""
        if val is not None:
            tip = f"{full(m)}{' 예상' if est else ''} · {fmt(val)}%"
            out = val != clamp(val)
            key = est or m == last_real[0] or m[5:] in QEND
            col = YEL if (est or m == last_real[0]) else ("#ED7D31" if val < 0 else LB)
            if out:   # 축 밖: 끝에 삼각형
                yy = y(val); up = val > hi
                dot = f'<path d="M{x-5:.1f},{yy + (4 if up else -4):.1f} L{x+5:.1f},{yy + (4 if up else -4):.1f} L{x:.1f},{yy - (5 if up else -5):.1f}Z" fill="#fff"/>'
            else:
                dot = f'<circle class="d" cx="{x:.1f}" cy="{y(val):.1f}" r="{4.2 if key else 2.6}" fill="{"#161d25" if est else col if key else LB}" stroke="{YEL if est else "none"}" stroke-width="1.8"/>'
            if not key and not out:
                lab = f'<text class="v vh" x="{x:.1f}" y="{y(val) - 9:.1f}" text-anchor="middle" font-size="{fs:.1f}" font-weight="800" paint-order="stroke" stroke="#121921" stroke-width="3">{fmt(val)}%</text>'
            if out:
                lab = f'<text class="v vh" x="{x:.1f}" y="{y(val) + (fs + 8 if val < lo else -10):.1f}" text-anchor="middle" font-size="{fs:.1f}" font-weight="800" paint-order="stroke" stroke="#121921" stroke-width="3">{fmt(val)}%</text>'
            if key:
                nb = [v for k2 in (j - 1, j + 1) if 0 <= k2 < len(pts) and (v := pts[k2][2]) is not None]
                below = (val < 0) or (nb and val < min(nb) and val < hi)
                if out: below = val < lo
                ty = y(val) + (fs + 6 if below else -8)
                lab = f'<text class="v" x="{x:.1f}" y="{ty:.1f}" text-anchor="middle" font-size="{fs if key else fs*.85:.1f}" font-weight="{800 if key else 600}" fill="{col if key else "#9aa7b4"}" paint-order="stroke" stroke="#121921" stroke-width="3">{fmt(val)}%</text>'
        else:
            tip = f"{full(m)} · —"
        o.append(f'<g class="slot" data-k="{m}"{f' data-y="{fmt(val)}%"' if val is not None else ''} data-tip="{esc(tip)}"><rect x="{x-slot/2:.1f}" y="{T-40}" width="{slot:.1f}" height="{h+40+B}" fill="transparent"/>{dot}{lab}'
                 + ('' if not xlab else f'<text class="x" transform="translate({x+4:.1f},{T+h+6}) rotate(-90)" text-anchor="end" font-size="11.5" fill="{YEL if est else "#d5dde5" if m[5:] in QEND else MUTED}" font-weight="{800 if est else 700 if m[5:] in QEND else 400}">{date(m)}{" E" if est else ""}</text>') + '</g>')
    return "<div class=\"rpc\">" + "".join(o) + "</svg></div>"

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
    bars_m = "".join(f'<div class="row rm">{bars_svg(by_year[y], v, top, W=360, n_slots=12, fs=14, cls="m", est_m=est_m, h=180)}</div>' for y in yrs)
    yoy_ms = [m for m in ms if m >= "2019-01"]
    ylo, yhi, _ = yrange([yv.get(m) for m in ms if m >= "2019-01"])
    yoy_m = "".join(f'<div class="row rm">{yoy_svg(by_year[y], yv, W=360, n_slots=12, fs=13.5, cls="m", est_m=est_m, lo=ylo, hi=yhi, h=160)}</div>' for y in yrs if any(yv.get(m) is not None for m in by_year[y]))
    sub = f'<div class="subt"><b>{esc(name)} {WORD + " " if WORD == "수출" else ""}성장률</b><span>(YoY)</span></div>'
    return card(f"{name} 월별 {WORD}액" if WORD == "수출" else f"{name} 월별 금액", f"(단위: {UNIT})", "", strip_bars(ms, v, est_m) + bars_m + sub + strip_yoy(yoy_ms, yv, est_m) + yoy_m,
                f"YoY: {ylo}% ~ +{yhi}% 구간만 크게 · 밖은 끝에 ▲▼(옆 숫자는 실제 값) · 숫자는 분기 끝달(3·6·9·12월)과 최신만, 나머지는 마우스 올리면")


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
            o.append(f'<text x="{x0+4:.1f}" y="{T-12}" font-size="{fs*1.05:.1f}" font-weight="800" fill="#fff">{k[0]}</text>')
    pts = [(L + slot * (i + .5), k, vals.get(k)) for i, k in enumerate(keys)]
    if kind == "yoy":
        seg = [(x, y(v)) for x, k, v in pts if v is not None and k != est_k]
        o.append(f'<polyline fill="none" stroke="{LB}" stroke-width="2.6" points="{" ".join(f"{a:.1f},{b:.1f}" for a, b in seg)}"/>')
        if est_k and len(pts) > 1 and pts[-1][1] == est_k and pts[-2][2] is not None and pts[-1][2] is not None:
            o.append(f'<line x1="{pts[-2][0]:.1f}" y1="{y(pts[-2][2]):.1f}" x2="{pts[-1][0]:.1f}" y2="{y(pts[-1][2]):.1f}" stroke="{YEL}" stroke-width="2.2" stroke-dasharray="5 3"/>')
    for j, (x, k, v) in enumerate(pts):
        est = k == est_k
        inner = ""
        if v is not None:
            if kind == "bar":
                tip = f"{k[0]}년 {k[1]}분기{' 예상' if est else ''} · {fv(v)} {UNIT}{(' (' + est_note + ')') if est else ''}"
                inner = ((f'<rect x="{x-bw/2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(v)):.1f}" fill="{YEL}" fill-opacity=".18" stroke="{YEL}" stroke-width="2" stroke-dasharray="5 3"/>' if est
                          else f'<rect class="b" x="{x-bw/2:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1,y(0)-y(v)):.1f}" fill="{BLUE}"/>')
                         + f'<text class="v" x="{x:.1f}" y="{y(v)-6:.1f}" text-anchor="middle" font-size="{fs}" font-weight="700" fill="{YEL if est else "#fff"}">{fv(v)}</text>')
            else:
                tip = f"{k[0]}년 {k[1]}분기{' 예상' if est else ''} · {fmt(v)}%"
                nb = [pts[q][2] for q in (j - 1, j + 1) if 0 <= q < len(pts) and pts[q][2] is not None]
                below = v < 0 or (nb and v < min(nb))
                out = v != clamp(v)
                inner = (f'<circle class="d" cx="{x:.1f}" cy="{y(v):.1f}" r="{5 if est else 4}" fill="{"#161d25" if est else LB}" stroke="{YEL if est else "#fff" if out else "none"}" stroke-width="2"/>'
                         f'<text class="v" x="{x:.1f}" y="{y(v) + (fs + 5 if below else -8):.1f}" text-anchor="middle" font-size="{fs*.95:.1f}" font-weight="700" fill="{YEL if est else "#ED7D31" if v < 0 else LB}">{fmt(v)}%</text>')
        else:
            tip = f"{k[0]}년 {k[1]}분기 · —"
        o.append(f'<g class="slot" data-k="{qlabel(k)}"{f' data-y="{fmt(v)}%"' if kind != "bar" and v is not None else ''} data-tip="{esc(tip)}"><rect x="{x-slot/2:.1f}" y="{T-30}" width="{slot:.1f}" height="{h+30+B}" fill="transparent"/>{inner}'
                 f'<text class="x" transform="translate({x+fs*.32:.1f},{T+h+6}) rotate(-90)" text-anchor="end" font-size="{fs*.9:.1f}" fill="{YEL if est else MUTED}" font-weight="{800 if est else 400}">{qlabel(k)}{"E" if est else ""}</text></g>')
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
            note = f"{'·'.join(str(m) for m in range(fm, fm + nh))}월 실적 + {'·'.join(str(m) for m in range(fm + nh, fm + 3))}월 계절성 추정"
    ykeys = [k for k in keys if qy[k] is not None]
    keys = [k for k in keys if k[0] >= 2019]
    rows = [keys[i:i + 12] for i in range(0, len(keys), 12)]
    yrows = [ykeys[i:i + 12] for i in range(0, len(ykeys), 12)]
    top = max(qv[k] for k in keys)
    bars = (f'<div class="rpc">{qchart(keys, qv, "bar", 1240, 16, "pc", 220, None, ek, note)}</div>'
            + "".join(f'<div class="row rm">{qchart(r, qv, "bar", 360, 12.5, "m", 180, top, ek, note)}</div>' for r in rows))
    yoys = (f'<div class="rpc">{qchart(ykeys, qy, "yoy", 1240, 15.5, "pc", 170, None, ek, note)}</div>'
            + "".join(f'<div class="row rm">{qchart(r, qy, "yoy", 360, 12.5, "m", 160, None, ek, note)}</div>' for r in yrows))
    en = f" · 점선 = {qlabel(ek)} 예상({note}, 자체 추정 중간값, 회사 공식 수치 아님)" if ek else ""
    sub = f'<div class="subt"><b>{esc(name)} 분기 {WORD + " " if WORD == "수출" else ""}성장률</b><span>(YoY)</span></div>'
    return card(f"{name} 분기 {WORD}액" if WORD == "수출" else f"{name} 분기 금액", f"(단위: {UNIT})", "", bars + sub + yoys, "YoY: 밖 값은 축 끝에 흰 테두리 점(라벨은 실제 값)" + en)

# ---------- 패널 U: 본인 엑셀 지표(억원, 사용자 제공) — 있을 때만 ----------
pU = ""
UM = D.get("user_m")
if UM:
    _RM2, _RL2, _RY2 = months, latest, years
    _all = sorted(set().union(*[set(v) for v in UM.values()]))
    months = _all; latest = months[-1]; years = list(range(int(months[0][:4]), int(latest[:4]) + 1))
    USER_LATEST = latest
    UNIT, DIV, WORD = "억원", 1, "금액"
    blocks = ""
    for nm in UM:
        vk = UM[nm]
        yy = {m: chg(vk.get(m), vk.get(prior(m))) for m in months}
        blocks += f'<div class="vm">{series_block(nm, vk, yy)}</div><div class="vq">{quarter_block(nm, vk, with_est=True)}</div>'
    UNIT, DIV, WORD = "mil USD", 1000, "수출"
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
        lg = '<div class="lg">' + "".join(f'<button class="lgi" data-n="{esc(n)}"><i style="background:{CDu["col"][n]}"></i>{esc(n)}</button>' for n in names) + "</div>"
        cmp_html += (f'<div class="ccard" data-lc="{esc(json.dumps(CDu, ensure_ascii=False))}"><div class="ctitle"><b>{esc(blk["title"])}</b><span class="cunit">(단위: 억 원, 분기)</span></div>{lg}'
                     f'<div class="lc" data-k="val" data-hq="300"></div><div class="subt"><b>분기 YoY</b><span>(%)</span></div><div class="lc" data-k="yoy" data-hq="210" data-nx="1"></div>'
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
<div class="vm">{series_block(CFG["name"], M, yoy, EST_M, EST_V, chg(EST_V, M.get(prior(EST_M))) if EST_M else None)}
<div class="cnote">점선 막대 = {date(EST_M) if EST_M else ""} 예상(자체 추정 5가지의 중간값, 회사 공식 수치 아님)</div></div>
<div class="vq">{quarter_block(CFG["name"], M, with_est=True)}</div>
</section>'''

# ---------- 패널 0: 카테고리 전체(전국) — 지역보다 며칠 먼저 나옴 ----------
_RM, _RL, _RY = months, latest, years
CAT = D["country_hs10"]["전체"]
months = sorted(CAT); latest = months[-1]; years = list(range(2018, int(latest[:4]) + 1))
CAT_LATEST = latest
cat_yoy = {m: chg(CAT[m], CAT.get(prior(m))) for m in months}
p0 = f'''<section class="panel" id="sec-cat"><div class="eyebrow">{esc(CFG["eyebrow0"])}</div><h2>{esc(CFG["h2_0"])}</h2>
<div class="vm">{series_block(CFG["cat_name"], CAT, cat_yoy)}</div>
<div class="vq">{quarter_block(CFG["cat_name"], CAT, with_est=True)}</div>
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
rlegend = '<div class="lg">' + "".join(f'<button class="lgi" data-n="{n}"><i style="background:{RCOL[n]}"></i>{n}</button>' for n in RNAMES) + '<button class="lgall">전체 켜기</button><button class="lgnone">전체 끄기</button></div>'
legend_html = '<div class="lg">' + "".join(f'<button class="lgi" data-n="{esc(n)}"><i style="background:{CCOL[n]}"></i>{esc(n)}</button>' for n in NAMES) + '<button class="lgall">전체 켜기</button><button class="lgnone">전체 끄기</button></div>'
p2 = f'''<section class="panel" id="sec-country"><div class="eyebrow">{esc(CFG["eyebrow2"])}</div><h2>{"권역·국가별 수출" if RDATA else "국가별 수출"}</h2>
<div class="vbar">{'<div class="vtog gtog"><button class="on" data-g="r">권역별</button><button data-g="c">국가별</button></div>' if RDATA else ''}<div class="vtog ctog"><button class="on" data-v="q">분기별</button><button data-v="m">월별</button></div><span class="vhint">버튼 눌러 권역 ↔ 국가, 분기 ↔ 월 전환</span></div>
{f'''<div id="cg-r"><div class="ccard"><div class="ctitle"><b>권역별 수출액</b><span class="cunit">(단위: mil USD)</span></div>{rlegend}<div class="lc" data-k="val" data-hq="300" data-hm="250"></div>
<div class="subt"><b>권역별 수출 성장률</b><span>(YoY)</span></div><div class="lc" data-k="yoy" data-hq="230" data-hm="210" data-nx="1"></div><div class="cnote">권역 = 미주(북·중남미) · 유럽(러시아 포함) · 아시아(중앙·남아시아 포함) · 중동(튀르키예 포함) · 기타(오세아니아·아프리카) · YoY -20% ~ +80% 구간만 크게</div></div></div>''' if RDATA else ''}
<div id="cg-c"{' style="display:none"' if RDATA else ''}><div class="ccard"><div class="ctitle"><b>국가별 수출액</b><span class="cunit">(단위: mil USD)</span></div>{legend_html}<div class="lc" data-k="val" data-hq="300" data-hm="250"></div>
<div class="subt"><b>국가별 수출 성장률</b><span>(YoY)</span></div><div class="lc" data-k="yoy" data-hq="230" data-hm="210" data-nx="1"></div><div class="cnote">YoY -20% ~ +80% 구간만 크게 · 밖 값은 축 끝에 흰 테두리 점(마우스 올리면 실제 값) · 국가별은 한 번에 크게 선적하는 달이 많아 들쭉날쭉</div></div></div>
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
             "note": [CFG["fx_note"].format(fx=fx[k]) if k in fx else "관세청 예상 ÷ 최근 4개 분기 '관세청÷매출' 비율 중간값" for k in keys3]},
       "names": [N1, N2, N3], "col": {N1: "#FFCB05", N2: "#5B9BD5", N3: "#ED7D31"}, "off": []}
def _lg(names, col, allbtn=True):
    return '<div class="lg">' + "".join(f'<button class="lgi" data-n="{esc(n)}"><i style="background:{col[n]}"></i>{esc(n)}</button>' for n in names) + ('<button class="lgall">전체 켜기</button><button class="lgnone">전체 끄기</button>' if allbtn else "") + "</div>"
_cl = _lg(CMP["names"], CMP["col"], False)
_rl = _lg([N2, N3], CMP["col"], False)
p3 = f'''<section class="panel" id="sec-cmp"><div class="eyebrow">{esc(CFG["eyebrow3"])}</div><h2>수출데이터 vs 실제 수출</h2>
<div class="ccard"><div class="ctitle"><b>분기 금액</b><span class="cunit">(단위: 억 원)</span></div>{_cl}<div class="lc" data-k="val" data-hq="340"></div>
<div class="subt"><b>분기 YoY</b><span>(%)</span></div><div class="lc" data-k="yoy" data-hq="230" data-nx="1"></div></div>
<div class="ccard"><div class="ctitle"><b>수출데이터 ÷ 실제 수출</b><span class="cunit">(%)</span></div>{_rl}<div class="lc" data-k="ratio" data-hq="300"></div>
<div class="cnote">실제 연결 수출 = 해외 법인 판매가(마진 포함)라 수출데이터보다 큼 · 실제 별도 수출 (추정) 계산 방법은 맨 아래 · {qlabel(ek) + "E = 관세청 예상치를 최근 4개 분기 비율 중간값으로 나눠 매출 추정(자체 추정, 회사 공식 수치 아님)" if ek else ""}</div></div>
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
header,main{max-width:1720px;margin:auto;padding:0 28px}
header{padding-top:10px;padding-bottom:6px;margin-bottom:0}
.brandline{display:flex;justify-content:space-between;font-size:15px;letter-spacing:.08em;color:var(--muted)}
h1{font-size:38px;line-height:1.2;letter-spacing:-1.2px;margin:6px 0 4px;display:flex;align-items:center;gap:14px}
.flag{font-size:17px;color:var(--bg);background:var(--yellow);padding:4px 10px}
.statusline{display:flex;gap:18px;flex-wrap:wrap;color:var(--muted);font-size:17px}.badge{color:var(--yellow);font-weight:700}
.panel{background:var(--panel);border:1px solid var(--line);padding:18px 22px 14px;margin-bottom:24px}
.eyebrow{color:var(--muted);font-size:15px;margin-bottom:2px}
.panel h2{font-size:26px;letter-spacing:-1px;margin:0 0 2px;border-left:5px solid var(--yellow);padding-left:14px}
.ccard{background:#121921;border:1px solid var(--line);padding:12px 14px 6px;margin-top:12px}
.ctitle{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:6px}
.ctitle b{font-size:23px;font-weight:800}.cunit{color:var(--muted);font-size:19px}
.cbadge{border:1px solid #3d6a99;color:#8cc0f0;font-size:16px;font-weight:700;padding:2px 10px;border-radius:4px}
.row{border-bottom:1px dashed #233040;padding:6px 0}.row:last-child{border-bottom:0}
.row svg{display:block;width:100%;height:auto;font-family:inherit}.row svg text{font-family:inherit}
.rm{display:none}
.ccard rect.bar:hover{fill:var(--yellow)}.slot{cursor:pointer}.slot:hover .b{fill:var(--yellow)}.slot:hover .v,.slot:hover .x{fill:var(--yellow)}.slot:hover .d{fill:var(--yellow);r:6px}.slot:hover rect[fill=transparent]{fill:#ffffff0d}.hl .b,rect.bar.hl{fill:var(--yellow)!important}.hl .v,.hl .x{fill:var(--yellow)!important}.hl .d,circle.hl{fill:var(--yellow)!important}.hl rect[fill=transparent]{fill:#ffffff12}.vh{display:none}.subh{font-size:24px;font-weight:800;margin:26px 0 10px}.tw{overflow-x:auto}table.et{border-collapse:collapse;width:100%;font-size:17px;font-variant-numeric:tabular-nums}table.et th{color:#9aa7b4;font-weight:700;text-align:right;padding:6px 10px;border-bottom:1px solid #2a3542}table.et td{text-align:right;padding:6px 10px;border-bottom:1px solid #2a3542}table.et th:first-child,table.et td:first-child,table.et th:last-child,table.et td:last-child{text-align:left}table.et td:last-child{color:#9aa7b4;font-size:15px}table.et td:nth-child(5){color:#FFCB05;font-weight:800}.hl .vh{display:inline}
.cnote{color:var(--muted);font-size:16px;margin-top:8px}
.vsticky{position:sticky;top:0;z-index:30;background:rgba(15,20,25,.95);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px);border-bottom:1px solid var(--line);margin:0 0 14px}
.vsticky h1{font-size:32px;margin:0}.vsticky .statusline{font-size:16px}.vsp{flex:1}.subt{display:flex;align-items:center;gap:10px;margin:4px 0 0}.subt b{font-size:19px;font-weight:800}.subt span{color:var(--muted);font-size:16px}
.vsticky .vbar{max-width:1720px;margin:auto;padding:8px 28px}
.vbar{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin:14px 0 4px}
.vlab{font-size:18px;font-weight:800;color:var(--yellow);letter-spacing:.02em}
.vhint{font-size:16px;color:var(--muted)}
.vtog{display:flex;gap:0;border:2px solid var(--yellow)}.vtog button{background:transparent;color:#fff;border:0;padding:8px 30px;font-size:20px;font-weight:800;font-family:inherit;cursor:pointer}.vtog button:not(.on):hover{background:#1b232c;color:var(--yellow)}.vtog button.on{background:var(--yellow);color:#0f1419;border-color:var(--yellow)}body.q .vm{display:none}body:not(.q) .vq{display:none}.lg{display:flex;flex-wrap:wrap;gap:6px;margin:4px 0 8px}.lgi,.lgall,.lgnone{background:var(--bg);color:#fff;border:1px solid var(--line);padding:8px 14px;font-size:18px;font-family:inherit;cursor:pointer;display:flex;align-items:center;gap:7px}.lgi i{width:14px;height:14px;display:inline-block;border-radius:2px}.lgi.off{opacity:.35;text-decoration:line-through}.lgall,.lgnone{color:var(--muted);font-size:14px}.lc{min-height:200px}.lc text.pl{paint-order:stroke;stroke:#121921;stroke-width:4px;stroke-linejoin:round}.ltip{position:absolute;display:none;pointer-events:none;background:#fff;color:#0f1419;padding:12px 14px;font-size:17px;min-width:190px;box-shadow:0 4px 20px #0009;z-index:5}.ltip b{display:block;margin-bottom:4px}.ltip div{display:flex;align-items:center;gap:6px;line-height:1.5}.ltip i{width:10px;height:10px;display:inline-block;border-radius:2px}.ltip span{margin-left:auto;padding-left:14px;font-weight:700}.ltip em{font-style:normal;padding-left:12px;color:#555;font-weight:700;min-width:84px;text-align:right}.back{display:inline-block;color:#9aa7b4;font-size:15px;font-weight:700;text-decoration:none;letter-spacing:0}.back:hover{color:#FFCB05}.steps{margin:18px 0 4px;padding-left:26px;font-size:19px;line-height:1.9}.steps b{color:#fff}.steps b.o{color:#ED7D31}.steps b.y{color:#FFCB05}#sec-mech svg.m{display:none}.chips{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 0}
.chip{background:var(--bg);color:#fff;border:1px solid var(--line);padding:10px 18px;font-size:18px;font-family:inherit;cursor:pointer}
.chip.on{border-color:var(--yellow);color:var(--yellow);font-weight:800}
footer{color:var(--muted);padding:18px 0 40px;font-size:15px}
.tooltip{position:fixed;pointer-events:none;background:#fff;color:#0f1419;padding:12px 16px;font-size:19px;font-weight:700;z-index:10;box-shadow:0 4px 20px #0008;display:none}
@media(max-width:900px){header,main{padding:0 16px}h1{font-size:40px}.panel{padding:20px 14px}}
@media(max-width:600px){
 .lgi,.lgall,.lgnone{padding:6px 9px;font-size:14px}.ltip{font-size:13px;min-width:140px}
 header,main{padding:0 10px}.vsticky{position:static}.vsticky h1{font-size:22px;width:100%}.vsticky .statusline{font-size:12px}.vsp{display:none}.vsticky .vbar{padding:8px 10px;gap:10px}.vtog button{padding:9px 22px;font-size:17px}.vlab{font-size:15px}.vhint{font-size:13px}header{padding-top:20px}h1{font-size:32px}.brandline{font-size:12px}.statusline{font-size:15px}
 .panel{padding:16px 8px}.panel h2{font-size:26px}.eyebrow{font-size:14px}
 .ccard{padding:12px 6px 8px}.ctitle b{font-size:20px}.cunit{font-size:15px}.cbadge{font-size:13px}
 .rpc{display:none}.rm{display:block}
 #sec-mech svg.pc{display:none}#sec-mech svg.m{display:block}.steps{font-size:15px;padding-left:20px}
 .chip{padding:8px 12px;font-size:16px}.cnote{font-size:13px}
}"""

JS = """{const tt=document.createElement('div');tt.className='tooltip';document.body.appendChild(tt);
const show=(x,y,t)=>{tt.textContent=t;tt.style.display='block';tt.style.whiteSpace='nowrap';tt.style.left='0px';const w=tt.offsetWidth,cw=document.documentElement.clientWidth;tt.style.left=(x+14+w>cw-8?Math.max(4,x-14-w):x+14)+'px';tt.style.top=Math.max(5,y-52)+'px'};
let HL=[];const link=t=>{HL.forEach(x=>x.classList.remove('hl'));HL=[];const k=t.dataset.k,c=t.closest('.ccard');if(!k||!c)return t.dataset.tip;HL=[...c.querySelectorAll('[data-k="'+k+'"]')];HL.forEach(x=>x.classList.add('hl'));const v=HL.find(x=>!x.dataset.y),y=HL.find(x=>x.dataset.y);return (v?v.dataset.tip:t.dataset.tip.split(' · ')[0])+(y?' · YoY '+y.dataset.y:'')};document.addEventListener('mousemove',e=>{const t=e.target.closest&&e.target.closest('[data-tip]');if(!t){tt.style.display='none';HL.forEach(x=>x.classList.remove('hl'));HL=[];return}show(e.clientX,e.clientY,link(t))});
document.addEventListener('touchstart',e=>{const t=e.target.closest&&e.target.closest('[data-tip]');if(!t){tt.style.display='none';return}const p=e.touches[0];show(p.clientX,p.clientY,link(t))},{passive:true});
document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(x=>x.classList.toggle('on',x===b));document.body.classList.toggle('q',b.dataset.v==='q')}));document.querySelectorAll('.chip').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(b=>b.addEventListener('click',()=>{document.querySelectorAll('.vtog:not(.ctog):not(.gtog) button').forEach(x=>x.classList.toggle('on',x===b));document.body.classList.toggle('q',b.dataset.v==='q')}));document.querySelectorAll('.chip').forEach(x=>x.classList.toggle('on',x===b));document.querySelectorAll('.cpane').forEach(p=>p.hidden=p.dataset.c!==b.dataset.c)}));}"""

LJS = 'function LC(root,CD,CV){const on={};CD.names.forEach(n=>on[n]=!CD.off.includes(n));\nconst fmtN=(v,d)=>{if(v==null)return \'—\';if(d>0&&Math.abs(v)>=9.95)d=0;return v.toLocaleString(\'ko-KR\',{minimumFractionDigits:d,maximumFractionDigits:d})};\nfunction nice(lo,hi){const span=hi-lo||1,raw=span/5,mag=Math.pow(10,Math.floor(Math.log10(raw)));const st=[1,2,2.5,5,10].map(s=>s*mag).find(s=>s>=raw);return {lo:Math.floor(lo/st)*st,hi:Math.ceil(hi/st)*st,st}}\nfunction draw(el){const view=CV,D=CD[view],kind=el.dataset.k,pct=kind!==\'val\',suf=pct?\'%\':\'\';\n const W=el.clientWidth;if(!W)return;const q=view===\'q\';const mob=W<600,nx=!!el.dataset.nx&&!mob,H=mob?(q?440:330):(+(q?el.dataset.hq:el.dataset.hm)||(q?660:460)),L=mob?46:72,R=q?(mob?12:24):(mob?56:80),T=34,B=nx?14:(q?(mob?50:60):(mob?32:40));const pw=W-L-R,ph=H-T-B,n=D.x.length;\n const src=kind===\'val\'?D.s:(kind===\'yoy\'?D.y:D.r);const names=CD.names.filter(x=>on[x]&&src[x]);const ser={};names.forEach(x=>ser[x]=src[x].map(v=>v==null?null:(kind===\'val\'?v/D.div:v)));\n let lo=0,hi=1;const all=names.flatMap(x=>ser[x]).filter(v=>v!=null);\n if(kind===\'val\'||kind===\'ratio\'){hi=Math.max(1,...all)}else{lo=-20;hi=80}\n const t=kind===\'yoy\'?{lo:-20,hi:80,st:20}:nice(lo,hi*1.06);const cl=v=>Math.max(t.lo,Math.min(t.hi,v));const tdg=t.st<1?1:0;\n const X=i=>L+pw*(n===1?.5:i/(n-1)),Y=v=>T+ph-ph*(cl(v)-t.lo)/(t.hi-t.lo);\n let s=`<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" style="display:block;font-family:inherit">`;\n for(let v=t.lo;v<=t.hi+1e-9;v+=t.st){s+=`<line x1="${L}" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}" stroke="${Math.abs(v)<1e-9?\'#5f6b77\':\'#2a3542\'}"/><text x="${L-8}" y="${Y(v)+5}" text-anchor="end" font-size="${mob?12:15}" fill="#9aa7b4">${fmtN(v,tdg)}${suf}</text>`}\n if(!q)D.x.forEach((x0,i)=>{if(i&&/ (4|7|10)월/.test(x0)){const x=X(i)-pw/(n-1)/2;s+=`<line x1="${x}" x2="${x}" y1="${T}" y2="${H-B}" stroke="#5a6673" stroke-dasharray="3 4"/>`}});\n D.yr.forEach((y,i)=>{if(!y)return;const x=q?X(i)-pw/(n-1)/2:X(i);if(i)s+=`<line x1="${x}" x2="${x}" y1="${T}" y2="${H-4}" stroke="#46525f"/>`;\n  if(q){s+=`<text x="${x+4}" y="${T-12}" font-size="${mob?13:17}" font-weight="800" fill="#fff">${y}</text>`}\n  else if(!nx&&(!mob||(+y)%2===0))s+=`<text x="${x+4}" y="${H-B+20}" font-size="${mob?13:17}" font-weight="700" fill="#9aa7b4">${y}</text>`});\n if(q&&!nx)D.x.forEach((lab,i)=>{if(mob&&i%2&&i!==n-1)return;const e=/E$/.test(lab);s+=`<text transform="translate(${X(i)+4},${T+ph+8}) rotate(-90)" text-anchor="end" font-size="${mob?11.5:14}" fill="${e?\'#FFCB05\':(i===n-1?\'#fff\':\'#9aa7b4\')}" font-weight="${i===n-1||e?800:400}">${lab}</text>`});\n const ends=[],boxes=[];const fs=mob?12.5:16;const dg=pct?0:(D.dg??1);\n const hit=b=>boxes.some(o=>b.x1<o.x2&&b.x2>o.x1&&b.y1<o.y2&&b.y2>o.y1);\n names.forEach((nm,k)=>{const c=CD.col[nm];let d=\'\';ser[nm].forEach((v,i)=>{if(v==null){return}d+=(d?\'L\':\'M\')+X(i).toFixed(1)+\',\'+Y(v).toFixed(1)});\n  s+=`<path d="${d}" fill="none" stroke="${c}" stroke-width="${k===0?3:2.4}" stroke-linejoin="round"/>`;\n  if(q){ser[nm].forEach((v,i)=>{if(v==null)return;const e=/E$/.test(D.x[i]);const ot=v>t.hi||v<t.lo;s+=`<circle cx="${X(i)}" cy="${Y(v)}" r="${e?5:ot?4.5:3.6}" fill="${e?\'#121921\':c}" stroke="${e?c:ot?\'#fff\':\'none\'}" stroke-width="2"/>`})}\n  const li=ser[nm].length-1,v=ser[nm][li];if(!q&&v!=null){s+=`<circle cx="${X(li)}" cy="${Y(v)}" r="4.5" fill="${c}"/>`;ends.push({c,v,y:Y(v)})}\n });\n if(q){\n  names.forEach(nm=>{const a=ser[nm];for(let i=0;i<a.length;i++){if(a[i]==null)continue;const x0=X(i),y0=Y(a[i]);boxes.push({x1:x0-4,x2:x0+4,y1:y0-4,y2:y0+4});\n    if(i+1<a.length&&a[i+1]!=null){const x1=X(i+1),y1=Y(a[i+1]);for(let t=.1;t<1;t+=.1){const x=x0+(x1-x0)*t,y=y0+(y1-y0)*t;boxes.push({x1:x-1.5,x2:x+1.5,y1:y-1.5,y2:y+1.5})}}}});\n  names.forEach(nm=>{const c=CD.col[nm];ser[nm].forEach((v,i)=>{if(v==null)return;if(v>t.hi||v<t.lo)return;const tx=fmtN(v,dg)+suf,w=tx.length*fs*.6+4,x=Math.max(X(i),L+w/2+2),y=Y(v);\n   const cand=[];for(const off of [7,15,24]){cand.push({x1:x-w/2,x2:x+w/2,y1:y-off-fs,y2:y-off},{x1:x-w/2,x2:x+w/2,y1:y+off,y2:y+off+fs})}\n   const b=cand.find(o=>!hit(o)&&o.y1>T-2&&o.y2<T+ph+2&&o.x2<W);if(!b)return;boxes.push(b);\n   s+=`<text class="pl" x="${x}" y="${b.y2-2}" text-anchor="middle" font-size="${fs}" font-weight="800" fill="${c}">${tx}</text>`})})}\n ends.sort((a,b)=>a.y-b.y);for(let k=1;k<ends.length;k++){if(ends[k].y-ends[k-1].y<17)ends[k].y=ends[k-1].y+17}\n ends.forEach(e=>{s+=`<text x="${W-R+8}" y="${e.y+5}" font-size="${mob?13:16}" font-weight="800" fill="${e.c}">${fmtN(e.v,dg)}${suf}</text>`});\n s+=`<g class="hv"></g><rect class="ov" x="${L}" y="${T-20}" width="${pw}" height="${ph+20}" fill="transparent"/></svg><div class="ltip"></div>`;\n el.innerHTML=s;el.style.position=\'relative\';\n const ov=el.querySelector(\'.ov\'),hv=el.querySelector(\'.hv\'),tip=el.querySelector(\'.ltip\');\n el.__hl=i=>{const x=X(i);let g=`<line x1="${x}" x2="${x}" y1="${T}" y2="${T+ph}" stroke="#FFCB05" stroke-dasharray="3 3"/>`;\n  const rows=names.map(nm=>({nm,v:ser[nm][i]})).filter(o=>o.v!=null).sort((a,b)=>b.v-a.v);let ly=-99;\n  const lab=[];rows.forEach(o=>{const c=CD.col[o.nm],yy=Y(o.v);g+=`<circle cx="${x}" cy="${yy}" r="6.5" fill="${c}" stroke="#fff" stroke-width="2.2"/>`;let ty=yy+5;if(lab.length&&ty-lab[lab.length-1]<fs+9)ty=lab[lab.length-1]+fs+9;lab.push(ty);const tx=fmtN(o.v,dg)+suf,bw=tx.length*(fs+1)*.62+12,right=x+bw+16<W-R,bx=right?x+11:x-11-bw;g+=`<rect x="${bx}" y="${ty-fs-1}" width="${bw}" height="${fs+8}" rx="3" fill="#0f1419" stroke="${c}" stroke-width="1.5"/><text x="${bx+bw/2}" y="${ty+2}" text-anchor="middle" font-size="${fs+1}" font-weight="800" fill="${c}">${tx}</text>`});hv.innerHTML=g};\n el.__clr=()=>{hv.innerHTML=\'\'};\n const sib=()=>{const c=el.closest(\'.ccard\');return c?[...c.querySelectorAll(\'.lc\')]:[el]};\n const move=(cx,cy)=>{const r=el.getBoundingClientRect();const i=Math.max(0,Math.min(n-1,Math.round((cx-r.left-L)/pw*(n-1))));\n  sib().forEach(e=>e.__hl&&e.__hl(i));\n  const rows=names.map(nm=>({nm,v:ser[nm][i],s:D.s[nm]?D.s[nm][i]:null,y:D.y&&D.y[nm]?D.y[nm][i]:null})).filter(o=>o.v!=null).sort((a,b)=>b.v-a.v);\n  const both=kind!==\'ratio\';\n  tip.innerHTML=`<b>${D.full[i]}</b>`+rows.map(o=>`<div><i style="background:${CD.col[o.nm]}"></i>${o.nm}<span>${both?(o.s==null?\'—\':fmtN(o.s/D.div,D.dg??1)+\' \'+D.unit):fmtN(o.v,dg)+\'%\'}</span>${both?`<em>YoY ${o.y==null?\'—\':fmtN(o.y,0)+\'%\'}</em>`:\'\'}</div>`).join(\'\')+(D.note&&D.note[i]?`<div style="color:#666;font-size:12px">${D.note[i]}</div>`:\'\');\n  tip.style.display=\'block\';const tw=tip.offsetWidth;let lx=cx-r.left+16;if(lx+tw>W)lx=cx-r.left-tw-16;tip.style.left=Math.max(0,lx)+\'px\';tip.style.top=Math.max(0,cy-r.top-40)+\'px\'};\n ov.addEventListener(\'mousemove\',e=>move(e.clientX,e.clientY));ov.addEventListener(\'mouseleave\',()=>{sib().forEach(e=>e.__clr&&e.__clr());tip.style.display=\'none\'});\n ov.addEventListener(\'touchstart\',e=>{const p=e.touches[0];move(p.clientX,p.clientY)},{passive:true});ov.addEventListener(\'touchmove\',e=>{const p=e.touches[0];move(p.clientX,p.clientY)},{passive:true});\n}\nconst charts=[...root.querySelectorAll(\'.lc\')];const redraw=()=>charts.forEach(draw);\nconst syncLg=()=>root.querySelectorAll(\'.lgi\').forEach(b=>b.classList.toggle(\'off\',!on[b.dataset.n]));\nroot.querySelectorAll(\'.lgi\').forEach(b=>b.addEventListener(\'click\',()=>{on[b.dataset.n]=!on[b.dataset.n];syncLg();redraw()}));\nroot.querySelectorAll(\'.lgall\').forEach(b=>b.addEventListener(\'click\',()=>{CD.names.forEach(n=>on[n]=true);syncLg();redraw()}));\nroot.querySelectorAll(\'.lgnone\').forEach(b=>b.addEventListener(\'click\',()=>{CD.names.forEach(n=>on[n]=false);syncLg();redraw()}));\nconst sec=root.closest(\'section\')||root;sec.querySelectorAll(\'.ctog button\').forEach(b=>b.addEventListener(\'click\',()=>{CV=b.dataset.v;sec.querySelectorAll(\'.ctog button\').forEach(x=>x.classList.toggle(\'on\',x.dataset.v===CV));redraw()}));\nsyncLg();redraw();(window.__lcr=window.__lcr||[]).push(redraw);let rt;new ResizeObserver(()=>{clearTimeout(rt);rt=setTimeout(redraw,80)}).observe(document.body);}\nLC(document.getElementById(\'cg-c\'),__CDATA__,\'q\');\ndocument.querySelectorAll(\'[data-lc]\').forEach(el=>LC(el,JSON.parse(el.dataset.lc),\'q\'));\nif(document.getElementById(\'cg-r\'))LC(document.getElementById(\'cg-r\'),__RDATA__,\'q\');\ndocument.querySelectorAll(\'.gtog button\').forEach(b=>b.addEventListener(\'click\',()=>{document.querySelectorAll(\'.gtog button\').forEach(x=>x.classList.toggle(\'on\',x===b));const r=b.dataset.g===\'r\';document.getElementById(\'cg-r\').style.display=r?\'\':\'none\';document.getElementById(\'cg-c\').style.display=r?\'none\':\'\';(window.__lcr||[]).forEach(f=>f())}));\nLC(document.getElementById(\'sec-cmp\'),__CMP__,\'q\');\n'.replace('__CDATA__', json.dumps(CDATA, ensure_ascii=False)).replace('__CMP__', json.dumps(CMP, ensure_ascii=False)).replace('__RDATA__', json.dumps(RDATA, ensure_ascii=False))

page = f'''<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{esc(CFG["title"])}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=42dot+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet"><style>{CSS}</style></head><body>
<header><div class="brandline"><a class="back" href="../">← 수출사무라이</a><a href="https://tradedata.go.kr/cts/index.do" target="_blank" rel="noopener">관세청 수출입무역통계 ↗</a></div></header><div class="vsticky"><div class="vbar"><h1>{esc(CFG["title"])}<span class="flag">KR</span></h1><div class="statusline"><span class="badge">● 최신: {"엑셀 " + date(USER_LATEST) + " · " if UM else ""}지역 {date(latest)} · 전국 {date(CAT_LATEST)}</span><span>업데이트 {esc(D["updated"])}</span></div><span class="vsp"></span><span class="vlab">보기</span><div class="vtog"><button class="on" data-v="m">월별</button><button data-v="q">분기별</button></div></div></div>
<main>{pU}{p1}{p0}{p3}{p2}{p4}<footer>{esc(CFG["footer"])}</footer></main>
<script>{JS}</script><script>{LJS}</script></body></html>'''

# 다음 업데이트용: 데이터와 생성기를 페이지 안에 base64로 같이 넣어 둠
_b = lambda t: base64.b64encode(t.encode("utf-8")).decode()
embed = (f'<script type="text/plain" id="src-data-json">{_b(json.dumps(D, ensure_ascii=False, indent=1))}</script>'
         f'<script type="text/plain" id="src-build-py">{_b(open(os.path.abspath(__file__), encoding="utf-8").read())}</script>')
page = page.replace("</body></html>", embed + "</body></html>")
open(out, "w", encoding="utf-8").write(page)
print("written", out, len(page))
