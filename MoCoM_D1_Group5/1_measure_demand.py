# Step 1 - Turning-movement counts at D3 and E3 in a reference run, and peak factor per approach
import collections, json, xml.etree.ElementTree as ET
from common import run_sumo, ADDITIONALS, INCOMING, MODES

run_sumo(["-a", ADDITIONALS, "--vehroute-output", "vehroutes_base.xml", "--vehroute-output.exit-times", "true"])

hourly = collections.Counter()
per10 = collections.Counter()
# a movement at junction J = (edge ending in J, next edge starting in J)
for _, el in ET.iterparse("vehroutes_base.xml"):
    if el.tag == "vehicle":
        mode = MODES.get(el.get("type"), "other")
        route = el.find("route")
        if route is not None and route.get("exitTimes"):
            edges = route.get("edges").split()
            exits = [float(x) for x in route.get("exitTimes").split()]
            for a, b, t in zip(edges, edges[1:], exits):
                for J in INCOMING:
                    if a.endswith(J) and b.startswith(J):
                        hourly[(J, a, b, mode)] += 1
                        if mode == "car":
                            per10[(a, int(t // 600))] += 1
        el.clear()

# peak factor = busiest 10-min car flow x 6 / hourly car flow
peak = {}
for J, approaches in INCOMING.items():
    for a in approaches:
        tot = sum(v for (j, f, _, m), v in hourly.items() if f == a and m == "car")
        busiest = max(per10[(a, p)] for p in range(6))
        peak[a] = round(busiest * 6 / tot, 3)
        print(f"{J} {a}: {tot} cars/h, busiest 10 min = {busiest} -> peak factor {peak[a]}")

json.dump({"movements": {"|".join(k): v for k, v in sorted(hourly.items())}, "peak_factor": peak},
          open("movements.json", "w"), indent=1)
for k, v in sorted(hourly.items()):
    print("  ", *k, v)
print("-> movements.json written")
