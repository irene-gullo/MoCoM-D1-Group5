# Settings shared by all the scripts (file names, approaches of D3 and E3, SUMO launcher)
import os, shutil, subprocess, xml.etree.ElementTree as ET

def sumo_binary():
    exe = shutil.which("sumo")
    if exe:
        return exe
    import sumo
    return os.path.join(sumo.SUMO_HOME, "bin", "sumo")

NET = "ff.net.xml"
ROUTES = "ff_heterogeneous.rou.xml,bikes1.rou.xml,buses.rou.xml"
ADDITIONALS = "busstops.add.xml"
END = 3600
# incoming edges of our two intersections (used for the local KPIs)
INCOMING = {"D3": ["D4D3", "E3D3", "D2D3", "C3D3"], "E3": ["E4E3", "F3E3", "E2E3", "D3E3"]}
MODES = {"car": "car", "bus": "bus", "DEFAULT_BIKETYPE": "bike"}

def run_sumo(extra_args):
    cmd = [sumo_binary(), "-n", NET, "-r", ROUTES, "--end", str(END), "--no-step-log", "true"] + extra_args
    subprocess.run(cmd, check=True)
