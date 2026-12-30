# What RefChecker (github.com/markrussinovich/refchecker) says of the same four hundred references, as BibTeX, without a language model; goes away.
mkdir -p /tmp/said; begun=$(date +%s)
push() { echo "$1 after $((($(date +%s) - begun) / 60)) min" > /tmp/said/stage.txt; (cd /tmp/said && rm -rf .git && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm "What RefChecker says" && git push -q -f "$PUSH" HEAD:refs/bench/refchecker); }
pip list 2>/dev/null | grep -i refchecker > /tmp/said/version.txt
for name in right misplaced mixed misspelt; do
  python - "$name" <<'PY'
import re, sys
from pathlib import Path
parts = re.split(r"\n\n(?=@)", Path(f"try/out/{sys.argv[1]}.bib").read_text(encoding="utf-8").strip())
for n in range(0, len(parts), 20):
    Path(f"/tmp/{sys.argv[1]}_{n // 20}.bib").write_text("\n\n".join(parts[n:n + 20]) + "\n", encoding="utf-8")
PY
  for part in 0 1 2 3 4; do
    timeout 3000 academic-refchecker --paper /tmp/${name}_$part.bib --report-file /tmp/said/${name}_$part.json --report-format json --output-file /tmp/said/${name}_$part.txt > /tmp/said/${name}_$part.log 2>&1
    tail -c 20000 /tmp/said/${name}_$part.log > /tmp/x.log && mv /tmp/x.log /tmp/said/${name}_$part.log
    push "$name $part"
  done
done
push all
