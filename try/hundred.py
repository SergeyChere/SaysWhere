"""What SaysWhere says of the references of a hundred papers of arXiv, and what the services answered; goes away."""
import faulthandler, importlib.util, json, lzma, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.environ["SAYSWHERE_HOME"] = "/tmp/home"; Path("/tmp/home").mkdir(exist_ok=True)
from sayswhere import doubts  # noqa: E402
from sayswhere.reader import Reader  # noqa: E402
from sayswhere.works import Service, Works  # noqa: E402
spec = importlib.util.spec_from_file_location("invented", ROOT / "tests" / "invented.py"); inv = importlib.util.module_from_spec(spec); spec.loader.exec_module(inv)
CONTACT, OUT, started = "https://github.com/SergeyChere/SaysWhere", Path("/tmp/said"), time.monotonic(); OUT.mkdir(exist_ok=True)
works = Works(CONTACT); works.mail = ""
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 0.3, 1, timeout=90) for _ in range(2)); works.at_crossref.gate = works.searches.gate
kept = inv.Kept(Path("/tmp/answers.sqlite"))
subprocess.run(["sh", "-c", f"cd {ROOT} && git fetch -q \"$PUSH\" refs/bench/hundred && git show FETCH_HEAD:answers.jsonl.xz > /tmp/warm.xz"], check=True)
for warm in (ROOT / "try" / "warm100.xz", Path("/tmp/warm.xz")):
    for line in lzma.open(warm, "rt", encoding="utf-8"):
        url, status, body = json.loads(line); kept.db.execute("insert or replace into answers values (?, ?, ?)", (url, status, body.encode()))
kept.db.commit(); Service.get = kept.over(Service.get)
reader, said, rows = Reader("", works=works), {}, []
for paper, sources in json.loads(lzma.open(ROOT / "try" / "sources100.xz", "rt", encoding="utf-8").read()):
    rows += [(paper, n, source) for n, (_, source) in enumerate(sources)]
from sayswhere.entries import title_in  # noqa: E402
rows.sort(key=lambda row: bool(title_in(row[2]["text"])))

def one(row):
    paper, n, source = row
    try:
        item, _, _ = reader.identify(source)
    except Exception as error:  # noqa: BLE001
        return row, {"error": f"{type(error).__name__}: {error}"[:300]}
    entry = source["text"]
    return row, {"item": item, "wrong": doubts.wrong_with(item, entry), "small": doubts.slips(item, entry), "by hand": doubts.unfound(item, entry), "open": bool(doubts.unanswered(item))}

def push(what):
    (OUT / "said.json").write_text(json.dumps([[p, n, s["text"], said[p, n]] for p, n, s in rows if (p, n) in said], ensure_ascii=False))
    with lzma.open(OUT / "answers.jsonl.xz", "wt", encoding="utf-8", preset=1) as out, kept.lock:
        for url, status, body in kept.db.execute("select asked, status, body from answers"):
            out.write(json.dumps([url, status, body.decode("utf-8", "replace")], ensure_ascii=False) + "\n")
    (OUT / "stage.txt").write_text(f"{what}: {len(said)} of {len(rows)}, {sum(s.get('open', False) for s in said.values())} open, after {(time.monotonic() - started) / 60:.0f} min\n")
    subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'A hundred papers' && git push -q -f \"$PUSH\" HEAD:refs/bench/hundred"], check=False)

last = time.monotonic() - 480; faulthandler.dump_traceback_later(345 * 60, exit=True)
for turn in range(3):
    todo = [row for row in rows if row[:2] not in said or said[row[:2]].get("open") or "error" in said[row[:2]]]
    if turn:
        time.sleep(120)
        works.wake()
    with ThreadPoolExecutor(16) as pool:
        for row, what in pool.map(one, todo):
            said[row[:2]] = what
            if time.monotonic() - last > 240:
                last = time.monotonic(); push(f"round {turn + 1}")
    push(f"round {turn + 1} done")
