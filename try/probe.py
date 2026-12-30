"""A trial: which services find a work by its title, how fast, and what their answers look like. It goes away."""
import json, re, sys, time, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import urlencode

OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
AGENT = "SaysWhere/0.1.0 (+https://github.com/SergeyChere/SaysWhere; follows robots.txt and TDMRep)"
WORKS = [("Attention is all you need", "Vaswani"), ("Decoupled weight decay regularization", "Loshchilov"),
         ("Learning mesh-based simulation with graph networks", "Pfaff"), ("Voyager: An open-ended embodied agent with large language models", "Wang"),
         ("RWKV: Reinventing RNNs for the transformer era", "Peng"), ("Numerical Methods in Economics", "Judd"), ("The Foundations of Arithmetic", "Frege"),
         ("Principles of corporate finance", "Brealey"), ("Why most published research findings are false", "Ioannidis"),
         ("Uncertainty-Reducing QBNNs: Single-Level Quantization of SVI-Based Bayesian Neural Networks", "Borras")]
SELECT = "DOI,title,author,issued,container-title,short-container-title,volume,page,article-number"
FIELDS = "doi,titles,creators,publicationYear,types,url,container"


def ask(url):
    started = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json"}), timeout=40) as answer:
            status, body, headers = answer.status, answer.read(3_000_000), dict(answer.headers)
    except urllib.error.HTTPError as error:
        status, body, headers = error.code, error.read(20000), dict(error.headers)
    except Exception as error:
        status, body, headers = 0, repr(error).encode(), {}
    return status, body, headers, round(time.monotonic() - started, 2)


lines = []
for title, author in WORKS:
    plain = " ".join(re.findall(r"\w+", title))
    for name, url, pause in (
            ("crossref", "https://api.crossref.org/works?" + urlencode({"query.bibliographic": f"{author}. {title}.", "rows": "5", "select": SELECT}), 1.1),
            ("datacite", "https://api.datacite.org/dois?" + urlencode({"query": f"titles.title:({plain})", "page[size]": "5", "fields[dois]": FIELDS}), 1.0),
            ("datacite-all", "https://api.datacite.org/dois?" + urlencode({"query": "titles.title:(" + " AND ".join(plain.split()) + ")", "page[size]": "5", "fields[dois]": FIELDS}), 1.0),
            ("datacite-phrase", "https://api.datacite.org/dois?" + urlencode({"query": f'titles.title:"{plain}"', "page[size]": "5", "fields[dois]": FIELDS}), 1.0),
            ("arxiv", "https://export.arxiv.org/api/query?" + urlencode({"search_query": f'ti:"{plain}"', "max_results": "5"}), 3.1),
            ("europepmc", "https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + urlencode({"query": f'TITLE:"{plain}"', "format": "json", "pageSize": "5"}), 1.0),
            ("openlibrary", "https://openlibrary.org/search.json?" + urlencode({"title": plain, "author": author, "limit": "5", "fields": "key,title,subtitle,author_name,first_publish_year,publish_year,publisher"}), 1.1),
            ("openlibrary-q", "https://openlibrary.org/search.json?" + urlencode({"q": f"{plain} {author}", "limit": "5", "fields": "key,title,subtitle,author_name,first_publish_year,publish_year,publisher"}), 1.1)):
        status, body, headers, took = ask(url)
        (OUT / f"{plain[:30].replace(' ', '_')}-{name}.txt").write_bytes(body[:80000])
        lines.append(json.dumps({"work": title[:40], "service": name, "status": status, "bytes": len(body), "seconds": took,
                                 "limits": {k: v for k, v in headers.items() if "rate" in k.lower() or "retry" in k.lower() or "limit" in k.lower() or k.lower() == "content-type"}}))
        print(lines[-1], flush=True)
        time.sleep(pause)
for name, url in (("datacite-doi", "https://api.datacite.org/dois/10.48550/arXiv.1706.03762"), ("datacite-none", "https://api.datacite.org/dois/10.48550/arXiv.2399.99999"),
                  ("arxiv-many", "https://export.arxiv.org/api/query?" + urlencode({"id_list": "1706.03762,2305.16291,2301.00000,2407.99999", "max_results": "10"})),
                  ("doi", "https://doi.org/api/handles/10.1038/nature14539"), ("doi-none", "https://doi.org/api/handles/10.1234/sayswhere-made-this-up")):
    status, body, headers, took = ask(url)
    (OUT / f"{name}.txt").write_bytes(body[:80000])
    lines.append(json.dumps({"work": "", "service": name, "status": status, "bytes": len(body), "seconds": took, "limits": {}}))
    time.sleep(3.1)
(OUT / "summary.jsonl").write_text("\n".join(lines) + "\n")
