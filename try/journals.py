"""How many papers of a journal and a year Crossref and Europe PMC have, for the journals that the sets of the benchmark name; goes away."""
import hashlib, json, lzma, os, subprocess, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sayswhere.works import Service, Works  # noqa: E402
OUT, CONTACT = Path(sys.argv[1]), "https://github.com/SergeyChere/SaysWhere"
OUT.mkdir(parents=True, exist_ok=True)
started = time.monotonic()
kept, stats, lock, real = {}, {}, threading.Lock(), Service.get
def get(self, url, accept="application/json", none=(404,)):
    status, body = real(self, url, accept, none)
    count = stats.setdefault(self.name, [0, 0]); count[bool(self.trouble)] += 1
    if not self.trouble:
        if "/journals?" in url:  # what is asked of it
            data = json.loads(body)
            items = [{"title": one.get("title"), "breakdowns": {"dois-by-issued-year": (one.get("breakdowns") or {}).get("dois-by-issued-year")}} for one in (data.get("message") or {}).get("items") or []]
            body = json.dumps({"message": {"items": items}}, ensure_ascii=False).encode()
        with lock:
            kept[hashlib.sha256(url.encode()).hexdigest()[:32]] = status, body.decode("utf-8", "replace")
    return status, body
Service.get = get
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 1.0, 1, timeout=90) for _ in range(2))
works.at_europepmc = Service("Europe PMC", CONTACT, 0.5, 1, timeout=60)
troubles = []
wanted, missed = json.loads((Path(__file__).parent / "wanted.json").read_text()), []
def ask(one):
    for _ in range(4):
        said, silent = works.has_journal(one[0], one[1])
        if not silent:
            return
        troubles.append([one, silent, works.at_crossref.trouble, works.at_europepmc.trouble]); time.sleep(10); works.wake()
    missed.append(one)
def save(done):
    with lock:
        lines = [json.dumps([key, *value], ensure_ascii=False) for key, value in kept.items()]
    with lzma.open(OUT / "answers.jsonl.xz", "wt", encoding="utf-8") as out:
        out.write("\n".join(lines) + "\n")
    (OUT / "stats.json").write_text(json.dumps({"stats": stats, "answers": len(lines), "of": len(wanted), "missed": missed, "troubles": troubles[-40:], "minutes": round((time.monotonic() - started) / 60, 1), "done": done}))
    subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:refs/bench/journals2"], check=False)
with ThreadPoolExecutor(6) as pool:
    for n, _ in enumerate(pool.map(ask, wanted), 1):
        if n % 25 == 0:
            save(False)
save(True)
print(stats, len(missed))
