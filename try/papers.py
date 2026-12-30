"""A hundred papers of arXiv under an open licence, of many fields, half of them from before language models wrote; goes away."""
import json, random, re, subprocess, time, urllib.error, urllib.request
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree
import pypdfium2
OUT = Path("/tmp/said"); (OUT / "papers").mkdir(parents=True, exist_ok=True); started, last = time.monotonic(), [0.0]
AGENT = {"User-Agent": "SaysWhere/0.2 (+https://github.com/SergeyChere/SaysWhere)"}
OPEN = re.compile(r"creativecommons\.org/(?:licenses/by(?:-sa)?/|publicdomain/zero/)")
DAYS = {"old": ("2018-09-12", "2019-05-15", "2020-09-23", "2021-03-10", "2021-10-13", "2022-06-22"), "new": ("2026-10-14", "2026-11-04", "2026-11-18", "2026-12-02", "2026-12-16", "2026-12-23")}
FIELDS = {"cs.CL": 2, "cs.CV": 2, "cs.LG": 3, "cs.SE": 1, "cs.CR": 1, "cs.HC": 1, "cs": 3, "math": 6, "astro-ph": 3, "cond-mat": 4, "hep": 3, "quant-ph": 3, "physics": 4, "q-bio": 4, "stat": 3, "eess": 3, "econ": 2, "q-fin": 2}  # fifty
def ask(url, most=60_000_000):
    for wait in (10, 30, 60, 0):
        time.sleep(max(0.0, last[0] + 3.2 - time.monotonic())); last[0] = time.monotonic()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120) as answer: return answer.read(most)
        except urllib.error.HTTPError as error:
            print(url[:150], error.code, flush=True); wait = max(wait, int(error.headers.get("Retry-After") or 0)) if wait else 0
            if error.code == 404: return b""
        except Exception as error: print(url[:150], type(error).__name__, error, flush=True)
        time.sleep(wait)
    return b""
NS = {"o": "http://www.openarchives.org/OAI/2.0/", "a": "http://arxiv.org/OAI/arXiv/"}
def of_day(day):
    out, more = [], {"metadataPrefix": "arXiv", "from": day, "until": day}
    for _ in range(4):
        body = ask("https://oaipmh.arxiv.org/oai?" + urlencode({"verb": "ListRecords", **more}))
        if not body: break
        root = ElementTree.fromstring(body)
        for one in root.iterfind(".//a:arXiv", NS):
            said = {name: " ".join((one.findtext(f"a:{name}", "", NS) or "").split()) for name in ("id", "created", "title", "categories", "license", "journal-ref", "doi")}
            said["authors"] = [f"{who.findtext('a:forenames', '', NS)} {who.findtext('a:keyname', '', NS)}".strip() for who in one.iterfind(".//a:author", NS)]
            out.append({**said, "day": day})
        token = root.findtext(".//o:resumptionToken", "", NS)
        if not token: break
        more = {"resumptionToken": token}
    print(day, len(out), "records,", sum(bool(OPEN.search(one["license"])) for one in out), "open", flush=True)
    return out
def is_of(one, field):
    first = one["categories"].split()[0] if one["categories"] else ""
    return first == field or first.startswith(field + ".") or field in ("hep",) and first.startswith("hep-") or field == first
random.seed(20261230); chosen, notes = [], []
for age, days in DAYS.items():
    records = [one for day in days for one in of_day(day) if OPEN.search(one["license"]) and (one["created"] < "2022-11-01" if age == "old" else one["created"] >= "2026-09-01")]
    random.shuffle(records); taken = set()
    for field, count in FIELDS.items():
        got = 0
        for one in records:
            if got == count: break
            if one["id"] in taken or not is_of(one, field): continue
            taken.add(one["id"]); data = ask(f"https://export.arxiv.org/pdf/{one['id']}")
            why = "no PDF" if data[:5] != b"%PDF-" else "too large" if len(data) > 3_600_000 else ""
            if not why:
                try:
                    pdf = pypdfium2.PdfDocument(data); text = "\n".join(page.get_textpage().get_text_range() for page in pdf); pages = len(pdf)
                    why = "" if re.search(r"(?i)\b(?:references|bibliography|literature cited|works cited)\b", text) and pages > 3 else "no list of references"
                except Exception as error: why = f"unreadable {error}"
            if why: notes.append([age, field, one["id"], why, len(data)]); continue
            name = f"{age}-{one['id'].replace('/', '-')}.pdf"; (OUT / "papers" / name).write_bytes(data); got += 1
            chosen.append({**one, "age": age, "field": field, "file": name, "size": len(data), "pages": pages})
        if got < count: notes.append([age, field, "only", got, count])
        print(age, field, got, f"{(time.monotonic() - started) / 60:.1f} min", flush=True)
(OUT / "papers.json").write_text(json.dumps({"papers": chosen, "notes": notes}, ensure_ascii=False, indent=1))
print(len(chosen), "papers,", sum(one["size"] for one in chosen) / 1e6, "MB", notes)
subprocess.run(["sh", "-c", f"cd {OUT} && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm 'Papers under CC BY, CC BY-SA or CC0, named in papers.json' && git push -q -f \"$PUSH\" HEAD:refs/bench/papers"], check=True)
