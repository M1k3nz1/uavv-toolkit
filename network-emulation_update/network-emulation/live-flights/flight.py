import os, sys, time, json, math
os.environ['MAVLINK20'] = '1'
from pymavlink import mavutil
LAT0 = float(sys.argv[1]); LON0 = float(sys.argv[2]); LAPS = int(sys.argv[3]); ST = sys.argv[4]
L = 100.0; ALT = 30.0; SPD = 5.0; M = 111320.0
def ll(n, e):
    return LAT0 + n / M, LON0 + e / (M * math.cos(math.radians(LAT0)))
m = mavutil.mavlink_connection('udpin:127.0.0.1:14550')
m.wait_heartbeat()
ts, tc = m.target_system, m.target_component
print('heartbeat', ts, tc, flush=True)
import threading
def _hb():
    while True:
        m.mav.heartbeat_send(6, 8, 0, 0, 0)
        time.sleep(1.0)
threading.Thread(target=_hb, daemon=True).start()
items = [(22, 0, 0, LAT0, LON0, ALT), (178, 1, SPD, 0, 0, 0)]
for k in range(LAPS):
    for (n, e) in ((L, 0), (L, L), (0, L), (0, 0)):
        la, lo = ll(n, e)
        items.append((16, 0, 8.0, la, lo, ALT))
m.mav.mission_count_send(ts, tc, len(items), 0)
t_up = time.time()
while True:
    r = m.recv_match(type=['MISSION_REQUEST_INT', 'MISSION_REQUEST', 'MISSION_ACK'], blocking=True, timeout=5)
    if r is None:
        if time.time() - t_up > 60:
            print('mission upload timeout', flush=True); sys.exit(1)
        m.mav.mission_count_send(ts, tc, len(items), 0)
        continue
    if r.get_type() == 'MISSION_ACK':
        print('mission ack', r.type, flush=True)
        break
    q = r.seq
    c, p1, p2, la, lo, al = items[q]
    fr = 6 if c in (22, 16) else 2
    yaw = float('nan') if c == 22 else 0
    m.mav.mission_item_int_send(ts, tc, q, fr, c, 1 if q == 0 else 0, 1, p1, p2, 0, yaw, int(la * 1e7), int(lo * 1e7), al)
def cmd(c, *p):
    m.mav.command_long_send(ts, tc, c, 0, *(list(p) + [0] * (7 - len(p))))
t0 = time.time(); armed = False
while time.time() - t0 < 180 and not armed:
    cmd(176, 1, 4, 4)
    cmd(400, 1)
    t1 = time.time()
    while time.time() - t1 < 2.0:
        h = m.recv_match(type='HEARTBEAT', blocking=True, timeout=1)
        if h is not None and h.get_srcSystem() == ts and (h.base_mode & 128):
            armed = True
            break
print('armed', armed, flush=True)
if not armed:
    sys.exit(2)
cmd(176, 1, 4, 4)
seq = 0; alt = 0.0; gs = 0.0; last = 0.0
while True:
    r = m.recv_match(type=['MISSION_CURRENT', 'LOCAL_POSITION_NED', 'STATUSTEXT'], blocking=True, timeout=1)
    if r is not None:
        t = r.get_type()
        if t == 'MISSION_CURRENT':
            seq = r.seq
        elif t == 'LOCAL_POSITION_NED':
            alt = -r.z; gs = math.hypot(r.vx, r.vy)
        else:
            print('px4:', r.text, flush=True)
    if time.time() - last > 1.0:
        json.dump({"t": time.time(), "seq": seq, "alt": alt, "gs": gs, "n": len(items)}, open(ST, 'w'))
        last = time.time()
