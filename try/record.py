"""What the services answer about references of an open set, kept so that each question is asked once. It goes away."""
import hashlib, json, lzma, os, random, re, subprocess, sys, threading, time, traceback, urllib.request
from pathlib import Path
from urllib.parse import quote, urlencode

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sayswhere.compare import signer, title_in  # noqa: E402
from sayswhere.works import Service, Works, identifiers, words  # noqa: E402

OUT, MINUTES, REF = Path(sys.argv[1]), float(sys.argv[2]), sys.argv[3]
SET = "https://raw.githubusercontent.com/shiiiikw/CiteAudit/99744f032ad3b42a1d09929ddcf7f3379e7320d5/data/benchmark.json"
CONTACT = "https://github.com/SergeyChere/SaysWhere"
kept, lock, real, started, stats = {}, threading.Lock(), Service.get, time.monotonic(), {}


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
        return re.sub(rb"<summary>.*?</summary>", b"<summary></summary>", body, flags=re.S)
    return body


def get(self, url, accept="application/json", none=(404,)):
    key = hashlib.sha256(url.encode()).hexdigest()[:32]
    if key in kept:
        return self._ended(kept[key][0], body=kept[key][1].encode())
    status, body = real(self, url, accept, none)
    count = stats.setdefault(self.name, [0, 0])
    count[bool(self.trouble)] += 1
    if not self.trouble:
        with lock:
            kept[key] = (status, slim(url, body).decode("utf-8", "replace"))
    return status, body


def save(done: bool = False) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    with lock:
        lines = [json.dumps([key, *value], ensure_ascii=False) for key, value in kept.items()]
    with lzma.open(OUT / "answers.jsonl.xz", "wt", encoding="utf-8", preset=6) as out:
        out.write("\n".join(lines) + "\n")
    (OUT / "stats.json").write_text(json.dumps({"stats": stats, "answers": len(lines), "minutes": round((time.monotonic() - started) / 60, 1), "done": done, "left": {name: len(tasks) for name, tasks in queues.items()}}))
    print((OUT / "stats.json").read_text(), flush=True)
    if os.environ.get("PUSH"):
        subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:{REF}"], check=False)


Service.get = get
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 1.0, 1, timeout=90) for _ in range(2))
works.at_crossref.gate = works.searches.gate  # the public pool: one request at a time
works.at_arxiv, works.at_europepmc, works.at_openlibrary, works.at_doi = Service("arXiv", CONTACT, 3.1, 1, timeout=60), Service("Europe PMC", CONTACT, 0.5, 1, timeout=60), Service("Open Library", CONTACT, 1.0, 1, timeout=60), Service("doi.org", CONTACT, 0.5, 1)

data = json.loads(urllib.request.urlopen(SET, timeout=120).read())["data"]
digest = lambda text: hashlib.sha256(text.encode()).hexdigest()  # noqa: E731
chosen = sorted((digest(one["citation"]), one["citation"]) for one in data
                if int(digest(one["citation"])[:2], 16) < 64 and (one["source_type"] == "realworld" or int(digest(one["citation"])[2:4], 16) < 64))
chosen = [text for _, text in sorted(chosen, key=lambda pair: pair[0][4:])]
print(len(chosen), "references", flush=True)
queues = {"crossref": [], "arxiv": [], "pmc": [], "books": []}
for text in chosen:
    ids, title = identifiers(text), title_in(text)
    if ids.get("doi"):
        def number(doi=ids["doi"]):
            status, _ = works.at_crossref.json(f"{works.crossref}/works/{quote(doi, safe='/')}", "message")
            if status == 404:
                works.at_doi.json(f"{works.handles}/{quote(doi, safe='/')}", "responseCode")
        queues["crossref"].append(number)
    queues["crossref"].append(lambda text=text: works.has_crossref(text))
    if ids.get("arxiv"):
        queues["arxiv"].append(lambda number=ids["arxiv"]: works._feed(f"{works.arxiv}?{urlencode({'id_list': number})}"))
    if len(words(title)) >= 2:
        queues["arxiv"].append(lambda title=title: works.has_arxiv(title))
        queues["pmc"].append(lambda title=title: works.has_pmc(title))
        queues["books"].append(lambda title=title, who=signer(text, title): works.has_openlibrary(title, who))


def work(name: str) -> None:
    tasks = queues[name]
    while tasks and time.monotonic() - started < MINUTES * 60:
        task = tasks.pop(0)
        for again in range(3):
            before = sum(count[1] for count in stats.values())
            try:
                task()
            except Exception:
                traceback.print_exc()
            if sum(count[1] for count in stats.values()) == before:
                break
            time.sleep(20)
            for one in (works.searches, works.at_crossref, works.at_arxiv, works.at_europepmc, works.at_openlibrary, works.at_doi):
                one.failed = 0


threads = [threading.Thread(target=work, args=(name,), daemon=True) for name in queues]
for one in threads:
    one.start()
last = time.monotonic()
while any(one.is_alive() for one in threads):
    time.sleep(5)
    if time.monotonic() - last > 600:
        save()
        last = time.monotonic()
save(done=True)
