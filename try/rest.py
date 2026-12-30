"""The program on the few references that could not be judged on what was recorded; goes away."""
import importlib.util, json, lzma, os, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); os.environ["SAYSWHERE_HOME"] = "/tmp/home"; Path("/tmp/home").mkdir(exist_ok=True)
from sayswhere.reader import Reader  # noqa: E402
from sayswhere.works import Service, Works  # noqa: E402
spec = importlib.util.spec_from_file_location("invented", ROOT / "tests" / "invented.py"); inv = importlib.util.module_from_spec(spec); spec.loader.exec_module(inv)
CONTACT, OUT = "https://github.com/SergeyChere/SaysWhere", Path("/tmp/said"); OUT.mkdir(exist_ok=True)
works = Works(CONTACT)
works.searches, works.at_crossref = (Service("Crossref", CONTACT, 1.0, 1, timeout=90) for _ in range(2)); works.at_crossref.gate = works.searches.gate
kept = inv.Kept(Path("/tmp/answers.sqlite"))
for line in lzma.open(ROOT / "try" / "warm.xz", "rt", encoding="utf-8"):
    url, status, body = json.loads(line); kept.db.execute("insert or replace into answers values (?, ?, ?)", (url, status, body.encode()))
kept.db.commit(); Service.get = kept.over(Service.get)
reader, out = Reader("", works=works), []
for entry in json.loads((ROOT / "try" / "rest.json").read_text()):
    out.append([entry, *inv.verdict(reader, entry)])
(OUT / "rest.json").write_text(json.dumps(out, ensure_ascii=False)); (OUT / "stage.txt").write_text(f"{len(out)}\n")
subprocess.run(["sh", "-c", f"cd {OUT} && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'The rest' && git push -q -f \"$PUSH\" HEAD:refs/bench/rest2"], check=False)
