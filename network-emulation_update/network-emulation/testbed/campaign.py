#!/usr/bin/env python3
import os, sys, time, json, csv, re, math, subprocess, itertools, statistics
import paho.mqtt.client as mqtt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

BASE = '/home/admin/netem'; DEP = BASE + '/dep'; OUT = BASE + '/results'
MID = '192.168.1.20'; EDGE = '192.168.1.21'; CTL = '10.200.0.1'
uip = lambda i: '192.168.1.%d' % (10 + i)
NOM = {"bw": "50000kbit", "jitter": "", "loss": "0%", "latency": "0ms"}
PRE, POST, REC = 8.0, 8.0, 4.0

def conds():
    c = {"gold": {}}
    for r in (2, 5, 10, 20, 50):
        c["rtt%d" % r] = {"latency": "%gms" % (r / 2.0)}
    for b, s in ((32, "32kbit"), (64, "64kbit"), (150, "150kbit"), (256, "256kbit"), (512, "512kbit"), (1000, "1mbit"), (5000, "5mbit"), (10000, "10mbit")):
        c["bw%d" % b] = {"bw": s}
    for l in (0.5, 1, 5, 10):
        c["loss%g" % l] = {"loss": "%g%%" % l}
    for r, j in ((10, 2), (20, 5), (50, 15)):
        c["jit%d" % r] = {"latency": "%gms %gms" % (r / 2.0, j / 2.0)}
    return c
CONDS = conds()

def write_setup(cfg):
    pairs = []
    for i in UAVS:
        for r in (MID, EDGE):
            pairs.append({"ip_left": uip(i), "ip_right": r})
    test = dict(NOM); test.update(cfg)
    g = {"id": "G1", "address_pairs": pairs,
         "configUP_nom": [NOM], "configDOWN_nom": [NOM], "configUP_test": [test], "configDOWN_test": [test]}
    json.dump({"groups": [g]}, open(DEP + "/setup.json", "w"), indent=1)

class Ctl:
    def __init__(self):
        self.msgs = []
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="campaign")
        self.c.on_connect = lambda c, u, f, rc, p: c.subscribe("netem/status")
        self.c.on_message = lambda c, u, m: self.msgs.append((time.time(), m.payload.decode(errors="replace")))
        self.c.connect(CTL, 1883, 30); self.c.loop_start()
    def pub(self, t, m):
        self.c.publish(t, m, qos=1)

def sh(cmd, **kw):
    return subprocess.Popen(cmd, **kw)

def start_sidekick():
    subprocess.run(["pkill", "-f", DEP + "/sidekick.py"]); time.sleep(0.5)
    log = open(OUT + "/sidekick.log", "a")
    p = sh(["ip", "netns", "exec", "emu", "python3", "-u", DEP + "/sidekick.py"], cwd=DEP, stdout=log, stderr=subprocess.STDOUT)
    for _ in range(60):
        time.sleep(0.5)
        if "Connected to MQTT Broker" in open(OUT + "/sidekick.log").read()[-3000:]:
            return p
    raise RuntimeError("sidekick did not connect")

def stop_sidekick(p):
    p.terminate()
    try:
        p.wait(5)
    except Exception:
        p.kill()

def last_epochs(tag, since):
    out = {}
    txt = open(OUT + "/sidekick.log").read()
    for m in re.finditer(r"(ON|OFF) CURRENT EPOCH G1:([0-9.]+):([0-9.]+)", txt):
        if float(m.group(2)) >= since:
            out[m.group(1)] = (float(m.group(2)), float(m.group(3)))
    return out

def run_once(name, D, rep, tag, ctl):
    rd = "%s/%s/raw/%s_D%g_r%d" % (OUT, tag, name, D, rep)
    os.makedirs(rd, exist_ok=True)
    T0 = time.time() + 6.0; TF = T0 + PRE; TEND = TF + D + POST
    procs = []
    procs.append(sh(["ip", "netns", "exec", "right", "python3", DEP + "/tracker.py", EDGE, MID, str(T0), str(TEND + 4.5), rd]))
    for i in UAVS:
        procs.append(sh(["ip", "netns", "exec", "left", "python3", DEP + "/uav.py", str(i), uip(i), EDGE, MID, str(T0), str(TEND), rd]))
    ctl.pub("netem/scheduler", "G1:%.3f:%g" % (TF, D))
    time.sleep(max(0, TEND + 6.0 - time.time()))
    for p in procs:
        try:
            p.wait(15)
        except Exception:
            p.kill()
    ep = last_epochs(name, TF - 1)
    meta = {"name": name, "D": D, "rep": rep, "T0": T0, "TF": TF, "TEND": TEND, "cfg": CONDS[name]}
    if "ON" in ep:
        meta["trig_ms"] = (ep["ON"][0] - TF) * 1000.0; meta["apply_ms"] = (ep["ON"][1] - ep["ON"][0]) * 1000.0
    if "OFF" in ep:
        meta["off_ms"] = (ep["OFF"][0] - (TF + D)) * 1000.0
    json.dump(meta, open(rd + "/meta.json", "w"))
    return rd

def pct(a, p):
    if not a:
        return float("nan")
    a = sorted(a); k = (len(a) - 1) * p / 100.0; f = int(k); c = min(f + 1, len(a) - 1)
    return a[f] + (a[c] - a[f]) * (k - f)

def rd_csv(fn):
    try:
        return [[float(x) for x in r] for r in csv.reader(open(fn))]
    except Exception:
        return []

def analyze(rd):
    m = json.load(open(rd + "/meta.json"))
    T0, TF, D, TEND = m["T0"], m["TF"], m["D"], m["TEND"]
    tel = rd_csv(rd + "/tel.csv"); ack = rd_csv(rd + "/ack.csv")
    nsent = {}
    for i in UAVS:
        try:
            nsent[i] = json.load(open("%s/sent_%d.json" % (rd, i)))["n"]
        except Exception:
            nsent[i] = 0
    ncmd = 0
    try:
        ncmd = json.load(open(rd + "/ncmd.json"))["ncmd"]
    except Exception:
        pass
    ph = lambda t: 0 if t < TF else (1 if t < TF + D else 2)
    lat = {0: [], 1: [], 2: []}; got = set()
    for r, u, s, t, x, y, z in tel:
        lat[ph(t)].append((r - t) * 1000.0); got.add((int(u), int(s)))
    sent_f = 0; deliv_f = 0
    for i in UAVS:
        for k in range(nsent[i]):
            if ph(T0 + k / RATE) == 1:
                sent_f += 1
                if (i, k) in got:
                    deliv_f += 1
    nall = sum(nsent.values())
    res = {"name": m["name"], "D": D, "rep": m["rep"], "n_sent": nall,
           "deliv_pct": 100.0 * len(got) / max(1, nall),
           "loss_f_pct": 100.0 * (sent_f - deliv_f) / max(1, sent_f),
           "lat_pre_p50": pct(lat[0], 50), "lat_f_p50": pct(lat[1], 50), "lat_f_p95": pct(lat[1], 95),
           "lat_f_max": max(lat[1]) if lat[1] else float("nan"), "lat_post_p95": pct(lat[2], 95)}
    errs_f = []; errs_pre = []; stale_f = []; gap = 0.0; recov = 0.0
    for i in UAVS:
        arr = sorted([(r, t, x, y) for r, u, s, t, x, y, z in tel if int(u) == i])
        if len(arr) > 1:
            rr = [a[0] for a in arr if TF <= a[0] <= TF + D + REC]
            for a, b in zip(rr, rr[1:]):
                gap = max(gap, b - a)
        j = -1; last_bad = None
        tau = TF - 5.0
        while tau < TF + D + REC:
            while j + 1 < len(arr) and arr[j + 1][0] <= tau:
                j += 1
            if j >= 0:
                r, t, x, y = arr[j]
                tx, ty, tz, vx, vy = truth(i, tau - T0)
                e = math.hypot(tx - x, ty - y); st = tau - t
                if tau < TF:
                    errs_pre.append(e)
                elif tau < TF + D:
                    errs_f.append(e); stale_f.append(st)
                elif st > 0.5:
                    last_bad = tau
            tau += 0.0137
        if last_bad is not None:
            recov = max(recov, last_bad - (TF + D))
    res.update({"gap_max_s": gap, "err_pre_mean": statistics.mean(errs_pre) if errs_pre else float("nan"),
                "err_f_mean": statistics.mean(errs_f) if errs_f else float("nan"), "err_f_p95": pct(errs_f, 95),
                "err_f_max": max(errs_f) if errs_f else float("nan"), "stale_f_max": max(stale_f) if stale_f else float("nan"),
                "recov_s": recov})
    rtt = {0: [], 1: [], 2: []}; gotc = set()
    for r, u, c, t in ack:
        rtt[ph(t)].append((r - t) * 1000.0); gotc.add((int(u), int(c)))
    sc = 0; dc = 0
    for c in range(ncmd):
        if ph(T0 + c * 0.5) == 1:
            for i in UAVS:
                sc += 1
                if (i, c) in gotc:
                    dc += 1
    res.update({"rtt_pre_p50": pct(rtt[0], 50), "rtt_f_p50": pct(rtt[1], 50), "rtt_f_p95": pct(rtt[1], 95),
                "ackloss_f_pct": 100.0 * (sc - dc) / max(1, sc),
                "trig_ms": m.get("trig_ms", float("nan")), "apply_ms": m.get("apply_ms", float("nan")), "off_ms": m.get("off_ms", float("nan"))})
    return res

def analyze_all(tag):
    rows = []
    rawd = "%s/%s/raw" % (OUT, tag)
    for d in sorted(os.listdir(rawd)):
        try:
            rows.append(analyze(rawd + "/" + d))
        except Exception as e:
            print("analyze fail", d, e)
    if rows:
        keys = list(rows[0].keys())
        with open("%s/%s/results.csv" % (OUT, tag), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    return rows

def summary(tag):
    rows = analyze_all(tag)
    g = {}
    for r in rows:
        g.setdefault((r["name"], r["D"]), []).append(r)
    keys = ["deliv_pct", "loss_f_pct", "lat_f_p50", "lat_f_p95", "err_f_mean", "err_f_max", "stale_f_max", "gap_max_s", "recov_s", "rtt_f_p50", "rtt_f_p95", "ackloss_f_pct", "trig_ms", "apply_ms"]
    print("cond D n | " + " ".join(k[:9] for k in keys))
    out = []
    for (n, D), rs in sorted(g.items(), key=lambda kv: (list(CONDS).index(kv[0][0]), kv[0][1])):
        vals = [statistics.median([x[k] for x in rs]) for k in keys]
        out.append([n, D, len(rs)] + vals)
        print("%-7s %-3g %d | " % (n, D, len(rs)) + " ".join("%.1f" % v for v in vals))
    with open("%s/%s/summary.csv" % (OUT, tag), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["cond", "D", "n"] + keys); w.writerows(out)

def run_campaign(names, durs, reps, tag):
    os.makedirs("%s/%s" % (OUT, tag), exist_ok=True)
    ctl = Ctl()
    for name in names:
        write_setup(CONDS[name])
        p = start_sidekick()
        for D in durs:
            for rep in range(1, reps + 1):
                t = time.time()
                run_once(name, D, rep, tag, ctl)
                print("done", name, D, rep, "%.0fs" % (time.time() - t), flush=True)
        stop_sidekick(p)
    summary(tag)

def calib(names, tag):
    os.makedirs("%s/%s" % (OUT, tag), exist_ok=True)
    ctl = Ctl(); rows = []
    for name in names:
        write_setup(CONDS[name]); p = start_sidekick()
        D = 14.0; TF = time.time() + 5.0
        ctl.pub("netem/scheduler", "G1:%.3f:%g" % (TF, D))
        kind = "bulk" if (name.startswith("bw") or name == "gold") else "ping"
        res = {"name": name, "kind": kind}
        if kind == "ping":
            time.sleep(max(0, TF + 2.0 - time.time()))
            o = subprocess.run(["ip", "netns", "exec", "left", "ping", "-I", uip(1), "-c", "36", "-i", "0.25", "-W", "1", MID], capture_output=True, text=True).stdout
            m1 = re.search(r"([0-9.]+)% packet loss", o); m2 = re.search(r"= ([0-9.]+)/([0-9.]+)/([0-9.]+)/([0-9.]+) ms", o)
            res["loss_pct"] = float(m1.group(1)) if m1 else float("nan")
            if m2:
                res["rtt_min"], res["rtt_avg"], res["rtt_max"], res["rtt_mdev"] = [float(m2.group(k)) for k in (1, 2, 3, 4)]
        else:
            fo = "%s/%s/bulk_%s.json" % (OUT, tag, name)
            ta = TF + 4.0; tb = TF + 12.0
            sv = sh(["ip", "netns", "exec", "right", "python3", DEP + "/bulk.py", "serve", EDGE, str(ta), str(tb), fo])
            time.sleep(1.0)
            cl = sh(["ip", "netns", "exec", "left", "python3", DEP + "/bulk.py", "send", uip(1), EDGE, str(tb)])
            time.sleep(max(0, tb + 4 - time.time()))
            for q in (cl, sv):
                try:
                    q.wait(10)
                except Exception:
                    q.kill()
            try:
                res["goodput_kbps"] = json.load(open(fo))["goodput_kbps"]
            except Exception:
                res["goodput_kbps"] = float("nan")
        time.sleep(max(0, TF + D + 2 - time.time()))
        stop_sidekick(p); rows.append(res); print(res, flush=True)
    keys = sorted(set(k for r in rows for k in r))
    with open("%s/%s/calib.csv" % (OUT, tag), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)

if __name__ == "__main__":
    mode = sys.argv[1]
    os.makedirs(OUT, exist_ok=True)
    if mode in ("run", "calib"):
        names = list(CONDS) if sys.argv[2] == "all" else sys.argv[2].split(",")
        if mode == "run":
            run_campaign(names, [float(x) for x in sys.argv[3].split(",")], int(sys.argv[4]), sys.argv[5])
        else:
            calib(names, sys.argv[3])
    elif mode == "summary":
        summary(sys.argv[2])
