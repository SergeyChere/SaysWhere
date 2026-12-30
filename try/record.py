"""What the services answer about the references of the benchmark's sets, kept so that each question is asked once. It goes away."""
import hashlib, html, importlib.util, json, lzma, os, random, re, subprocess, sys, threading, time, traceback, urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sayswhere.entries import families, title_in  # noqa: E402
from sayswhere.works import Service, Works, identifiers  # noqa: E402

OUT, REF, BEFORE = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
SET = "https://raw.githubusercontent.com/shiiiikw/CiteAudit/99744f032ad3b42a1d09929ddcf7f3379e7320d5/data/benchmark.json"
CONTACT = "https://github.com/SergeyChere/SaysWhere"
kept, fresh, lock, real, started, stats, done = {}, {}, threading.Lock(), Service.get, time.monotonic(), {}, []
with lzma.open(BEFORE, "rt", encoding="utf-8") as lines:
    for line in lines:
        if line.strip():
            key, status, body = json.loads(line)
            kept[key] = status, body


def slim(url: str, body: bytes) -> bytes:
    """An answer without what nobody needs of it: addresses of authors, abstracts."""
    if "api.crossref.org" in url:
        try:
            data = json.loads(body)
        except ValueError:
            return body
        message = data.get("message") or {}
        for item in message.get("items") or [message]:
            for one in item.get("author") or [] if isinstance(item, dict) else ():
                for name in [name for name in one if name not in ("family", "given", "name")]:
                    del one[name]
            for name in ("reference", "abstract", "funder", "link", "assertion", "editor", "relation", "license", "content-domain", "subject") if isinstance(item, dict) else ():
                item.pop(name, None)
        return json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
    if "arxiv.org" in url:
        return re.sub(rb"<summary>.*?</summary>", b"<summary>kept without it</summary>", body, flags=re.S)
    return body


mine = threading.local()  # whether this thread may ask arXiv, which is slow to answer: nobody else waits for it


def get(self, url, accept="application/json", none=(404,)):
    key = hashlib.sha256(url.encode()).hexdigest()[:32]
    if key in kept:
        return self._ended(kept[key][0], body=kept[key][1].encode())
    if self.name == "arXiv" and not getattr(mine, "arxiv", False):
        self.state.trouble = "arXiv is asked later"
        return 0, b""
    status, body = real(self, url, accept, none)
    count = stats.setdefault(self.name, [0, 0])
    count[bool(self.trouble)] += 1
    if not self.trouble:
        with lock:
            kept[key] = fresh[key] = (status, slim(url, body).decode("utf-8", "replace"))
    return status, body


def save(ended: bool = False) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with lock:
        lines = [json.dumps([key, *value], ensure_ascii=False) for key, value in fresh.items()]
    with lzma.open(OUT / "answers.jsonl.xz", "wt", encoding="utf-8", preset=6) as out:
        out.write("\n".join(lines) + "\n")
    (OUT / "stats.json").write_text(json.dumps({"stats": stats, "answers": len(lines), "minutes": round((time.monotonic() - started) / 60, 1), "done": ended, "references": len(done), "of": len(chosen), "later": len(later), "troubles": troubles}))
    print((OUT / "stats.json").read_text(), flush=True)
    if os.environ.get("PUSH"):
        subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:{REF}"], check=False)


Service.get = get
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 1.0, 1, timeout=90) for _ in range(2))
works.at_crossref.gate = works.searches.gate  # the public pool: one request at a time
works.at_datacite.timeout = 90
works.at_arxiv, works.at_europepmc, works.at_openlibrary, works.at_doi = Service("arXiv", CONTACT, 3.1, 1, timeout=25), Service("Europe PMC", CONTACT, 0.5, 1, timeout=30), Service("Open Library", CONTACT, 1.0, 1, timeout=30), Service("doi.org", CONTACT, 0.5, 1)
spec = importlib.util.spec_from_file_location("invented", Path(__file__).resolve().parents[1] / "tests" / "invented.py")
invented = importlib.util.module_from_spec(spec)
spec.loader.exec_module(invented)
FOLDER, LIMIT = Path("/tmp/sets"), 335 * 60
FOLDER.mkdir(exist_ok=True)
wanted = set(json.loads((Path(__file__).parent / "again.json").read_text()))
data = json.loads(invented.fetched("citeaudit", FOLDER))["data"]
chosen = sorted({one["citation"] for one in data if invented.mark(one["citation"])[:16] in wanted}, key=lambda text: invented.mark(text)[4:])
print(len(chosen), "of the tuning part", flush=True)


def old_references(most: int, of_mathematics: int) -> list[dict]:
    """References that people wrote before language models did, one of a paper, out of papers of every field, as their publishers
    gave them to Crossref; those that give no number of the work, for these are the hard ones."""
    out, journals = [], {}
    base = "https://api.crossref.org/works?select=DOI,reference,container-title,issued&filter=has-references:true,type:journal-article,from-pub-date:1995,until-pub-date:2021&"
    asked = [*(f"query.container-title={what}&rows=60&offset={n}" for n in (0, 60, 120, 180) for what in ("combinatorics", "mathematics", "algebra+geometry")), *["sample=100"] * 24]
    for n, more in enumerate(asked):
        maths = more.startswith("query")
        if maths and sum(one["maths"] for one in out) >= of_mathematics or not maths and len(out) >= most:
            continue
        status, body = real(works.at_crossref, base + more)
        items = json.loads(body)["message"]["items"] if status == 200 else []
        for item in items:
            journal = " ".join(item.get("container-title") or [])
            said = [(k, " ".join(html.unescape(re.sub(r"<[^>]+>", " ", one["unstructured"])).split())) for k, one in enumerate(item.get("reference") or []) if one.get("unstructured")]
            said = [(k, text) for k, text in said if 40 <= len(text) <= 600 and not identifiers(text) and re.search(r"\b(?:1[89]|20)\d\d\b", text) and sum(c < "\u0250" for c in text) > 0.9 * len(text)]
            if said and journals.get(journal, 0) < 4 and (maths and sum(one["maths"] for one in out) < of_mathematics or not maths and len(out) < most):
                journals[journal] = journals.get(journal, 0) + 1
                k, text = random.Random(item["DOI"]).choice(said)
                out.append({"doi": item["DOI"], "n": k, "said": text, "journal": journal, "year": (((item.get("issued") or {}).get("date-parts") or [[None]])[0] or [None])[0], "maths": maths})
        print(n, more, status, len(items), "->", len(out), flush=True)
    return out


OUT.mkdir(parents=True, exist_ok=True)
old = json.loads((Path(__file__).parent / "old.json").read_text())  # drawn by old_references(400, 100)
first = lambda text: int(invented.mark(text)[:2], 16) < 128  # noqa: E731
tuned = [one["said"] for one in old if first(one["said"]) and invented.mark(one["said"])[:16] in wanted] + chosen
chosen = [one["said"] for one in old if not first(one["said"])]
for name, most in (("gesis", None), ("chatgpt", None), ("neurips", None), ("citeaudit", None), ("changed", 200)):
    try:
        rows = [text for text, _ in invented.references(name, FOLDER)[:most]]
    except (OSError, SystemExit) as error:
        print(name, "is missing:", error, flush=True)
        continue
    print(len(rows), name, flush=True)
    chosen += rows
chosen = [text for pair in zip(tuned, chosen) for text in pair] + chosen[len(tuned):]  # the tuning part rests on DataCite, the others on Crossref as well: side by side
for file in FOLDER.glob("*.csv"):
    (OUT / file.name).write_bytes(file.read_bytes())


later, troubles = deque(), {}


def over() -> bool:
    return time.monotonic() - started > LIMIT


def look(text: str) -> None:
    """Asks about a reference once; what a service did not answer is asked again, so that nothing waits for it."""
    if over():
        return
    try:
        work = works.known(identifiers(text), text)
        title = title_in(text)
        missed = [work["unreached"], *work.get("missed", ())]
        if not work["found"] and title and (people := families(text, title)):
            works.has_arxiv_of(people, title)
            missed.append(works.at_arxiv.trouble)
        missed = [one for one in missed if one]
    except Exception as error:
        traceback.print_exc()
        missed = [repr(error)]
    for one in missed:
        troubles[one] = troubles.get(one, 0) + 1
    (later if missed else done).append(text)


def numbers() -> None:
    """The papers of arXiv that references give by their number, forty at a time."""
    mine.arxiv = True
    address = lambda number: f"{works.arxiv}?{urlencode({'id_list': number})}"  # noqa: E731
    wanted = list(dict.fromkeys(number for text in chosen if (number := identifiers(text).get("arxiv")) and hashlib.sha256(address(number).encode()).hexdigest()[:32] not in kept))
    print(len(wanted), "numbers of arXiv", flush=True)
    while wanted and not over():
        some, wanted = wanted[:40], wanted[40:]
        status, body = real(works.at_arxiv, f"{works.arxiv}?{urlencode({'id_list': ','.join(some), 'max_results': '40'})}", "application/atom+xml", (400, 404))
        if status != 200:
            if status != 400:
                wanted += some
            time.sleep(60)
            continue
        head, tail = body.split(b"<entry>", 1)[0], b"</feed>"
        for entry in re.findall(rb"<entry>.*?</entry>", body, re.S):
            number = re.search(rb"<id>[^<]*/abs/([^<]+?)(?:v\d+)?</id>", entry)
            if number and number[1].decode() in some:
                key = hashlib.sha256(address(number[1].decode()).encode()).hexdigest()[:32]
                with lock:
                    kept[key] = fresh[key] = (200, slim("arxiv.org", head + entry + tail).decode("utf-8", "replace"))


def saving() -> None:
    while True:
        time.sleep(900)
        save()


def at_arxiv() -> None:
    """What is left to ask of arXiv, and what did not come, is asked beside all the rest."""
    mine.arxiv = True
    while not over():
        try:
            text = later.popleft()
        except IndexError:
            time.sleep(10)
            continue
        look(text)
        if works.at_arxiv.failed >= 3:
            time.sleep(60)


for work_of in (saving, numbers, at_arxiv, at_arxiv):
    threading.Thread(target=work_of, daemon=True).start()
with ThreadPoolExecutor(14) as pool:
    list(pool.map(look, chosen))
while later and not over():
    time.sleep(60)
save(ended=True)
