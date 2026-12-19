# Step 3 - KPIs (efficiency, safety, environment) per mode, local and global: reference vs our plan
import csv, math, statistics, subprocess, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from common import sumo_binary, NET, ROUTES, ADDITIONALS, END, INCOMING, MODES

SCENARIOS = {"reference": None, "our_plan": "tls.add.xml"}
# SSM thresholds for a serious conflict, and radius of the local zone around D3/E3 [m]
TTC_CRIT, DRAC_CRIT, RADIUS = 1.5, 3.35, 50.0

# one SUMO run with edge outputs, emissions and SSM devices on every vehicle
def simulate(name, tls):
    open(f"kpi_{name}.add.xml", "w").write(
        f'<additional>\n  <edgeData id="traffic" file="kpi_{name}_edges.xml" period="{END}"/>\n'
        f'  <edgeData id="emis" type="emissions" file="kpi_{name}_emis.xml" period="{END}"/>\n</additional>')
    adds = ",".join([ADDITIONALS, f"kpi_{name}.add.xml"] + ([tls] if tls else []))
    subprocess.run([sumo_binary(), "-n", NET, "-r", ROUTES, "-a", adds, "--end", str(END),
                    "--no-step-log", "true", "--no-warnings", "true",
                    "--tripinfo-output", f"kpi_{name}_trips.xml", "--statistic-output", f"kpi_{name}_stats.xml",
                    "--device.emissions.probability", "1",
                    "--device.ssm.probability", "1", "--device.ssm.measures", "TTC DRAC",
                    "--device.ssm.thresholds", "3.0 3.0", "--device.ssm.file", f"kpi_{name}_ssm.xml"], check=True)

def analyse(name):
    k = {}
    centres = {j.get("id"): (float(j.get("x")), float(j.get("y")))
               for j in ET.parse(NET).getroot().iter("junction") if j.get("id") in INCOMING}
    # efficiency and emissions per mode (tripinfo)
    trips = ET.parse(f"kpi_{name}_trips.xml").getroot().findall("tripinfo")
    for vtype, mode in MODES.items():
        t = [x for x in trips if x.get("vType") == vtype]
        k[f"{mode}: arrived trips"] = len(t)
        k[f"{mode}: mean trip duration [s]"] = statistics.mean(float(x.get("duration")) for x in t)
        k[f"{mode}: mean time loss [s]"] = statistics.mean(float(x.get("timeLoss")) for x in t)
        k[f"{mode}: mean waiting time [s]"] = statistics.mean(float(x.get("waitingTime")) for x in t)
        if mode != "bike":
            k[f"{mode}: CO2 [kg]"] = sum(float(x.find("emissions").get("CO2_abs")) for x in t) / 1e6
            k[f"{mode}: NOx [g]"] = sum(float(x.find("emissions").get("NOx_abs")) for x in t) / 1e3
    stats = ET.parse(f"kpi_{name}_stats.xml").getroot()
    k["all: teleports"] = int(stats.find("teleports").get("total"))
    # local KPIs on the four approaches of D3 and E3 (edgeData)
    edges = {e.get("id"): e for e in ET.parse(f"kpi_{name}_edges.xml").getroot().iter("edge")}
    emis = {e.get("id"): e for e in ET.parse(f"kpi_{name}_emis.xml").getroot().iter("edge")}
    for J, es in INCOMING.items():
        k[f"{J}: time loss on approaches [veh.h]"] = sum(float(edges[e].get("timeLoss", 0)) for e in es if e in edges) / 3600
        k[f"{J}: vehicles entering approaches"] = sum(int(float(edges[e].get("entered", 0))) for e in es if e in edges)
        k[f"{J}: CO2 on approaches [kg]"] = sum(float(emis[e].get("CO2_abs", 0)) for e in es if e in emis) / 1e6
    def mode_of(veh):
        return "bike" if veh.startswith("bike_") else "bus" if veh.startswith("line") else "car"
    zones = ["network"] + list(INCOMING)
    count = {(z, mo, m): 0 for z in zones for mo in ("car", "bus", "bike") for m in ("TTC", "DRAC")}
    # safety: each conflict is logged once per vehicle, so it is counted only once (ego < foe)
    for c in ET.parse(f"kpi_{name}_ssm.xml").getroot().iter("conflict"):
        ego, foe = c.get("ego"), c.get("foe")
        if ego > foe:
            continue
        modes = {mode_of(ego), mode_of(foe)}
        for tag, m, crit, below in (("minTTC", "TTC", TTC_CRIT, True), ("maxDRAC", "DRAC", DRAC_CRIT, False)):
            e = c.find(tag)
            if e is None or e.get("value") in (None, "NA"):
                continue
            v = float(e.get("value"))
            if not ((v < crit) if below else (v > crit)):
                continue
            x, y = map(float, e.get("position").split(","))
            where = ["network"] + [J for J, (cx, cy) in centres.items() if math.hypot(x - cx, y - cy) <= RADIUS]
            for z in where:
                for mo in modes:
                    count[(z, mo, m)] += 1
    for (z, mo, m), n in count.items():
        label = "TTC < 1.5 s" if m == "TTC" else "DRAC > 3.35 m/s2"
        k[f"{'all' if z == 'network' else z}: {mo} conflicts {label}"] = n
    return k

import sys
if "--no-sim" not in sys.argv:
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda s: simulate(*s), SCENARIOS.items()))
res = {name: analyse(name) for name in SCENARIOS}

with open("kpi_results.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["KPI", "reference", "our_plan", "change [%]"])
    for key in res["reference"]:
        a, b = res["reference"][key], res["our_plan"][key]
        ch = f"{100 * (b - a) / a:+.1f}" if a else ""
        w.writerow([key, round(a, 2), round(b, 2), ch])
        print(f"{key:<42}{a:>12.2f}{b:>12.2f}{ch:>9}")
print("-> kpi_results.csv written")
