"""How the papers that Europe PMC can search give what nobody has, in their own lists; goes away."""
import concurrent.futures, json, subprocess, sys, time, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from sayswhere.compare import closest  # noqa: E402
from sayswhere.entries import whole  # noqa: E402
from sayswhere.paper import cited, name_of, parsed_xml  # noqa: E402
OUT = Path("/tmp/said"); OUT.mkdir(exist_ok=True); started = time.monotonic()
AGENT = {"User-Agent": "SaysWhere/0.2 (+https://github.com/SergeyChere/SaysWhere)"}
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
def ask(url, accept="application/json"):
    for wait in (3, 10, 30, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**AGENT, "Accept": accept}), timeout=90) as answer: return answer.read()
        except urllib.error.HTTPError as error:
            if error.code in (400, 404): return b""
        except Exception: pass
        time.sleep(wait)
    return b""
def look(one):
    began = time.monotonic()
    said = f'REF:"{one["title"]}"'
    for name, sort in (("first", "FIRST_PDATE_D asc"), ("print", "P_PDATE_D asc")):
        got = json.loads(ask(f"{EPMC}/search?{urlencode({'query': said, 'resultType': 'lite', 'format': 'json', 'pageSize': '10', 'sort': sort})}") or b"{}")
        one[name] = {"hits": got.get("hitCount"), "items": [{k: r.get(k) for k in ("id", "source", "pmcid", "doi", "title", "authorString", "pubYear", "firstPublicationDate", "isOpenAccess", "inEPMC", "inPMC", "hasReferences")} for r in (got.get("resultList") or {}).get("result") or []]}
    one["search_seconds"] = round(time.monotonic() - began, 1); one["lists"] = []
    for r in [r for r in one["first"]["items"] if r.get("pmcid")][:4]:
        began = time.monotonic(); body = ask(f"{EPMC}/{r['pmcid']}/fullTextXML", "application/xml"); found, count = [], 0
        try:
            for place in parsed_xml(body).iter() if body else ():
                if name_of(place) == "ref-list":
                    for ref in place:
                        if name_of(ref) == "ref":
                            count += 1; record = cited(ref); text = " ".join(filter(None, (record["said"], record["title"])))
                            if whole(one["title"], text) or closest(one["title"], text)[0] >= 0.8: found.append({"record": record, "xml": ElementTree.tostring(ref, encoding="unicode")[:3000]})
        except Exception as error: found.append({"error": f"{type(error).__name__}: {error}"[:200]})
        one["lists"].append({"of": r["pmcid"], "open": r.get("isOpenAccess"), "date": r.get("firstPublicationDate"), "bytes": len(body), "refs": count, "found": found, "seconds": round(time.monotonic() - began, 1)})
    return one
rows = [one for one in json.loads((ROOT / "try" / "clues_list.json").read_text()) if len(one["title"].split()) > 2]
with concurrent.futures.ThreadPoolExecutor(4) as pool: rows = list(pool.map(look, rows))
(OUT / "witness.json").write_text(json.dumps(rows, ensure_ascii=False))
subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'How others cite it' && git push -q -f \"$PUSH\" HEAD:refs/bench/witness"], check=True)
print(f"{(time.monotonic() - started) / 60:.1f} min")
