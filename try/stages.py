"""The program as it is, asking the real services: whether they answer, titles in other words, mistakes of the pen, mixed references; goes away."""
import importlib.util, io, json, lzma, os, sqlite3, subprocess, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
OUT = Path("/tmp/answers"); OUT.mkdir(exist_ok=True); HOME = Path("/tmp/home"); HOME.mkdir(exist_ok=True); os.environ["SAYSWHERE_HOME"] = str(HOME)
from sayswhere import doubts, home, services  # noqa: E402
from sayswhere.reader import Reader  # noqa: E402
from sayswhere.works import Service, Works, identifiers  # noqa: E402
CONTACT, started = "https://github.com/SergeyChere/SaysWhere", time.monotonic()
def push(what):
    db = HOME / "benchmark" / "answers.sqlite"
    if db.exists():
        con = sqlite3.connect(db)
        with lzma.open(OUT / "answers.jsonl.xz", "wt", encoding="utf-8") as out:
            for url, status, body in con.execute("select asked, status, body from answers"):
                out.write(json.dumps([url, status, body.decode("utf-8", "replace") if isinstance(body, bytes) else body], ensure_ascii=False) + "\n")
        con.close()
    (OUT / "stage.txt").write_text(f"{what} after {(time.monotonic() - started) / 60:.1f} min\n")
    subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:refs/bench/stages2"], check=False)
said, real = io.StringIO(), home.settings
home.settings = lambda: {"email": CONTACT, "openalex_key": ""}
with redirect_stdout(said):
    try: services.main()
    except Exception: traceback.print_exc(file=said)
home.settings = real
(OUT / "services.txt").write_text(said.getvalue()); push("services")
spec = importlib.util.spec_from_file_location("invented", ROOT / "tests" / "invented.py"); inv = importlib.util.module_from_spec(spec); spec.loader.exec_module(inv)
folder = HOME / "benchmark"; folder.mkdir(exist_ok=True)
kept = inv.Kept(folder / "answers.sqlite")
with lzma.open(ROOT / "try" / "warm.xz", "rt", encoding="utf-8") as warm:  # what has been answered an hour ago
    for line in warm:
        asked, status, body = json.loads(line)
        kept.db.execute("insert or replace into answers values (?, ?, ?)", (asked, status, (body or "").encode()))
    kept.db.commit()
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 0.3, 1, timeout=90) for _ in range(2)); works.at_crossref.gate = works.searches.gate
works.at_datacite.timeout = 90
plain = Service.get
Service.get = kept.over(plain)
reader = Reader("", works=works)
def tell(entry):
    for left in (3, 2, 1, 0):
        item, _, _ = reader.identify({"text": entry, "ids": identifiers(entry), "listed": True})
        if not doubts.unanswered(item) or not left: break
        time.sleep(45); works.wake()
    kind = "wrong" if doubts.wrong_with(item, entry) else "small" if doubts.slips(item, entry) else "by hand" if doubts.unfound(item, entry) else "unknown" if doubts.unanswered(item) else ""
    return {"entry": entry, "kind": kind, "why": doubts.wrong_with(item, entry) or doubts.slips(item, entry), "doi": (item.get("ids") or {}).get("doi"), "title": item.get("title"), "offered": doubts.offered(item), "missed": item.get("missed")}
def run(name, entries):
    out = []
    with ThreadPoolExecutor(8) as pool:
        for n, one in enumerate(pool.map(tell, entries), 1):
            out.append(one)
            if n % 25 == 0: (OUT / f"{name}.json").write_text(json.dumps(out, ensure_ascii=False)); push(f"{name} {n}")
    (OUT / f"{name}.json").write_text(json.dumps(out, ensure_ascii=False)); push(name)

more, count = {}, 0
def trimmed(url, body):
    if "crossref" not in url: return body.decode("utf-8", "replace")
    data = json.loads(body); message = data.get("message") or {}; items = message.get("items") or []
    if "/journals?" in url:
        items = [{"title": one.get("title"), "ISSN": one.get("ISSN"), "breakdowns": {"dois-by-issued-year": (one.get("breakdowns") or {}).get("dois-by-issued-year")}} for one in items]
    for one in items:
        for person in one.get("author") or []:
            for name in [name for name in person if name not in ("family", "given", "name")]: del person[name]
    return json.dumps({"message": {"total-results": message.get("total-results"), "items": items}}, ensure_ascii=False)
def push_more(what):
    folder_ = Path("/tmp/more"); folder_.mkdir(exist_ok=True)
    with lzma.open(folder_ / "answers.jsonl.xz", "wt", encoding="utf-8") as out:
        for url, (status, body) in more.items(): out.write(json.dumps([url, status, body], ensure_ascii=False) + "\n")
    (folder_ / "stage.txt").write_text(f"{what} after {(time.monotonic() - started) / 60:.1f} min\n")
    subprocess.run(["sh", "-c", f"cd {folder_} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:refs/bench/more2"], check=False)
def ask(url):
    service = next(one for part, one in (("datacite", works.at_datacite), ("openlibrary", works.at_openlibrary), ("europepmc", works.at_europepmc), ("arxiv", works.at_arxiv), ("crossref", works.searches)) if part in url)
    for left in (3, 2, 1, 0):
        status, body = plain(service, url)
        if not service.trouble: return url, (status, trimmed(url, body) if status == 200 else "")
        time.sleep(20); works.wake()
    return url, None
def lists():
    """What else is to be asked, if somebody has laid a list there meanwhile; whether that was the last one."""
    got = subprocess.run("git fetch -q origin try-list && git show FETCH_HEAD:urls.json", shell=True, capture_output=True, text=True, cwd=ROOT)
    said = json.loads(got.stdout) if got.returncode == 0 and got.stdout.strip() else {"urls": [], "last": False}
    todo = [url for url in said["urls"] if url not in more]
    if todo:
        with ThreadPoolExecutor(8) as pool:
            for n, (url, answer) in enumerate(pool.map(ask, todo), 1):
                if answer: more[url] = answer
                if n % 100 == 0: push_more(f"{n} of {len(todo)}")
        push_more(f"all {len(todo)}")
    return said["last"]
said = {}
for url in ("https://api.crossref.org/journals?query=PLoS+Medicine&rows=20", *(f"https://api.crossref.org/journals/{issn}/works?filter=from-pub-date%3A2005%2Cuntil-pub-date%3A2005{more_}&rows=0" for issn in ("1549-1277", "1549-1676") for more_ in ("", "%2Ctype%3Ajournal-article", "%2Ctype%3Ajournal-article%2Ctype%3Aproceedings-article%2Ctype%3Abook-chapter"))):
    status, body = plain(works.searches, url); said[url] = [status, json.loads(trimmed(url, body)) if status == 200 else works.searches.trouble]
(OUT / "probe.json").write_text(json.dumps(said, ensure_ascii=False)); push("probe")
run("own", [one["entry"] for one in json.loads((ROOT / "try" / "own.json").read_text())])
run("misspelt", [entry for entry, _ in inv.references("misspelt", folder)[:100]])
last = lists()
run("mixed", [entry for entry, _ in inv.references("mixed", folder)[:100]])
while not (last := lists()) and time.monotonic() - started < 150 * 60: time.sleep(60)
