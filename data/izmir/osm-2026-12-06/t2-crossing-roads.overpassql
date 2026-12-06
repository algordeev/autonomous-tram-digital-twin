[out:json][timeout:120];
relation(id:12342705,12342706)->.r;
way(r.r)["railway"="tram"]->.t;
node(w.t)["railway"="tram_level_crossing"]->.x;
way(bn.x)["highway"]->.roads;
.roads out body geom;
.x out body;
