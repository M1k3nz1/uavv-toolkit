# UAV&V communication-fault testbed (namespace reproduction of the ESXi deployment)

Scripts that produced the reported replay results (patches already applied).

* `ns.sh up|down`   - namespaces left (UAV side) / emu (transparent bridge + sidekick) / right (brokers + tracker); mosquitto on 192.168.1.20 (middleware), .21 (edge), 10.200.0.1 (control)
* `netem_MQTT_init.sh` - bridge + tc init for the emulator (replacement for the original script)
* `patch.py`        - turns the original emulator agent (reference withheld for double-blind review) into the deployed copy: paths, broker address, paho-mqtt 2.x callback API (VERSION1), minimum fault duration 5 s -> 2 s
* `uav.py`, `tracker.py`, `common.py` - replay workload (5 UAVs, 20 Hz, ~380 B, QoS 1; tracker with 2 Hz commands); `common.py` also sets TCP_NODELAY on MQTT sockets
* `campaign.py`     - fault table, scheduling through `netem/scheduler`, metrics (`run`, `calib`, `summary`)
* `bulk.py`         - TCP goodput calibration

Run (as root): `dep/ns.sh up; python3 dep/campaign.py run all 2,5,10,30 3 full; python3 dep/campaign.py summary full`

Notes: (1) jitter is passed through the latency string ("Xms Yms") because the agent's JSON parser ignores the `jitter` key; (2) the position-error / staleness analysis samples the tracker state every 13.7 ms (an earlier 50 ms grid, locked to the 20 Hz telemetry, hid latencies below one period; raw data were re-analysed, nothing re-run); (3) bandwidth levels 32 and 64 kbit/s are additions to the original fault table.
