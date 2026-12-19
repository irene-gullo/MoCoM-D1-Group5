# Step 2 - Webster's method for D3 and E3
import json
data = json.load(open("movements.json"))
mov = {tuple(k.split("|")): v for k, v in data["movements"].items()}
peak = data["peak_factor"]
# saturation flow [veh/h/lane], permissive left = 1.5 car, bus = 2 cars, lost time per stage [s]
S, LEFT_EQ, BUS_EQ, LOST_PER_STAGE = 1800, 1.5, 2.0, 4.0

def q(J, a, b):
    return (mov.get((J, a, b, "car"), 0) + BUS_EQ * mov.get((J, a, b, "bus"), 0)) * peak[a]

# optimal cycle C = (1.5L + 5)/(1 - Y), effective greens proportional to the critical ratios y
def webster(y, n_stages):
    L = LOST_PER_STAGE * n_stages
    Y = sum(y)
    C = (1.5 * L + 5) / (1 - Y)
    return dict(y=[round(v, 3) for v in y], Y=round(Y, 3), L=L, C=round(C, 1),
                effective_greens=[round((C - L) * v / Y, 1) for v in y])

# for each approach: destination edges of the (right, straight, left) movements
D3 = {"D4D3": ("D3C3", "D3D2", "D3E3"), "D2D3": ("D3E3", "D3D4", "D3C3"),
      "E3D3": ("D3D4", "D3C3", "D3D2"), "C3D3": ("D3D2", "D3E3", "D3D4")}
E3 = {"E4E3": ("E3D3", "E3E2", "E3F3"), "E2E3": ("E3F3", "E3E4", "E3D3"),
      "F3E3": ("E3E4", "E3D3", "E3E2"), "D3E3": ("E3E2", "E3F3", "E3E4")}

print("=== D3: 2 stages (N-S / E-W), permissive lefts, 3 car lanes per approach (shared)")
lane = {a: (q("D3", a, r) + q("D3", a, s) + LEFT_EQ * q("D3", a, l)) / 3 for a, (r, s, l) in D3.items()}
print("   design flow per lane:", {k: round(v) for k, v in lane.items()})
print("  ", webster([max(lane["D4D3"], lane["D2D3"]) / S, max(lane["E3D3"], lane["C3D3"]) / S], 2))

print("=== E3: 4 stages (N-S straight+right / N-S protected left / E-W straight+right / E-W protected left)")
thr = {a: (q("E3", a, r) + q("E3", a, s)) / 2 for a, (r, s, l) in E3.items()}
left = {a: q("E3", a, l) for a, (r, s, l) in E3.items()}
print("   straight+right per lane:", {k: round(v) for k, v in thr.items()}, " left lane:", {k: round(v) for k, v in left.items()})
print("  ", webster([max(thr["E4E3"], thr["E2E3"]) / S, max(left["E4E3"], left["E2E3"]) / S,
                     max(thr["F3E3"], thr["D3E3"]) / S, max(left["F3E3"], left["D3E3"]) / S], 4))

# Webster's cycles give greens of 7-10 s: the cycles are lengthened (minimum green 12 s)
print("""
=> Chosen fixed-time plans (tls.add.xml): Webster's split, cycle lengthened so that every green >= 12 s
   D3: 2 stages, cycle 60 s (the 12-s minimum alone would give ~32 s; 60 s is a usual urban value that\n       leaves a margin for the peaks). The two critical ratios are close -> equal greens: 27 s / 27 s.
   E3: 4 stages with protected lefts, cycle 72 s (Webster ~62 s, raised by the 12-s minimum on the
       three smaller stages): 21 s N-S straight / 14 s N-S left / 13 s E-W straight / 12 s E-W left.""")
