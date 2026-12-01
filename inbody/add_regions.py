# usage: python3 add_regions.py <data.json> <regions.py>  — R(권역→월별 천달러, 2018-01부터) 를 data.json "region_hs"에 넣음
import json, sys, importlib.util
spec = importlib.util.spec_from_file_location("r", sys.argv[2]); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
d = json.load(open(sys.argv[1], encoding="utf-8"))
def months(n, y=2018, m=1):
    out = []
    for _ in range(n):
        out.append(f"{y}-{m:02d}"); m += 1
        if m == 13: y += 1; m = 1
    return out
d["region_hs"] = {r: dict(zip(months(len(v)), v)) for r, v in mod.R.items()}
d["region_map"] = mod.MAP if hasattr(mod, "MAP") else d.get("region_map")
json.dump(d, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print({r: len(v) for r, v in d["region_hs"].items()})
