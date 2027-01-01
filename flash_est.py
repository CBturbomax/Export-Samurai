"""이번 달 예상치를 1~10일·1~20일·월 전체 잠정 수출(flash.json)로 계산한다. build.py 가 부른다.

회사 data.json 에 "flash": {"key": "라면"} 가 있는 회사만 쓴다(지금은 삼양식품). "flash_nat" 은 전국 차트에만(파마리서치: 화장품).
  전국 한 달 = 잠정 누계 ÷ (지난 영업일 ÷ 그달 영업일) ÷ 최근 12개월 치우침(중간값)
  회사 한 달 = 전국 한 달 × 잠정→확정 배율(최근 6개월 중간값) × 최근 3개월 회사 비중
  1~10일만 나왔을 땐 들쭉날쭉해서 기존 방식(old)과 반씩 섞는다.
시험(25년 4월~26년 11월 20개월, 그때 알 수 있던 숫자만 씀) 평균 오차:
  기존 8.9% → 1~10일 6.0% → 1~20일 5.2% → 월 전체 4.3%   (python3 flash_est.py 로 다시 볼 수 있음)
숫자가 없거나 공휴일 표(flash.json holidays, ~2030년) 밖이면 None → build.py 는 기존 방식을 쓴다.
"""
import calendar, datetime, json, os, statistics as st

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flash.json")

def load(path=PATH):
    return json.load(open(path, encoding="utf-8"))

def add_m(m, k):
    n = int(m[:4]) * 12 + int(m[5:]) - 1 + k
    return f"{n // 12}-{n % 12 + 1:02d}"

def workdays(m, last, hol):
    """그달 1일~last일 평일 수(공휴일 뺌) — 증권사 '영업일수'와 같은 방식."""
    y, mo = int(m[:4]), int(m[5:])
    n = min(last, calendar.monthrange(y, mo)[1])
    return sum(1 for d in range(1, n + 1)
               if datetime.date(y, mo, d).weekday() < 5 and f"{m}-{d:02d}" not in hol)

def national(fl, m, stage):
    """잠정 기준 전국 한 달치(천 달러)."""
    d, full, hol = fl[str(stage)], fl["30"], fl["_hol"]
    if stage == 30: return full[m]
    frac = lambda k: workdays(k, stage, hol) / workdays(k, 31, hol)
    past = [k for k in (add_m(m, -i) for i in range(1, 13)) if k in d and k in full]
    if len(past) < 6 or not workdays(m, stage, hol): return None
    return d[m] / (frac(m) * st.median(d[k] / full[k] / frac(k) for k in past))

def compute_nat(fl, N, m, stage):
    """확정 통계 기준 전국 한 달치(천 달러)."""
    nat = national(fl, m, stage)
    r = [N[k] / fl["30"][k] for k in (add_m(m, -i) for i in range(1, 7)) if N.get(k) and fl["30"].get(k)]
    return nat * st.median(r) if nat and len(r) >= 3 else None

def compute(fl, M, N, m, stage, old):
    nat = compute_nat(fl, N, m, stage)
    l3 = [add_m(m, -i) for i in (1, 2, 3)]
    if not nat or any(not M.get(k) or not N.get(k) for k in l3): return None
    v = nat * sum(M[k] for k in l3) / sum(N[k] for k in l3)
    if stage == 10 and old: v = (v + old) / 2
    return round(v), round(nat)

def prepare(data, key):
    if not data.get(key) or not data.get("holidays"): return None
    return dict(data[key], _hol=set(data["holidays"]))

def estimate(D, M, m, old):
    """{'v': 회사 예상, 'nat': 전국 예상, 'src': '12월 1~20일 전국 라면 수출', 'updated': 날짜} 또는 None."""
    key = (D.get("flash") or {}).get("key")
    if not key or not os.path.exists(PATH): return None
    data = load()
    fl = prepare(data, key)
    if not fl or m[:4] > max(fl["_hol"])[:4]: return None
    for stage, word in ((30, "전체"), (20, "1~20일"), (10, "1~10일")):
        if fl[str(stage)].get(m):
            r = compute(fl, M, D["country_hs10"]["전체"], m, stage, old)
            if r:
                return {"v": r[0], "nat": r[1], "stage": stage, "src": f"{int(m[5:])}월 {word} 전국 {key} 수출", "updated": data["updated"]}
    return None

def estimate_nat(D):
    """전국 차트의 다음 달 예상. 전국 확정치가 회사(지역)보다 며칠 먼저 나와서 달을 따로 센다. {'m','v','stage','src'} 또는 None."""
    key = (D.get("flash") or D.get("flash_nat") or {}).get("key")      # flash_nat: 전국 차트에만 쓴다(회사 수출과는 상관이 약한 품목)
    if not key or not os.path.exists(PATH): return None
    fl, N = prepare(load(), key), D["country_hs10"]["전체"]
    m = add_m(max(N), 1)
    if not fl or m[:4] > max(fl["_hol"])[:4]: return None
    for stage, word in ((30, "전체"), (20, "1~20일"), (10, "1~10일")):
        v = compute_nat(fl, N, m, stage) if fl[str(stage)].get(m) else None
        if v: return {"m": m, "v": round(v), "stage": stage, "src": f"{int(m[5:])}월 {word} 전국 {key} 수출"}
    return None

if __name__ == "__main__":   # 과거에 얼마나 맞았나
    D = json.load(open(os.path.join(os.path.dirname(PATH), "samyang", "data.json"), encoding="utf-8"))
    ser = D["series"]; N = D["country_hs10"]["전체"]
    M = {k: sum(v.get(k, 0) for v in ser.values()) for k in N}
    fl = prepare(load(), "라면")
    test = [m for m in sorted(M) if m >= "2025-04"]
    for stage in (20, 30):
        e = []
        for m in test:
            r = compute(fl, M, N, m, stage, None) if fl[str(stage)].get(m) else None
            if r: e.append((r[0] / M[m] - 1) * 100)
        print(stage, "n", len(e), "평균 오차 %.1f%%" % (sum(map(abs, e)) / len(e)), "가장 큰 오차 %.0f%%" % max(map(abs, e)))
    for stage in (10, 20, 30):
        e = [(compute_nat(fl, N, m, stage) / N[m] - 1) * 100 for m in test if fl[str(stage)].get(m) and compute_nat(fl, N, m, stage)]
        print("전국", stage, "n", len(e), "평균 오차 %.1f%%" % (sum(map(abs, e)) / len(e)), "가장 큰 오차 %.0f%%" % max(map(abs, e)))
