[out:json][timeout:90];
(
  relation["route"="tram"](38.38,27.05,38.46,27.17);
)->.r;
.r out body;
way(r.r)->.rw;
(
  way["railway"="tram"](38.38,27.05,38.46,27.17);
)->.tw;
(.rw; .tw;)->.allw;
.allw out body geom;
node(w.allw)["railway"~"crossing|level_crossing|tram_level_crossing|tram_crossing|tram_stop|stop|switch|signal|railway_crossing"]->.n1;
node(w.allw)["highway"="traffic_signals"]->.n2;
node(w.allw)["crossing"="traffic_signals"]->.n3;
(.n1;.n2;.n3;);
out body;
