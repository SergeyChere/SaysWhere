"""What archives of titles and what services there are for each field: whether they answer, how large, how fresh; goes away."""
import concurrent.futures, json, re, subprocess, time, urllib.error, urllib.request, zlib
from pathlib import Path
OUT = Path("/tmp/said"); OUT.mkdir(exist_ok=True)
AGENT = {"User-Agent": "SaysWhere/0.2 (+https://github.com/SergeyChere/SaysWhere)"}
FILES = {  # what can be downloaded whole
 "dblp xml": "https://dblp.org/xml/dblp.xml.gz", "dblp xml dagstuhl": "https://dblp.dagstuhl.de/xml/dblp.xml.gz", "dblp listing": "https://dblp.org/xml/", "dblp releases": "https://dblp.org/xml/release/", "dblp rdf": "https://dblp.org/rdf/dblp.nt.gz", "dblp rdf ttl": "https://dblp.org/rdf/dblp.ttl.gz",
 "acl bib": "https://aclanthology.org/anthology.bib.gz", "acl bib abstracts": "https://aclanthology.org/anthology+abstracts.bib.gz",
 "arxiv kaggle": "https://www.kaggle.com/api/v1/datasets/download/Cornell-University/arxiv", "pubmed baseline": "https://ftp.ncbi.nlm.nih.gov/pubmed/baseline/", "pubmed updates": "https://ftp.ncbi.nlm.nih.gov/pubmed/updatefiles/",
 "pmc ids": "https://ftp.ncbi.nlm.nih.gov/pub/pmc/PMC-ids.csv.gz", "europepmc lite": "https://europepmc.org/ftp/pmclitemetadata/", "europepmc preprints": "https://europepmc.org/ftp/preprint_fulltext/",
 "open library works": "https://openlibrary.org/data/ol_dump_works_latest.txt.gz", "open library editions": "https://openlibrary.org/data/ol_dump_editions_latest.txt.gz", "open library authors": "https://openlibrary.org/data/ol_dump_authors_latest.txt.gz",
 "doab csv": "https://directory.doabooks.org/download-export?format=csv", "doab onix": "https://directory.doabooks.org/download-export?format=onix", "doab metadata": "https://www.doabooks.org/en/resources/metadata-harvesting-and-content-dissemination", "oapen csv": "https://library.oapen.org/download-export?format=csv",
 "eric download": "https://eric.ed.gov/?download", "nber ref": "https://data.nber.org/nber_paper_chapter_metadata/tsv/ref.tsv", "nber listing": "https://data.nber.org/nber_paper_chapter_metadata/tsv/", "repec get data": "https://ideas.repec.org/getdata.html", "repec ftp": "https://ftp.repec.org/opt/ReDIF/RePEc/",
 "zbmath": "https://zbmath.org/open/", "inspire dumps": "https://inspirehep.net/dumps", "rfc index": "https://www.rfc-editor.org/rfc-index.xml", "ascl": "https://ascl.net/code/json", "retraction watch": "https://gitlab.com/crossref/retraction-watch-data/-/raw/main/retraction_watch.csv",
 "hathifiles": "https://www.hathitrust.org/files/hathifiles/hathi_file_list.json", "doaj dump page": "https://doaj.org/docs/public-data-dump/", "crossref public file": "https://www.crossref.org/learning/public-data-file/", "openalex snapshot": "https://openalex.s3.amazonaws.com/RELEASE_NOTES.txt", "openalex manifest": "https://openalex.s3.amazonaws.com/data/works/manifest",
 "opencitations downloads": "https://download.opencitations.net/", "gutenberg": "https://www.gutenberg.org/cache/epub/feeds/pg_catalog.csv.gz", "dnb": "https://data.dnb.de/opendata/", "k10plus": "https://analytics.gbv.de/dumps/kxp/", "loc marc": "https://www.loc.gov/cds/products/marcDist.php",
 "rsl": "https://opendata.rsl.ru/", "agris": "https://agris.fao.org/", "caselaw": "https://static.case.law/", "ssoar": "https://www.ssoar.info/OAIHandler/request?verb=Identify", "philpapers oai": "https://philpapers.org/oai.pl?verb=Identify", "cyberleninka oai": "https://cyberleninka.ru/oai?verb=Identify", "hal": "https://api.archives-ouvertes.fr/docs/search",
 "wikicite": "https://www.wikidata.org/wiki/Wikidata:WikiCite", "semantic scholar": "https://api.semanticscholar.org/datasets/v1/release/latest", "jmlr": "https://www.jmlr.org/papers/", "pmlr": "https://proceedings.mlr.press/", "neurips": "https://papers.nips.cc/", "core": "https://core.ac.uk/services/dataset", "base": "https://www.base-search.net/about/en/about_develop.php",
 "ntrs": "https://ntrs.nasa.gov/api/openapi/", "scielo": "https://www.scielo.org/en/", "redalyc": "https://www.redalyc.org/", "jstor constellate": "https://www.jstor.org/kbart/collections/all-archive-titles?contentType=journals", "issn roads": "https://www.issn.org/services/online-services/road-the-directory-of-open-access-scholarly-resources/"}
ASKED = {  # what answers a question, with a work that it should have
 "dblp api": ("https://dblp.org/search/publ/api?q=attention%20is%20all%20you%20need%20vaswani&format=json&h=3", "Attention is All"), "dblp sparql": ("https://sparql.dblp.org/sparql?query=SELECT%20%3Fp%20WHERE%20%7B%3Fp%20%3Chttps%3A%2F%2Fdblp.org%2Frdf%2Fschema%23title%3E%20%22Attention%20is%20All%20you%20Need.%22%7D%20LIMIT%203", "dblp.org/rec"),
 "openreview": ("https://api2.openreview.net/notes/search?term=adam%20a%20method%20for%20stochastic%20optimization&limit=3", "dam"), "eric api": ("https://api.ies.ed.gov/eric/?search=title%3A%22inquiry%20learning%22&format=json&rows=2", "title"), "zbmath api": ("https://api.zbmath.org/v1/document/_search?search_string=ti%3A%22the%20primes%20contain%20arbitrarily%20long%22&results_per_page=2", "rimes"),
 "zbmath structured": ("https://api.zbmath.org/v1/document/_structured_search?title=primes%20contain%20arbitrarily%20long%20arithmetic%20progressions&results_per_page=2", "rimes"), "inspire api": ("https://inspirehep.net/api/literature?q=t%20%22The%20large%20N%20limit%20of%20superconformal%20field%20theories%22&size=2&fields=titles,authors.full_name,publication_info", "uperconformal"),
 "hal api": ("https://api.archives-ouvertes.fr/search/?q=title_t:%22apprentissage%20profond%22&rows=2&fl=title_s,authFullName_s,doiId_s,producedDateY_i&wt=json", "title_s"), "osti api": ("https://www.osti.gov/api/v1/records?title=%22neutron%20scattering%22&rows=2", "title"), "ntrs api": ("https://ntrs.nasa.gov/api/citations/search?q=%22apollo%20guidance%20computer%22&page.size=2", "title"),
 "worldbank api": ("https://search.worldbank.org/api/v3/wds?format=json&qterm=%22world%20development%20report%202019%22&rows=2&fl=display_title,docdt", "evelopment"), "doab api": ("https://directory.doabooks.org/rest/search?query=%22open%20access%22&expand=metadata&limit=2", "metadata"), "doaj api": ("https://doaj.org/api/search/articles/bibjson.title%3A%22open%20access%22?pageSize=2", "title"),
 "openaire": ("https://api.openaire.eu/search/publications?title=attention%20is%20all%20you%20need&size=2&format=json", "ttention"), "datacite": ("https://api.datacite.org/dois?query=titles.title:%22attention%20is%20all%20you%20need%22&page%5Bsize%5D=2", "ttention"), "semantic scholar match": ("https://api.semanticscholar.org/graph/v1/paper/search/match?query=attention%20is%20all%20you%20need&fields=title,year,authors,venue", "ttention"),, "ads": ("https://api.adsabs.harvard.edu/v1/search/query?q=title:%22dark%20matter%22&rows=1&fl=title", "title"),
 "econbiz": ("https://api.econbiz.de/v1/search?q=title:%22minimum%20wage%22&size=2", "age"), "k10plus sru": ("https://sru.k10plus.de/opac-de-627?version=1.1&operation=searchRetrieve&query=pica.tit%3Dfaust&maximumRecords=1&recordSchema=dc", "aust"),
 "loc search": ("https://www.loc.gov/books/?q=moby+dick&fo=json&c=2", "oby"), "loc sru": ("http://lx2.loc.gov:210/lcdb?version=1.1&operation=searchRetrieve&query=dc.title=%22moby%20dick%22&maximumRecords=1&recordSchema=dc", "oby"), "google books": ("https://www.googleapis.com/books/v1/volumes?q=intitle:%22moby%20dick%22&maxResults=2", "oby"), "bnf sru": ("https://catalogue.bnf.fr/api/SRU?version=1.2&operation=searchRetrieve&query=bib.title%20all%20%22madame%20bovary%22&maximumRecords=1&recordSchema=dublincore", "ovary"),
 "dnb sru": ("https://services.dnb.de/sru/dnb?version=1.1&operation=searchRetrieve&query=tit%3D%22der%20zauberberg%22&maximumRecords=1&recordSchema=oai_dc", "auberberg"), "internet archive": ("https://archive.org/advancedsearch.php?q=title%3A%22moby%20dick%22&fl%5B%5D=title&fl%5B%5D=creator&rows=2&output=json", "oby"), "internet archive scholar": ("https://scholar.archive.org/search?q=%22attention%20is%20all%20you%20need%22&format=json", "ttention"), "fatcat": ("https://api.fatcat.wiki/v0/release/lookup?doi=10.1038/nature14539", "title"),
 "europepmc ref": ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=REF%3A%22The%20art%20of%20writing%20a%20scientific%20article%22&resultType=lite&format=json&pageSize=3", "hitCount"), "europepmc ref nonsense": ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=REF%3A%22purple%20ladders%20of%20the%20silent%20kettle%22&resultType=lite&format=json&pageSize=3", "hitCount"),
 "europepmc ref asc": ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=REF%3A%22The%20art%20of%20writing%20a%20scientific%20article%22%20sort_date%3Ay&resultType=lite&format=json&pageSize=3", "hitCount"), "europepmc ref older": ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=REF%3A%22The%20art%20of%20writing%20a%20scientific%20article%22%20AND%20PUB_YEAR%3A%5B1900%20TO%202022%5D&resultType=lite&format=json&pageSize=3&sort=P_PDATE_D%20asc", "hitCount"),
 "europepmc body": ("https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=%22The%20art%20of%20writing%20a%20scientific%20article%22&resultType=lite&format=json&pageSize=3", "hitCount"), "core search": ("https://api.core.ac.uk/v3/search/works?q=title%3A%22attention%20is%20all%20you%20need%22&limit=2", "ttention"), "wikidata": ("https://www.wikidata.org/w/api.php?action=wbsearchentities&search=Attention%20Is%20All%20You%20Need&language=en&format=json&limit=2", "ttention"),
 "opencitations meta": ("https://api.opencitations.net/meta/v1/metadata/doi:10.1038/nature14539", "title"), "who iris": ("https://iris.who.int/server/api/discover/search/objects?query=%22world%20malaria%20report%22&size=2", "alaria"), "ssrn": ("https://api.ssrn.com/content/v1/bindings/204/papers?index=0&count=2", "title"), "repec api": ("https://api.repec.org/", ""),
 "nature reference": ("https://api.crossref.org/works?query.bibliographic=the%20art%20of%20writing%20a%20scientific%20article&filter=has-references%3Atrue&rows=2&select=DOI%2Ctitle%2Creference%2Cissued", "reference")}
LICENCES = {"dblp": "https://dblp.org/db/about/copyright.html", "acl": "https://aclanthology.org/", "arxiv": "https://info.arxiv.org/help/bulk_data.html", "arxiv terms": "https://info.arxiv.org/help/api/tou.html", "pubmed": "https://www.nlm.nih.gov/databases/download/terms_and_conditions.html", "open library": "https://openlibrary.org/developers/dumps", "open library licence": "https://openlibrary.org/developers/licensing",
 "doab": "https://www.doabooks.org/en/doab/metadata", "eric": "https://eric.ed.gov/?copyright", "repec": "https://ideas.repec.org/legal.html", "repec api": "https://ideas.repec.org/api.html", "zbmath": "https://zbmath.org/general-terms/", "zbmath oai": "https://oai.zbmath.org/", "inspire": "https://help.inspirehep.net/knowledge-base/terms-of-use/", "inspire api": "https://github.com/inspirehep/rest-api-doc", "philpapers": "https://philpapers.org/help/api/", "philpapers terms": "https://philpapers.org/help/terms.html",
 "nber": "https://www.nber.org/research/data", "hathi": "https://www.hathitrust.org/member-libraries/resources-for-librarians/data-resources/hathifiles/", "doaj": "https://doaj.org/terms/", "europepmc": "https://europepmc.org/Copyright", "europepmc fields": "https://europepmc.org/searchsyntax", "europepmc help": "https://europepmc.org/help", "opencitations": "https://opencitations.net/download", "dnb": "https://www.dnb.de/EN/Professionell/Metadatendienste/Datenbezug/Gesamtabzuege/gesamtabzuege_node.html", "hal": "https://api.archives-ouvertes.fr/docs", "dblp faq": "https://dblp.org/faq/How+can+I+download+the+whole+dblp+dataset.html", "dblp api faq": "https://dblp.org/faq/How+to+use+the+dblp+search+API.html", "dblp limit": "https://dblp.org/faq/Am+I+allowed+to+crawl+the+dblp+website.html"}
def ask(url, most, more=None, timeout=60):
    started = time.monotonic()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={**AGENT, **(more or {})}), timeout=timeout) as answer:
            body = answer.read(most)
            return {"status": answer.status, "url": answer.url, "headers": {k.lower(): v for k, v in answer.headers.items() if k.lower() in ("content-length", "content-range", "last-modified", "content-type", "content-disposition", "etag", "retry-after", "x-ratelimit-limit", "x-ratelimit-remaining")}, "seconds": round(time.monotonic() - started, 1)}, body
    except urllib.error.HTTPError as error:
        return {"status": error.code, "url": error.url, "headers": dict(list(error.headers.items())[:12]), "seconds": round(time.monotonic() - started, 1)}, error.read(3000)
    except Exception as error:
        return {"status": 0, "note": f"{type(error).__name__}: {error}"[:300], "seconds": round(time.monotonic() - started, 1)}, b""
def plain(body):
    if body[:2] == b"\x1f\x8b":
        try: body = zlib.decompressobj(31).decompress(body)
        except zlib.error: pass
    return body.decode("utf-8", "replace")
def said_in(html): return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", html)))
def file(item):
    name, url = item
    told, body = ask(url, 400_000, {"Range": "bytes=0-399999"})
    text = plain(body)
    return name, {**told, "asked": url, "sample": (said_in(text) if "<html" in text[:3000].lower() else text)[:6000], "links": re.findall(r'href="([^"]+)"[^\n]*?(\d{4}-\d\d-\d\d \d\d:\d\d|\d\d-\w{3}-\d{4} \d\d:\d\d)?\s*([\d.]+[KMG]?)?\s*\n', text)[-60:] if "<html" in text[:3000].lower() else []}
def asked(item):
    name, (url, wanted) = item
    told, body = ask(url, 3_000_000)
    text = plain(body)
    return name, {**told, "asked": url, "has": bool(wanted) and wanted in text, "sample": text[:2500]}
def licence(item):
    name, url = item
    told, body = ask(url, 3_000_000)
    text = said_in(plain(body))
    found = [text[max(0, m.start() - 200):m.end() + 300] for m in re.finditer(r"(?i)\b(?:licen[cs]e[ds]?|CC0|CC[- ]BY\S*|public domain|commercial|terms of use|rate limit|per second|bulk download|size|GB)\b", text)][:14]
    return name, {**told, "asked": url, "found": found, "text": text[:5000]}
out = {}
with concurrent.futures.ThreadPoolExecutor(16) as pool:
    for kind, how, things in (("files", file, FILES), ("asked", asked, ASKED), ("licences", licence, LICENCES)):
        out[kind] = dict(pool.map(how, things.items()))
(OUT / "archives.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What archives there are' && git push -q -f \"$PUSH\" HEAD:refs/bench/archives"], check=True)
