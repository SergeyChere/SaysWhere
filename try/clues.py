"""Whether what nobody has stands in the lists of other papers: of Europe PMC, which searches in them, and of those that Crossref has on
the same subject; goes away."""
import concurrent.futures, json, re, subprocess, time, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import quote, urlencode
ROOT = Path(__file__).resolve().parents[1]

OUT = Path("/tmp/said"); OUT.mkdir(exist_ok=True); started = time.monotonic()
AGENT = {"User-Agent": "SaysWhere/0.2 (+https://github.com/SergeyChere/SaysWhere)"}
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
def push(what):
    (OUT / "stage.txt").write_text(f"{what} after {(time.monotonic() - started) / 60:.1f} min\n")
    subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'Clues' && git push -q -f \"$PUSH\" HEAD:refs/bench/clues"], check=False)
def ask(url, timeout=120):
    for wait in (5, 20, 60, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=timeout) as answer:
                return json.loads(answer.read())
        except urllib.error.HTTPError as error:
            said = f"HTTP {error.code}"
            if error.code in (400, 404): return {"error": said}
        except Exception as error:
            said = f"{type(error).__name__}: {error}"[:200]
        time.sleep(wait)
    return {"error": said}
def alike(title, text):
    want = set(re.findall(r"[^\W_]{3,}", title.lower())); have = set(re.findall(r"[^\W_]{3,}", text.lower()))
    return len(want & have) / len(want) if want else 0
def in_lists(one):
    said = one["title"].split(); out = {}
    asks = {"whole": f'REF:"{" ".join(said)}"'}
    if len(said) >= 8: asks["halves"] = f'REF:"{" ".join(said[:(len(said) + 1) // 2])}" AND REF:"{" ".join(said[(len(said) + 1) // 2:])}"'
    for name, query in asks.items():
        got = ask(f"{EPMC}/search?{urlencode({'query': query, 'resultType': 'lite', 'format': 'json', 'pageSize': '25', 'sort': 'P_PDATE_D asc'})}")
        out[name] = {"hits": got.get("hitCount"), "error": got.get("error"), "items": [{k: r.get(k) for k in ("id", "source", "pmcid", "doi", "title", "authorString", "pubYear")} for r in (got.get("resultList") or {}).get("result") or []]}
        if out[name]["hits"]: break
    found = next((v["items"] for v in out.values() if v["items"]), [])
    for r in found[:3]:
        got = ask(f"{EPMC}/{r['source']}/{r['id']}/references?format=json&pageSize=1000"); refs = (got.get("referenceList") or {}).get("reference") or []
        r["listed"] = [x for x in refs if alike(one["title"], json.dumps(x, ensure_ascii=False)) >= 0.7][:3]; r["of"] = len(refs)
    return out
def on_the_subject(one):
    params = {"query.bibliographic": one["title"], "filter": "has-references:true" + (f",from-pub-date:{one['year']}" if one["year"] else ""), "rows": "100", "select": "DOI,title,reference,issued,author"}
    began = time.monotonic(); got = ask("https://api.crossref.org/works?" + urlencode(params, quote_via=quote)); out = []
    items = (got.get("message") or {}).get("items") or []
    for w in items:
        for r in w.get("reference") or []:
            text = " ".join(str(r.get(k) or "") for k in ("unstructured", "article-title", "volume-title", "series-title", "journal-title"))
            if alike(one["title"], text) >= 0.6: out.append({"doi": w.get("DOI"), "title": (w.get("title") or [""])[0], "by": [a.get("family") for a in w.get("author") or []][:4], "year": ((w.get("issued") or {}).get("date-parts") or [[None]])[0][0], "reference": r})
    time.sleep(0.5)
    return {"works": len(items), "references": sum(len(w.get("reference") or []) for w in items), "seconds": round(time.monotonic() - began, 1), "found": out, "error": got.get("error")}
rows = [one for one in json.loads((ROOT / "try" / "clues_list.json").read_text()) if len(one["title"].split()) > 3]
with concurrent.futures.ThreadPoolExecutor(4) as pool: said = list(pool.map(in_lists, rows))
for one, got in zip(rows, said): one["epmc"] = got
(OUT / "clues.json").write_text(json.dumps(rows, ensure_ascii=False)); push("Europe PMC")
for n, one in enumerate(rows, 1):
    one["crossref"] = on_the_subject(one)
    if n % 20 == 0 or n == len(rows): (OUT / "clues.json").write_text(json.dumps(rows, ensure_ascii=False)); push(f"Crossref {n} of {len(rows)}")
push("all")
