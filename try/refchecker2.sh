# The references whose "et al." or year was lost on the way to RefChecker, once more, as a person would write them; goes away.
mkdir -p /tmp/said
academic-refchecker --paper try/out2/again.bib --report-file /tmp/said/again.json --report-format json --output-file /tmp/said/again.txt > /tmp/said/again.log 2>&1
tail -c 20000 /tmp/said/again.log > /tmp/x.log && mv /tmp/x.log /tmp/said/again.log
cd /tmp/said && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm "What RefChecker says of those" && git push -q -f "$PUSH" HEAD:refs/bench/refchecker2
