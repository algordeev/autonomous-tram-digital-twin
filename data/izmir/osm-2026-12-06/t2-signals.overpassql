[out:json][timeout:120];
relation(id:12342705,12342706)->.r;
way(r.r)["railway"="tram"]->.t;
(
  node(around.t:30)["highway"="traffic_signals"];
  node(around.t:30)["crossing"="traffic_signals"];
  node(around.t:30)["crossing:signals"="yes"];
  node(around.t:30)["railway"="signal"];
);
out body;
