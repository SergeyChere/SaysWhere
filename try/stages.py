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
    subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:refs/bench/stages"], check=False)
said, real = io.StringIO(), home.settings
home.settings = lambda: {"email": CONTACT, "openalex_key": ""}
with redirect_stdout(said):
    try: services.main()
    except Exception: traceback.print_exc(file=said)
home.settings = real
(OUT / "services.txt").write_text(said.getvalue()); push("services")
spec = importlib.util.spec_from_file_location("invented", ROOT / "tests" / "invented.py"); inv = importlib.util.module_from_spec(spec); spec.loader.exec_module(inv)
folder = HOME / "benchmark"; folder.mkdir(exist_ok=True)
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 0.3, 1, timeout=90) for _ in range(2)); works.at_crossref.gate = works.searches.gate
works.at_datacite.timeout = 90
Service.get = inv.Kept(folder / "answers.sqlite").over(Service.get)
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
run("own", [one["entry"] for one in json.loads((ROOT / "try" / "own.json").read_text())])
run("mixed", [entry for entry, _ in inv.references("mixed", folder)[:100]])
run("misspelt", [entry for entry, _ in inv.references("misspelt", folder)[:100]])
