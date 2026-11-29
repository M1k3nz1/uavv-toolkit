import sys, time, json, csv
import paho.mqtt.client as mqtt
from common import *

edge, mid = sys.argv[1], sys.argv[2]
t0 = float(sys.argv[3]); tend = float(sys.argv[4]); out = sys.argv[5]
tel_rows = []; ack_rows = []

def mk(n):
    return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=n)

te = mk("tracker")
te.on_connect = lambda c, u, f, rc, p: c.subscribe("uav/+/tel", qos=1)
def on_tel(c, u, m):
    r = time.time(); d = json.loads(m.payload)
    tel_rows.append((r, d["u"], d["s"], d["t"], d["x"], d["y"], d["z"]))
te.on_message = on_tel

cc = mk("controller")
cc.on_connect = lambda c, u, f, rc, p: c.subscribe("ack/+", qos=1)
def on_ack(c, u, m):
    r = time.time(); d = json.loads(m.payload)
    ack_rows.append((r, d["u"], d["c"], d["t"]))
cc.on_message = on_ack

for cl, host in ((te, edge), (cc, mid)):
    for attempt in range(5):
        try:
            cl.connect(host, 1883, 30)
            break
        except Exception:
            time.sleep(1.0)
    cl.loop_start()

c = 0
while True:
    tt = t0 + c * 0.5
    if tt > tend - 4:
        break
    d = tt - time.time()
    if d > 0:
        time.sleep(d)
    for i in UAVS:
        cc.publish("cmd/%d" % i, json.dumps({"u": i, "c": c, "t": time.time()}), qos=1)
    c += 1
d = tend - time.time()
if d > 0:
    time.sleep(d)
with open(out + "/tel.csv", "w", newline="") as f:
    csv.writer(f).writerows(tel_rows)
with open(out + "/ack.csv", "w", newline="") as f:
    csv.writer(f).writerows(ack_rows)
json.dump({"ncmd": c}, open(out + "/ncmd.json", "w"))
