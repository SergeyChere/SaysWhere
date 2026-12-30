"""What SaysWhere says of the four hundred references; goes away."""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
os.environ["SAYSWHERE_HOME"] = "/tmp/home"; Path("/tmp/home").mkdir(exist_ok=True)
from sayswhere import doubts  # noqa: E402
from sayswhere.reader import Reader  # noqa: E402
from sayswhere.works import Service, Works, identifiers  # noqa: E402
OUT, CONTACT, started = Path("/tmp/said"), "https://github.com/SergeyChere/SaysWhere", time.monotonic(); OUT.mkdir(exist_ok=True)
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 0.3, 1, timeout=90) for _ in range(2)); works.at_crossref.gate = works.searches.gate
reader = Reader("", works=works)
def push(what):
    (OUT / "stage.txt").write_text(f"{what} after {(time.monotonic() - started) / 60:.1f} min\n")
    subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What SaysWhere says' && git push -q -f \"$PUSH\" HEAD:refs/bench/ours"], check=False)
def tell(entry):
    for left in (3, 2, 1, 0):
        item, _, _ = reader.identify({"text": entry, "ids": identifiers(entry), "listed": True})
        if not doubts.unanswered(item) or not left: break
        time.sleep(45); works.wake()
    kind = "wrong" if doubts.wrong_with(item, entry) else "small" if doubts.slips(item, entry) else "by hand" if doubts.unfound(item, entry) else "unknown" if doubts.unanswered(item) else ""
    return {"entry": entry, "kind": kind, "why": doubts.wrong_with(item, entry) or doubts.slips(item, entry), "title": item.get("title"), "offered": doubts.offered(item)}
for name in ("misplaced_first", "right", "misplaced", "mixed", "misspelt"):
    out = []
    with ThreadPoolExecutor(8) as pool:
        for n, one in enumerate(pool.map(tell, json.loads((ROOT / "try" / "out" / f"{name}.json").read_text())), 1):
            out.append(one)
            if n % 25 == 0: (OUT / f"{name}.json").write_text(json.dumps(out, ensure_ascii=False)); push(f"{name} {n}")
push("all")
