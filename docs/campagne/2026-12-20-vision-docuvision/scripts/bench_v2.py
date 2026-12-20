import base64, json, os, re, sys, time, io
from pathlib import Path
import requests
DS = Path(r"C:\temp\claude\s\949873792436\scratchpad\vision\ds")
GT = json.load(open(r"D:\repos\apcore\test-invoices\ground-truth.json", encoding="utf-8"))
FIELDS = ["supplierName","supplierVat","invoiceNumber","invoiceDate","netAmount","taxAmount","totalAmount","currency","clientVat"]
URL = os.environ.get("VBENCH_URL", "http://127.0.0.1:8093/v1/chat/completions")
PROMPT = Path(os.environ["PROMPT_FILE"]).read_text(encoding="utf-8")
def extract(text):
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text or "", re.DOTALL)
    s = m.group(1) if m else None
    if not s:
        a = (text or "").find("{")
        if a < 0: return None
        d = 0
        for i in range(a, len(text)):
            d += (text[i] == "{") - (text[i] == "}")
            if d == 0: s = text[a:i+1]; break
    try: return json.loads(s)
    except Exception: return None
def norm(s):
    return (str(s) if s is not None else "").strip().replace(" ", "").lower()
def run(inv):
    img = "data:image/jpeg;base64," + base64.b64encode((DS / (inv["id"] + ".jpg")).read_bytes()).decode()
    payload = {"model": "x", "messages": [{"role": "user", "content": [{"type": "text", "text": PROMPT}, {"type": "image_url", "image_url": {"url": img}}]}], "max_tokens": 2048, "temperature": 0.1, "seed": 42}
    t0 = time.time()
    try:
        r = requests.post(URL, json=payload, timeout=1200); text = r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        return {"id": inv["id"], "error": str(e), "dt": round(time.time()-t0,1)}
    parsed = extract(text) or {}
    exp = inv["expected"]; detail = {}; ok = 0
    for f in FIELDS:
        if f not in exp: continue
        g = parsed.get(f); good = norm(g) == norm(exp[f])
        if f in ("netAmount","taxAmount","totalAmount") and not good:
            try: good = abs(float(str(g).replace(",", ".")) - float(exp[f])) < 0.005
            except Exception: pass
        ok += good; detail[f] = {"ok": good, "got": g, "exp": exp[f]}
    return {"id": inv["id"], "score": ok, "of": len(detail), "dt": round(time.time()-t0,1), "fields": detail, "raw": text[:400] if not parsed else None}
label = sys.argv[1]
res = [run(i) for i in GT["invoices"]]
tot = sum(r.get("score",0) for r in res); of = sum(r.get("of",0) for r in res)
out = []
for r in res:
    if "error" in r: out.append(f"{r['id']} ERROR {r['error']}"); continue
    out.append(f"{r['id']} {r['score']}/{r['of']} ({r['dt']}s)")
    for f, d in r["fields"].items():
        if not d["ok"]: out.append(f"   x {f}: got={d['got']!r} exp={d['exp']!r}")
out.append(f"TOTAL {tot}/{of}")
Path(f"{label}.out").write_text("\n".join(out), encoding="utf-8")
Path(f"{label}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
print("\n".join(out))
