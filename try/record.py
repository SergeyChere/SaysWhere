"""What the services answer about the references of the benchmark's sets, kept so that each question is asked once. It goes away."""
import hashlib, importlib.util, json, lzma, os, re, subprocess, sys, threading, time, traceback, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sayswhere.compare import families, title_in  # noqa: E402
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


def get(self, url, accept="application/json", none=(404,)):
    key = hashlib.sha256(url.encode()).hexdigest()[:32]
    if key in kept:
        return self._ended(kept[key][0], body=kept[key][1].encode())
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
    (OUT / "stats.json").write_text(json.dumps({"stats": stats, "answers": len(lines), "minutes": round((time.monotonic() - started) / 60, 1), "done": ended, "references": len(done), "of": len(chosen)}))
    print((OUT / "stats.json").read_text(), flush=True)
    if os.environ.get("PUSH"):
        subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:{REF}"], check=False)


Service.get = get
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 1.0, 1, timeout=90) for _ in range(2))
works.at_crossref.gate = works.searches.gate  # the public pool: one request at a time
works.at_arxiv, works.at_europepmc, works.at_openlibrary, works.at_doi = Service("arXiv", CONTACT, 3.1, 1, timeout=60), Service("Europe PMC", CONTACT, 0.5, 1, timeout=60), Service("Open Library", CONTACT, 1.0, 1, timeout=60), Service("doi.org", CONTACT, 0.5, 1)
spec = importlib.util.spec_from_file_location("invented", Path(__file__).resolve().parents[1] / "tests" / "invented.py")
invented = importlib.util.module_from_spec(spec)
spec.loader.exec_module(invented)
FOLDER, LIMIT = Path("/tmp/sets"), 335 * 60
FOLDER.mkdir(exist_ok=True)
wanted = set(json.loads((Path(__file__).parent / "again.json").read_text()))
data = json.loads(invented.fetched("citeaudit", FOLDER))["data"]
chosen = sorted({one["citation"] for one in data if invented.mark(one["citation"])[:16] in wanted}, key=lambda text: invented.mark(text)[4:])
print(len(chosen), "of the tuning part", flush=True)
for name, most in (("gesis", None), ("chatgpt", None), ("neurips", None), ("citeaudit", None), ("changed", 600)):
    try:
        rows = [text for text, _ in invented.references(name, FOLDER)[:most]]
    except (OSError, SystemExit) as error:
        print(name, "is missing:", error, flush=True)
        continue
    print(len(rows), name, flush=True)
    chosen += rows
OUT.mkdir(parents=True, exist_ok=True)
for file in FOLDER.glob("*.csv"):
    (OUT / file.name).write_bytes(file.read_bytes())


def look(text: str) -> None:
    if time.monotonic() - started > LIMIT:
        return
    for again in range(3):
        try:
            work = works.known(identifiers(text), text)
            title = title_in(text)
            if not work["found"] and title and (people := families(text, title)):
                works.has_arxiv_of(people, title)
            if not work["unreached"] and not work.get("missed"):
                break
        except Exception:
            traceback.print_exc()
        time.sleep(30)
        works.wake()
    done.append(text)


def saving() -> None:
    while True:
        time.sleep(900)
        save()


threading.Thread(target=saving, daemon=True).start()
with ThreadPoolExecutor(12) as pool:
    list(pool.map(look, chosen))
save(ended=True)
