"""The works of a year that are most like a reference, for the references that nobody has; goes away."""
import hashlib, json, lzma, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sayswhere.works import Service  # noqa: E402
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True)
service, started, kept, missed = Service("Crossref", "https://github.com/SergeyChere/SaysWhere", 0.2, 1, timeout=120), time.monotonic(), {}, []
wanted = json.loads((Path(__file__).parent / "urls.json").read_text())
def save(done):
    with lzma.open(OUT / "answers.jsonl.xz", "wt", encoding="utf-8") as out:
        out.write("\n".join(json.dumps([key, *value], ensure_ascii=False) for key, value in kept.items()) + "\n")
    (OUT / "stats.json").write_text(json.dumps({"answers": len(kept), "of": len(wanted), "missed": len(missed), "minutes": round((time.monotonic() - started) / 60, 1), "done": done}))
    subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What the services answered' && git push -q -f \"$PUSH\" HEAD:refs/bench/year2"], check=False)
for n, url in enumerate(wanted, 1):
    for _ in range(4):
        status, body = service.get(url)
        if not service.trouble:
            break
        time.sleep(15); service.failed = 0
    if service.trouble:
        missed.append(url); continue
    data = json.loads(body); items = (data.get("message") or {}).get("items") or []
    for one in items:
        for person in one.get("author") or []:
            for name in [name for name in person if name not in ("family", "given", "name")]:
                del person[name]
    kept[hashlib.sha256(url.encode()).hexdigest()[:32]] = status, json.dumps({"message": {"items": items}}, ensure_ascii=False)
    if n % 40 == 0:
        save(False)
save(True)
