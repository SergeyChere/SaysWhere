# How quickly the services answer just now; goes away.
mkdir -p /tmp/said; out=/tmp/said/probe.txt
ask() { curl -s -o /tmp/body -D /tmp/head -m 60 -A "SaysWhere (https://github.com/SergeyChere/SaysWhere)" -w "%{http_code} first %{time_starttransfer}s all %{time_total}s %{size_download} bytes " "$1" >> $out; echo "$1" | cut -c1-150 >> $out; grep -i -E "^(x-rate|retry|x-api|x-concurr)" /tmp/head | tr -d '\r' | tr '\n' ' ' >> $out; echo >> $out; }
for turn in 1 2 3; do
  ask "https://api.crossref.org/works?query.bibliographic=Bertolotti+Non-invasive+imaging+through+opaque+scattering+layers&rows=5&select=DOI,title,author"
  ask "https://api.crossref.org/works/10.1038/nature11578"
  ask "https://api.crossref.org/journals?query=Nature+Photonics&rows=5"
  ask "https://api.crossref.org/journals/1749-4885/works?filter=from-pub-date:2018,until-pub-date:2018&rows=1000&select=DOI,title,author,issued,volume,page"
  ask "https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=TITLE:%22Non-invasive%20imaging%20through%20opaque%20scattering%20layers%22&format=json&pageSize=5"
  ask "https://export.arxiv.org/api/query?search_query=ti:%22Graphon+mean+field+systems%22&max_results=3"
  ask "https://api.datacite.org/dois?query=titles.title:%22Graphon+mean+field+systems%22&page%5Bsize%5D=3"
  ask "https://openlibrary.org/search.json?title=boats&limit=2"
  ask "https://doi.org/api/handles/10.1038/nature11578"
  sleep 5
done
cd /tmp/said && git init -q && git add -A && git -c user.name=try -c user.email=noreply@github.com commit -qm "How quickly they answer" && git push -q -f "$PUSH" HEAD:refs/bench/speed
