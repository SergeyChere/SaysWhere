"""Lists of the papers of a journal and a year, and what DBLP says of titles; goes away."""
import json, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
AGENT = {"User-Agent": "SaysWhere/0.2 (+https://github.com/SergeyChere/sayswhere)"}
def get(url):
    started = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=90) as answer: body = answer.read(); status, kind = answer.status, answer.headers.get("content-type")
    except urllib.error.HTTPError as error: body, status, kind = error.read()[:300], error.code, str(dict(error.headers))[:600]
    except Exception as error: body, status, kind = repr(error).encode(), 0, ""
    try: data = json.loads(body)
    except ValueError: data = {"text": body[:300].decode("utf-8", "replace")}
    return [status, kind, len(body), round(time.monotonic() - started, 1)], data
out = {}
select = "DOI,type,title,subtitle,author,issued,container-title,short-container-title,volume,page,article-number"
for issn, year in (("0016-9013", 2004), ("0002-9602", 2005), ("0021-9258", 2002), ("1758-678X", 2015), ("0009-3920", 1996)):
    said, data = get(f"https://api.crossref.org/journals/{issn}/works?" + urllib.parse.urlencode({"filter": f"from-pub-date:{year},until-pub-date:{year}", "select": select, "rows": 1000}))
    items = (data.get("message") or {}).get("items") or []
    out[f"crossref list {issn} {year}"] = [said, (data.get("message") or {}).get("total-results"), len(items), sorted({str(one.get("volume")) for one in items}), [[one.get("title"), one.get("volume"), one.get("page"), one.get("issued")] for one in items[:4]], data if said[0] != 200 else None]
    time.sleep(1.5)
for name, year in (("J Nucl Med", 2002), ("Child Dev", 1996), ("J Biol Chem", 2001)):
    for size in (1000,):
        said, data = get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({"query": f'JOURNAL:"{name}" AND PUB_YEAR:{year}', "resultType": "lite", "format": "json", "pageSize": size}))
        items = (data.get("resultList") or {}).get("result") or []
        out[f"europepmc list {name} {year}"] = [said, data.get("hitCount"), len(items), sorted({str(one.get("journalVolume")) for one in items})[:9], items[:2]]
        time.sleep(1)
said, data = get("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urllib.parse.urlencode({"query": 'JOURNAL:"J Nucl Med" AND PUB_YEAR:2002 AND VOLUME:43', "resultType": "lite", "format": "json", "pageSize": 1}))
out["europepmc volume"] = [said, data.get("hitCount")]
titles = ["Generative models for graph-based protein design", "Near-optimal reinforcement learning in dynamic treatment regimes", "Orthogonality-enforced latent space in autoencoders: An approach to learning disentangled representations", "Shapley oracle pruning for convolutional neural networks",
          "Lander: Label-anchored datafree sample synthesis for federated class-incremental learning", "Tinyagent: Quantization-aware model compression and adaptation for on-device llm agent deployment", "An experimental platform for bearings accelerated degradation tests", "Attention is all you need",
          "Attention is all we need", "Paper boats that cross a lake by themselves", "Pronostia: An experimental platform for bearings accelerated degradation tests", "Deep learning"]
for title in titles:
    said, data = get("https://dblp.org/search/publ/api?" + urllib.parse.urlencode({"q": title, "format": "json", "h": 5}))
    hits = ((data.get("result") or {}).get("hits") or {})
    out["dblp " + title] = [said, hits.get("@total"), [one.get("info") for one in hits.get("hit") or []][:3], data if said[0] != 200 else None]
    time.sleep(2)
for query in ("toc:db/conf/nips/neurips2019.bht:", "Generative models graph based protein design Ingraham", "generative$ models$ protein$ design$ stream:streams/conf/nips:"):
    said, data = get("https://dblp.org/search/publ/api?" + urllib.parse.urlencode({"q": query, "format": "json", "h": 1000}))
    hits = ((data.get("result") or {}).get("hits") or {})
    out["dblp query " + query] = [said, hits.get("@total"), hits.get("@sent"), [one.get("info", {}).get("title") for one in hits.get("hit") or []][:3]]
    time.sleep(2)
(OUT / "probe.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
subprocess.run(["sh", "-c", f"cd {OUT} && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:refs/bench/probe"], check=True)
