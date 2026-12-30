"""What the services answer about the references that went wrong, word for word; goes away."""
import hashlib, json, lzma, os, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
os.environ["SAYSWHERE_HOME"] = "/tmp/home"; Path("/tmp/home").mkdir(exist_ok=True)
from sayswhere import doubts  # noqa: E402
from sayswhere.reader import Reader  # noqa: E402
from sayswhere.works import Service, Works, identifiers  # noqa: E402
OUT, CONTACT = Path("/tmp/said"), "https://github.com/SergeyChere/SaysWhere"; OUT.mkdir(exist_ok=True)
real, LOG, NOW = Service.get, [], [""]
def get(self, url, *more, **named):
    status, body = real(self, url, *more, **named)
    LOG.append({"of": NOW[0], "at": self.name, "url": url, "status": status, "body": body.decode("utf-8", "replace")})
    return status, body
Service.get = get
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 0.3, 1, timeout=90) for _ in range(2)); works.at_crossref.gate = works.searches.gate
reader, out = Reader("", works=works), []
for entry in json.loads((ROOT / "try" / "diag_list.json").read_text()):
    NOW[0] = entry
    for left in (2, 1, 0):
        item, work, _ = reader.identify({"text": entry, "ids": identifiers(entry), "listed": True})
        if not doubts.unanswered(item) or not left: break
        time.sleep(30); works.wake()
    out.append({"entry": entry, "item": item, "work": {k: v for k, v in work.items() if k != "abstract"}, "wrong": doubts.wrong_with(item, entry), "small": doubts.slips(item, entry), "hand": doubts.unfound(item, entry), "unanswered": doubts.unanswered(item)})
(OUT / "diag.json").write_text(json.dumps(out, ensure_ascii=False, default=str))
with lzma.open(OUT / "diag.xz", "wt", encoding="utf-8") as f:
    for one in LOG: f.write(json.dumps([hashlib.sha256(one["url"].encode()).hexdigest()[:32], one["status"], one["body"], one["url"], one["of"][:60]], ensure_ascii=False) + "\n")
subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answer' && git push -q -f \"$PUSH\" HEAD:refs/bench/diag"], check=True)
