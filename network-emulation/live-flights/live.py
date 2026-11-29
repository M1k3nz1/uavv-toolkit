#!/usr/bin/env python3
# Live-flight campaign: one real PX4 SITL UAV (jMAVSim or Gazebo, docker) + 4 replay UAVs, all through the emulator.
import os, sys, time, json, csv, math, bisect, subprocess
sys.path.insert(0, '/home/admin/netem/dep')
import campaign as C
import common as K
DEP = C.DEP; OUT = C.OUT; LV = '/home/admin/live'
PX = '/home/admin/uavv_gazebo/PX4-Autopilot'; INJ = '/home/admin/live/inj'
FCDIR = '/home/admin/Drone_Sec/uavv-resubmission/experiments/injections'
IMG = 'px4io/px4-dev-simulation-focal:latest'; CN = 'uavv_live'
HOME = (40.2120268, -8.4137479)

def sh(cmd, **kw):
    return subprocess.Popen(cmd, **kw)
def run(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout

def wire():
    run('ip link del vr0 2>/dev/null')
    run('ip link add vr0 type veth peer name vl0 netns left; ip addr add 10.201.0.1/30 dev vr0; ip link set vr0 up; '
        'ip netns exec left ip addr add 10.201.0.2/30 dev vl0; ip netns exec left ip link set vl0 up')

def start_sim(sim, log):
    run('docker rm -f %s 2>/dev/null' % CN)
    cmd = ['docker', 'run', '--rm', '-i', '--name', CN, '--network', 'host', '--user', '1001:1001',
           '-e', 'HOME=/tmp/home', '-e', 'HEADLESS=1', '-e', 'PX4_HOME_LAT=%.7f' % HOME[0], '-e', 'PX4_HOME_LON=%.7f' % HOME[1],
           '-e', 'PX4_HOME_ALT=50', '-v', PX + ':/src', '-v', INJ + ':' + FCDIR, '-w', '/src', IMG,
           'bash', '-c', 'mkdir -p /tmp/home && make px4_sitl ' + sim]
    return sh(cmd, stdout=open(log, 'w'), stderr=subprocess.STDOUT, stdin=subprocess.PIPE, preexec_fn=os.setsid)

def wait_for(path, text, timeout):
    t = time.time()
    while time.time() - t < timeout:
        try:
            if text in open(path, errors='replace').read():
                return True
        except Exception:
            pass
        time.sleep(1.0)
    return False

def make_truth(rd, T0):
    rows = [tuple(float(x) for x in l.split(',')) for l in open(rd + '/truth_1.csv') if l.count(',') == 5]
    ts = [r[0] for r in rows]
    def tr(i, trel):
        if i != 1:
            return K.truth(i, trel)
        t = T0 + trel
        j = bisect.bisect_left(ts, t)
        if j <= 0:
            r = rows[0]; return (r[1], r[2], r[3], r[4], r[5])
        if j >= len(rows):
            r = rows[-1]; return (r[1], r[2], r[3], r[4], r[5])
        a, b = rows[j - 1], rows[j]; w = (t - a[0]) / max(1e-9, b[0] - a[0])
        return tuple(a[k] + w * (b[k] - a[k]) for k in (1, 2, 3, 4, 5))
    return tr

def analyze_all_live(tag):
    rows = []
    rawd = "%s/%s/raw" % (OUT, tag)
    for d in sorted(os.listdir(rawd)):
        try:
            rd = rawd + "/" + d
            C.truth = make_truth(rd, json.load(open(rd + "/meta.json"))["T0"])
            rows.append(C.analyze(rd))
        except Exception as e:
            print("analyze fail", d, e)
    if rows:
        with open("%s/%s/results.csv" % (OUT, tag), "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    return rows

def run_live(name, D, rep, tag, ctl, truthf):
    rd = "%s/%s/raw/%s_D%g_r%d" % (OUT, tag, name, D, rep)
    os.makedirs(rd, exist_ok=True)
    T0 = time.time() + 6.0; TF = T0 + C.PRE; TEND = TF + D + C.POST
    procs = [sh(["ip", "netns", "exec", "right", "python3", DEP + "/tracker.py", C.EDGE, C.MID, str(T0), str(TEND + 4.5), rd])]
    procs.append(sh(["ip", "netns", "exec", "left", "python3", LV + "/live_uav.py", "1", C.uip(1), C.EDGE, C.MID, str(T0), str(TEND), rd]))
    for i in K.UAVS[1:]:
        procs.append(sh(["ip", "netns", "exec", "left", "python3", DEP + "/uav.py", str(i), C.uip(i), C.EDGE, C.MID, str(T0), str(TEND), rd]))
    ctl.pub("netem/scheduler", "G1:%.3f:%g" % (TF, D))
    time.sleep(max(0, TEND + 6.0 - time.time()))
    for p in procs:
        try:
            p.wait(15)
        except Exception:
            p.kill()
    ep = C.last_epochs(name, TF - 1)
    meta = {"name": name, "D": D, "rep": rep, "T0": T0, "TF": TF, "TEND": TEND, "cfg": C.CONDS[name]}
    if "ON" in ep:
        meta["trig_ms"] = (ep["ON"][0] - TF) * 1000.0; meta["apply_ms"] = (ep["ON"][1] - ep["ON"][0]) * 1000.0
    if "OFF" in ep:
        meta["off_ms"] = (ep["OFF"][0] - (TF + D)) * 1000.0
    json.dump(meta, open(rd + "/meta.json", "w"))
    with open(rd + "/truth_1.csv", "w") as f:
        for l in open(truthf):
            try:
                if T0 - 6 <= float(l.split(',')[0]) <= TEND + 6:
                    f.write(l)
            except ValueError:
                pass
    return rd

def main():
    sim = sys.argv[1]; names = sys.argv[2].split(','); durs = [float(x) for x in sys.argv[3].split(',')]; reps = int(sys.argv[4]); tag = sys.argv[5]
    est = len(names) * len(durs) * reps * (C.PRE + C.POST + 24 + sum(durs) / len(durs)) + 200
    laps = int(est / 70) + 4
    wd = "%s/%s" % (OUT, tag); os.makedirs(wd, exist_ok=True)
    subprocess.run([DEP + "/ns.sh", "up"]); wire()
    simlog = wd + "/sim_%s.log" % sim; truthf = wd + "/truth_live.csv"; st = wd + "/flight_status.json"
    sp = start_sim(sim, simlog); fp = tp = None
    try:
        print("waiting for PX4 (%s) ..." % sim, flush=True)
        if not wait_for(simlog, "notify positive", 900):
            print("PX4 not ready; see", simlog); return
        time.sleep(3)
        tp = sh(["python3", "-u", LV + "/tel_fwd.py", truthf], stdout=open(wd + "/tel_fwd.log", "w"), stderr=subprocess.STDOUT)
        time.sleep(2)
        fp = sh(["python3", "-u", LV + "/flight.py", str(HOME[0]), str(HOME[1]), str(laps), st], stdout=open(wd + "/flight.log", "w"), stderr=subprocess.STDOUT)
        t = time.time(); ok = False
        while time.time() - t < 240:
            time.sleep(2)
            try:
                s = json.load(open(st))
                if s["seq"] >= 4 and s["gs"] > 3.5 and time.time() - s["t"] < 5:
                    ok = True; break
            except Exception:
                pass
        print("cruise reached:", ok, flush=True)
        if not ok:
            return
        ctl = C.Ctl()
        for name in names:
            C.write_setup(C.CONDS[name]); p = C.start_sidekick()
            for D in durs:
                for rep in range(1, reps + 1):
                    t1 = time.time(); run_live(name, D, rep, tag, ctl, truthf)
                    print("done", sim, name, D, rep, "%.0fs" % (time.time() - t1), json.load(open(st)).get("seq"), flush=True)
            C.stop_sidekick(p)
    finally:
        for p in (fp, tp):
            if p:
                p.terminate()
        run("docker kill %s >/dev/null 2>&1; ip link del vr0 2>/dev/null" % CN)
    C.analyze_all = analyze_all_live
    C.summary(tag)

if __name__ == "__main__":
    main()
