import os, sys, time, json, socket
os.environ['MAVLINK20'] = '1'
from pymavlink import mavutil
out = sys.argv[1]
m = mavutil.mavlink_connection('udpin:127.0.0.1:14540')
m.wait_heartbeat()
def req():
    m.mav.command_long_send(m.target_system, m.target_component, 511, 0, 32, 20000, 0, 0, 0, 0, 0)
req()
s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
f = open(out, 'w'); n = 0; last = time.time()
while True:
    msg = m.recv_match(type='LOCAL_POSITION_NED', blocking=True, timeout=2)
    now = time.time()
    if now - last > 5:
        req(); last = now
    if msg is None:
        continue
    d = {"t": now, "x": msg.x, "y": msg.y, "z": -msg.z, "vx": msg.vx, "vy": msg.vy}
    try:
        s.sendto(json.dumps(d).encode(), ('10.201.0.2', 9000))
    except OSError:
        pass
    f.write("%.4f,%.3f,%.3f,%.3f,%.3f,%.3f\n" % (now, msg.x, msg.y, -msg.z, msg.vx, msg.vy))
    n += 1
    if n % 25 == 0:
        f.flush()
