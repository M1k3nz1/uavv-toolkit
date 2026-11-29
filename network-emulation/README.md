# Communication-fault evaluation: emulator testbed and live-flight check

This folder adds the artifacts behind RQ6 (communication faults) of the paper. It contains no author information.

| Folder | Content |
|---|---|
| `testbed/` | Reproduction of the two-switch deployment with Linux network namespaces (UAV side, inline emulator, platform side), the replay workload (5 UAVs, 20 Hz, ~380 B, MQTT QoS 1, tracker with 2 Hz commands), the fault table and the campaign driver. Produces the 252-run replay campaign. |
| `live-flights/` | Live-flight check: UAV 1 flown as a real PX4 1.13 SITL instance (jMAVSim or Gazebo) whose MAVLink position stream is bridged to the same MQTT/tracker chain through the emulator; UAVs 2-5 stay replayed. |
| `results/` | `live_vs_replay_per_uav.csv`: per-UAV latency (p50, p95), tracker position error (mean, max) and staleness for the live UAV (UAV 1) and a replayed UAV (UAV 2), both simulators, six conditions, 10 s and 30 s faults (median of 3 repetitions). |
| `figures/` | TikZ source and preview of the deployment figure (Fig. 2). |

The original emulator agent is not redistributed here (its reference is withheld for double-blind review); `testbed/patch.py` turns it into the deployed copy.

## Live-flight check in short

* Mission: 100 m square, 30 m altitude, 5 m/s, laps repeated for the whole campaign; one continuous mission per simulator.
* Conditions: gold, RTT 50 ms, jitter 50+-15 ms, 10 % loss, 150 and 32 kbit/s; faults of 10 s and 30 s; three repetitions (36 fault windows per simulator).
* The toolkit's fault injector is **disabled** for these runs: the default fault configuration of the PX4 build freezes the GPS within 78 m of the first waypoint, which corrupts the flight. Use a copy of the fault file with the injection radius set to 1 m at location (0, 0) and mount it where `live.py` expects it (`INJ`).
* The metrics of `campaign.py` aggregate all five UAVs, so `an.py` recomputes latency and error per UAV (UAV 1 live versus UAV 2 replayed). Truth for UAV 1 is PX4's own 50 Hz local position.
* PX4 1.13 prints no "ready for takeoff" message; the driver waits for `notify positive` (after `home set`). A 1 Hz GCS heartbeat is needed, otherwise PX4 raises a no-datalink failsafe and lands.

Run (as root, PX4 docker image and the testbed dependencies available):

    python3 live.py <jmavsim|gazebo> gold,rtt50,bw32,bw150,loss10,jit50 10,30 3 <tag>
    python3 an.py <tag>

## Results (median over 3 repetitions, 10 s faults; p95 latency in ms / mean tracker error in m)

| Condition | Replay (UAV 2) | jMAVSim (UAV 1) | Gazebo (UAV 1) |
|---|---|---|---|
| Gold | 0.6 / 0.1 | 0.9 / 0.2 | 1.0 / 0.2 |
| RTT 50 ms | 25.6 / 0.3 | 25.6 / 0.3 | 25.6 / 0.3 |
| Jitter 50+-15 ms | 32.0 / 0.3 | 31.9 / 0.3 | 31.8 / 0.3 |
| Loss 10 % | 50.4 / 0.2 | 114.1 / 0.3 | 175.6 / 0.3 |
| 150 kbit/s | 0.7 / 0.1 | 1.0 / 0.2 | 1.2 / 0.2 |
| 32 kbit/s | 5642 / 14.4 | 5902 / 15.3 | 5903 / 13.8 |

Deterministic effects (RTT, jitter, bandwidth) are the same for the live and replayed UAVs and for both simulators. Only the p95 tail under 10 % loss is longer for the live UAV; with three repetitions we do not attribute it to either simulator. Limits: one live UAV, six conditions, three repetitions, the emulator on namespaces instead of the ESXi deployment; the simulator running at real-time speed was not verified separately.
