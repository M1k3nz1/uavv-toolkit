#!/bin/bash
# Namespace-adapted replacement of the original bridge init script (Excentis/TJC).
# Runs inside the 'emu' network namespace; eth0/eth1 are the bridge ports (left/right), eth2 is the management port.
ACTION=$1; BR=${2:-bridge0}; P0=eth0; P1=eth1
clear_all() {
  tc qdisc del dev $P0 root 2>/dev/null
  tc qdisc del dev $P1 root 2>/dev/null
  ip link set dev $BR down 2>/dev/null
  ip link del $BR 2>/dev/null
  return 0
}
case "$ACTION" in
  clear) clear_all ;;
  apply)
    clear_all
    ip link add name $BR type bridge stp_state 0
    ip link set dev $P0 master $BR
    ip link set dev $P1 master $BR
    for p in $P0 $P1 $BR; do ip link set dev $p up; done
    for p in $P0 $P1; do
      ip link set dev $p txqueuelen 1000
      tc qdisc add dev $p root handle 1: htb
      tc class add dev $p parent 1: classid 1:1 htb rate 500mbit ceil 500mbit
    done ;;
  *) echo "usage: $0 clear|apply [bridge]"; exit 1 ;;
esac
