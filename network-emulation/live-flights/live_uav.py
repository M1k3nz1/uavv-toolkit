import sys, time, json, socket
import paho.mqtt.client as mqtt
from common import *
i = int(sys.argv[1]); ip = sys.argv[2]; edge = sys.argv[3]; mid = sys.argv[4]
t0 = float(sys.argv[5]); tend = float(sys.argv[6]); out = sys.argv[7]
def mk(name):
    return mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=name)
tel = mk("uav%d-tel" % i)
ctl = mk("uav%d-ctl" % i)
ctl.on_connect = lambda c, u, f, rc, p: c.subscribe("cmd/%d" % i, qos=1)
ctl.on_message = lambda c, u, m: ctl.publish("ack/%d" % i, m.payload, qos=1)
tel.max_inflight_messages_set(500)
for cl, host in ((tel, edge), (ctl, mid)):
    for attempt in range(5):
        try:
            cl.connect(host, 1883, 30, bind_address=ip)
            break
        except Exception:
            time.sleep(1.0)
    cl.loop_start()
sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.bind(('10.201.0.2', 9000))
sock.setblocking(False)
last = None; k = 0; skipped = 0
while True:
    tt = t0 + k / RATE
    if tt > tend:
        break
    d = tt - time.time()
    if d > 0:
        time.sleep(d)
    while True:
        try:
            last = json.loads(sock.recv(2048))
        except BlockingIOError:
            break
    now = time.time()
    if last is None or now - last["t"] > 1.0:
        skipped += 1; k += 1
        continue
    msg = json.dumps({"u": i, "s": k, "t": now, "x": round(last["x"], 3), "y": round(last["y"], 3), "z": round(last["z"], 3),
                      "vx": round(last["vx"], 3), "vy": round(last["vy"], 3), "pad": "x" * PAD})
    tel.publish("uav/%d/tel" % i, msg, qos=1)
    k += 1
time.sleep(3.0)
json.dump({"u": i, "n": k, "skipped": skipped}, open("%s/sent_%d.json" % (out, i), "w"))
tel.loop_stop(); ctl.loop_stop()
