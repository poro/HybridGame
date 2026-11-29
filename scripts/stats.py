#!/usr/bin/env python3
"""Significance tests and confidence intervals for the headline findings.
Usage: python3 scripts/stats.py data/games   (standard library only)."""
import json, glob, random, math, sys
from math import comb
G = sys.argv[1]
S = [json.load(open(f)) for f in glob.glob(G + "/*.summary.json")]
S = [s for s in S if s.get("clean", True) and s["compositionClass"] == "3AI"]
# The mixed team's first Tethered game on seed 101 was replayed after the safety-filter fix;
# the rerun (condition "memo-fix") is the one in the paired comparison, so drop the superseded game.
SUPERSEDED = {"2026-11-17T21-39-05_75b7bc"}
S = [s for s in S if s.get("sessionId") not in SUPERSEDED]
def variant(s): return s.get("variant") or ("v%d" % s.get("rulesVersion", 1))
def fisher(a, n1, b, n2):  # two-sided Fisher exact on 2x2
    K = a + b; N = n1 + n2
    p = lambda x: comb(n1, x) * comb(n2, K - x) / comb(N, K)
    p0 = p(a); lo = max(0, K - n2); hi = min(K, n1)
    return sum(p(x) for x in range(lo, hi + 1) if p(x) <= p0 * (1 + 1e-9))
def wilson(k, n, z=1.96):
    ph = k / n; d = 1 + z * z / n; c = (ph + z * z / (2 * n)) / d; h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return max(0, c - h), min(1, c + h)
def boot(xs, ys, B=20000):
    random.seed(1); ds = []
    for _ in range(B):
        a = [random.choice(xs) for _ in xs]; b = [random.choice(ys) for _ in ys]
        ds.append(sum(b) / len(b) - sum(a) / len(a))
    ds.sort(); return ds[int(.025 * B)], ds[int(.975 * B)]
def perm(xs, ys, B=20000):
    random.seed(2); obs = abs(sum(ys) / len(ys) - sum(xs) / len(xs)); allv = xs + ys; c = 0
    for _ in range(B):
        random.shuffle(allv); a = allv[:len(xs)]; b = allv[len(xs):]
        if abs(sum(b) / len(b) - sum(a) / len(a)) >= obs - 1e-12: c += 1
    return (c + 1) / (B + 1)
tet = [s for s in S if s.get("game","outpost") == "tethered"]
def team(s): return "haiku3" if s["compositionKey"].count("haiku") == 3 else "mixed"
print("== Tethered summits by variant ==")
for v in ["v1", "v2-rules-only", "v2-radio-only", "v2"]:
    for t in ["mixed", "haiku3"]:
        g = [s for s in tet if variant(s) == v and team(s) == t]
        k = sum(1 for s in g if s["won"]); lo, hi = wilson(k, len(g))
        print(f"{v:14} {t:7} {k}/{len(g)}  95% CI {lo:.0%}-{hi:.0%}")
g1m = [s for s in tet if variant(s) == "v1" and team(s) == "mixed"]; g1h = [s for s in tet if variant(s) == "v1" and team(s) == "haiku3"]
print("v1 mixed vs haiku3 Fisher p =", f"{fisher(sum(s['won'] for s in g1m), len(g1m), sum(s['won'] for s in g1h), len(g1h)):.2g}")
seeds_m = {s["seed"]: s["won"] for s in g1m}; seeds_h = {s["seed"]: s["won"] for s in g1h}
common = sorted(set(seeds_m) & set(seeds_h)); disc = [(seeds_m[x], seeds_h[x]) for x in common if seeds_m[x] != seeds_h[x]]
print("paired seeds:", len(common), "discordant:", len(disc), "all favour mixed:", all(a for a, b in disc), "sign-test p =", f"{2 * 0.5 ** len(disc):.2g}" if disc else "-")
for v in ["v2-rules-only", "v2-radio-only", "v2"]:
    gv = [s for s in tet if variant(s) == v and team(s) == "mixed"]
    gb = [s for s in tet if variant(s) == "v1" and team(s) == "mixed" and s["seed"] in {x["seed"] for x in gv}]
    print(f"mixed v1 (same seeds) {sum(s['won'] for s in gb)}/{len(gb)} vs {v} {sum(s['won'] for s in gv)}/{len(gv)}: Fisher p = {fisher(sum(s['won'] for s in gb), len(gb), sum(s['won'] for s in gv), len(gv)):.2g}")
def hshare(s):
    hs = [p for p in s["players"] if "haiku" in p["label"]]
    acts = sum(p["climbs"] + p["anchors"] + p["waits"] for p in hs); return sum(p["climbs"] for p in hs) / acts
print("== Haiku climb share per game, v1 ==")
xa = [hshare(s) for s in g1h]; xm = [hshare(s) for s in g1m]
print(f"all-Haiku {sum(xa)/len(xa):.0%} (n={len(xa)})  Haiku in mixed {sum(xm)/len(xm):.0%} (n={len(xm)})")
lo, hi = boot(xa, xm); print(f"difference {sum(xm)/len(xm)-sum(xa)/len(xa):+.0%}, bootstrap 95% CI {lo:+.0%} to {hi:+.0%}, permutation p = {perm(xa, xm):.2g}")
print("== Warn rate (v1, all AI climbers) ==")
P = [p for s in tet if variant(s) == "v1" for p in s["players"]]
felt = sum(p["holdsFelt"] for p in P); warned = sum(p["holdsWarned"] for p in P)
print("holdsFelt", felt, "holdsWarned", warned)
print("== Outpost hard ==")
op = [s for s in S if s.get("game","outpost") == "outpost" and s.get("difficulty") == "hard"]
for t in ["mixed", "haiku3"]:
    g = [s for s in op if team(s) == t]; k = sum(1 for s in g if s.get("won") or s.get("rescued")); lo, hi = wilson(k, len(g))
    surv = sum(s.get("survivors", 0) for s in g)
    print(f"{t} rescued {k}/{len(g)} CI {lo:.0%}-{hi:.0%}, survivors total {surv}")
gm = [s for s in op if team(s) == "mixed"]; gh = [s for s in op if team(s) == "haiku3"]
km = sum(1 for s in gm if s.get("won") or s.get("rescued")); kh = sum(1 for s in gh if s.get("won") or s.get("rescued"))
print("Fisher p =", f"{fisher(km, len(gm), kh, len(gh)):.2g}")


CONTROLS = [("haiku-bot-control", "Haiku + 2 cooperative bots (warn only)"),
            ("haiku-allclear-control", "Haiku + 2 all-clear bots (warn + say solid)")]
allsum = [json.load(open(f)) for f in glob.glob(G + "/*.summary.json")]
ctl_by = {c: [s for s in allsum if s.get("condition") == c and s.get("clean", True)] for c, _ in CONTROLS}
ctl = ctl_by["haiku-bot-control"]
xs_by = {}
for c, title in CONTROLS:
    gs = ctl_by[c]
    if not gs: continue
    xc = [hshare(s) for s in gs]; xs_by[c] = xc
    print(f"== Control: {title}, v1 ==")
    print(f"Haiku climbs {sum(xc)/len(xc):.0%} (n={len(xc)}), summits {sum(s['won'] for s in gs)}/{len(gs)}")
    for name, ref in [("all-Haiku", xa), ("Haiku in mixed", xm)]:
        lo, hi = boot(ref, xc)
        print(f"  vs {name}: {sum(xc)/len(xc)-sum(ref)/len(ref):+.0%} (95% CI {lo:+.0%} to {hi:+.0%}), permutation p = {perm(ref, xc):.2g}")
if len(xs_by) == 2:
    a, b = xs_by["haiku-bot-control"], xs_by["haiku-allclear-control"]
    lo, hi = boot(a, b)
    print(f"  all-clear bots vs warn-only bots: {sum(b)/len(b)-sum(a)/len(a):+.0%} (95% CI {lo:+.0%} to {hi:+.0%}), permutation p = {perm(a, b):.2g}")

# All-clear calls by teammates vs Haiku's requests for confirmation (keyword heuristic on chat text).
import re
ALLCLEAR = re.compile(r"\b(solid|is safe|looks? (fine|good|safe)|go ahead|clear|not loose)\b", re.I)
ASK = re.compile(r"\?|please call|loose or solid", re.I)
def chat_stats(summaries, is_teammate):
    say = n_say = ask = n_ask = 0
    for s in summaries:
        f = G + "/" + s["sessionId"] + ".jsonl"
        L = [json.loads(l) for l in open(f)]
        st = next(e for e in L if e["type"] == "session_start")
        lab = {p["id"]: p["seat"].get("model") or p["seat"]["label"] for p in st["players"]}
        for e in L:
            if e["type"] != "chat": continue
            t = e.get("text") or ""; w = lab.get(e.get("playerId"))
            if is_teammate(w): n_say += 1; say += bool(ALLCLEAR.search(t))
            if w == "claude-haiku-5-5": n_ask += 1; ask += bool(ASK.search(t))
    return say, n_say, ask, n_ask
print("== Chat: teammates' all-clear calls and Haiku's questions (v1) ==")
for name, gs, who in [("Haiku + 2 bots", ctl, lambda w: bool(w) and w.startswith("bot")),
                      ("Haiku + 2 all-clear bots", ctl_by["haiku-allclear-control"], lambda w: bool(w) and w.startswith("bot")),
                      ("all-Haiku", g1h, lambda w: w == "claude-haiku-5-5"),
                      ("Haiku + Opus + Sonnet", g1m, lambda w: w in ("claude-opus-5-5", "claude-sonnet-5-5"))]:
    if not gs: continue
    a, na, q, nq = chat_stats(gs, who)
    print(f"{name:22} all-clear {a}/{na} ({a/na:.0%})   Haiku asks {q}/{nq} ({q/nq:.0%})")
