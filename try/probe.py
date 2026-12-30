"""What Crossref and Europe PMC say of a journal and a year; goes away."""
import json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
AGENT = {"User-Agent": "SaysWhere/0.2 (+https://github.com/SergeyChere/sayswhere)"}
def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as answer: return answer.status, json.load(answer)
    except urllib.error.HTTPError as error: return error.code, {}
    except Exception as error: return 0, {"error": repr(error)}
names = ["Nature Climate Change", "American Journal of Sociology", "The Gerontologist", "Gerontologist", "J Nucl Med", "Journal of Nuclear Medicine", "Zap. Nauchn. Semin. LOMI", "Freedom", "Tekniikan Waiheita", "Science", "Journal of Biological Chemistry",
         "J. Biol. Chem.", "Chinese Journal of Environmental Engineering", "Journal of Machine Learning Research", "Harvard Business Review", "Journal of Affective Disorders", "Computers & Education", "Child Development", "Freedom Review", "Sov. Phys. JETP"]
out = {}
for name in names:
    status, data = get("https://api.crossref.org/journals?" + urllib.parse.urlencode({"query": name, "rows": 4}))
    items = (data.get("message") or {}).get("items") or []
    out["crossref " + name] = [status, (data.get("message") or {}).get("total-results"), [{"title": one.get("title"), "ISSN": one.get("ISSN"), "counts": one.get("counts"), "years": sorted((one.get("breakdowns") or {}).get("dois-by-issued-year") or [])[-45:], "keys": sorted(one) if name == names[0] else None} for one in items]]
    time.sleep(1.1)
    for year in (1996, 2002, 2015):
        status, data = get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({"query": f'JOURNAL:"{name}" AND PUB_YEAR:{year}', "resultType": "lite", "format": "json", "pageSize": 1}))
        first = next(iter((data.get("resultList") or {}).get("result") or []), {})
        out[f"europepmc {name} {year}"] = [status, data.get("hitCount"), first.get("journalTitle"), first.get("pubYear"), first.get("source")]
        time.sleep(0.5)
(OUT / "probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
subprocess.run(["sh", "-c", f"cd {OUT} && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:refs/bench/probe"], check=True)
