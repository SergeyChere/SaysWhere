"""What Hallucinator (github.com/gianlucasb/hallucinator) says of the same four hundred references; goes away."""
import json, subprocess, time
from pathlib import Path
import hallucinator
from hallucinator import PdfExtractor, Reference, Validator, ValidatorConfig
ROOT, OUT, started = Path(__file__).resolve().parents[1], Path("/tmp/said"), time.monotonic(); OUT.mkdir(exist_ok=True)
def push(what):
    (OUT / "stage.txt").write_text(f"{what} after {(time.monotonic() - started) / 60:.1f} min\n")
    subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'What Hallucinator says' && git push -q -f \"$PUSH\" HEAD:refs/bench/hallucinator"], check=False)
extractor, version = PdfExtractor(), getattr(hallucinator, "__version__", "")
for name in ("right", "misplaced", "mixed", "misspelt"):
    entries, refs, out = json.loads((ROOT / "try" / "out" / f"{name}.json").read_text()), [], []
    for entry in entries:
        ref = extractor.parse_reference(entry)
        refs.append(ref if ref is not None and ref.title else Reference(entry))
    validator = Validator(ValidatorConfig())
    for begin in range(0, len(refs), 10):
        for entry, ref, said in zip(entries[begin:begin + 10], refs[begin:begin + 10], validator.check(refs[begin:begin + 10])):
            out.append({"entry": entry, "title": ref.title, "authors": list(ref.authors), "status": said.status, "source": said.source, "found": list(said.found_authors or [])[:6], "failed": list(said.failed_dbs or [])})
        (OUT / f"{name}.json").write_text(json.dumps(out, ensure_ascii=False)); push(f"{version} {name} {len(out)}")
push(f"{version} all")
