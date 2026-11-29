#!/bin/bash
# Namespace testbed: left (UAV islands) -- emu (transparent bridge + sidekick) -- right (brokers + tracker); eth2 = out-of-band control
B=/home/admin/netem/dep
down() {
  pkill -f "mosquitto -c $B/m" 2>/dev/null
  pkill -f "$B/sidekick.py" 2>/dev/null
  sleep 0.5
  for n in left emu right; do ip netns del $n 2>/dev/null; done
  ip link del mgmt0 2>/dev/null
  return 0
}
up() {
  down
  for n in left emu right; do ip netns add $n; ip netns exec $n ip link set lo up; done
  ip link add eth0 netns left type veth peer name eth0 netns emu
  ip link add eth1 netns emu type veth peer name eth0 netns right
  ip link add mgmt0 type veth peer name eth2 netns emu
  ip addr add 10.200.0.1/24 dev mgmt0; ip link set mgmt0 up
  ip netns exec emu ip addr add 10.200.0.2/24 dev eth2
  ip netns exec emu ip link set eth2 up
  for i in 1 2 3 4 5; do ip netns exec left ip addr add 192.168.1.1$i/24 dev eth0; done
  ip netns exec left ip link set eth0 up
  ip netns exec right ip addr add 192.168.1.20/24 dev eth0
  ip netns exec right ip addr add 192.168.1.21/24 dev eth0
  ip netns exec right ip link set eth0 up
  if which ethtool >/dev/null 2>&1; then
    for d in left:eth0 emu:eth0 emu:eth1 right:eth0; do ip netns exec ${d%%:*} ethtool -K ${d##*:} tso off gso off gro off 2>/dev/null; done
  fi
  ip netns exec emu $B/netem_MQTT_init.sh apply bridge0
  nohup ip netns exec right mosquitto -c $B/m20.conf >/dev/null 2>&1 &
  nohup ip netns exec right mosquitto -c $B/m21.conf >/dev/null 2>&1 &
  nohup mosquitto -c $B/mctl.conf >/dev/null 2>&1 &
  sleep 1.5
  echo "testbed up"
}
case "$1" in up) up ;; down) down ;; *) echo "usage: ns.sh up|down" ;; esac
