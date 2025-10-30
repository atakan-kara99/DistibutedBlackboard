# Distributed Blackboard (Messaging System)

This repository contains a distributed blackboard implementation and a Mininet topology to run multiple server instances that form a replicated blackboard with leader election and propagation.

## Contents

- `server/` – server implementation and helper lab scripts.
  - `server.py` – main Bottle-based server implementing a distributed blackboard with leader election and propagation.
  - `lab1task1.py`, `lab1task2.py`, `lab1task3sce1.py`, `lab1task3sce2.py` – simple test clients / scenarios that post messages to servers.
  - `templates/` – HTML templates and static assets used by the web UI.
- `start_topology.py` – Mininet script that creates a simulated network and launches multiple server instances in xterms.
- `README.md` – this file.

## Quick overview

The project is a distributed replicated blackboard. Servers (hosts) run a Bottle web server and expose endpoints to post, modify and propagate board entries. A simple leader election (propagated ring-style) chooses a leader that coordinates writes and propagates the current board to other servers.

Key REST endpoints (on each server):
- `GET /` – HTML UI (index)
- `GET /board` – HTML rendering of the board
- `POST /board` – add a new entry (form field `entry`)
- `POST /board/<element_id>` – modify or delete an entry (form uses `entry` and `delete`)
- `POST /propagate` – used between servers to propagate full board state
- `POST /election` – leader election protocol messages

Server defaults:
- Binds to IP `10.1.0.<id>` and port `80`.
- Launch with `--id` and `--servers` to set the server id and list of servers in the network.

## Prerequisites

- Python 3.7+ (python3)
- pip
- On Linux (recommended) for `start_topology.py`: Mininet (and X11) to open xterms.

Python dependencies (install in your virtualenv):

```bash
python3 -m pip install --user bottle paste requests
```

Notes on Mininet and Windows:
- Mininet is Linux-native and not supported on plain Windows. To run `start_topology.py` you should use a Linux environment. Recommended approaches on Windows:
  - Use WSL2 (Ubuntu) with X server configured (e.g. VcXsrv) and install Mininet there.
  - Or use a Linux VM with GUI and Mininet installed.
- Installing Mininet: prefer your Linux distro packages; for Ubuntu the Mininet project has install scripts. See: http://mininet.org/download/ and the Mininet docs.

## Running the server (single instance)

1. Install Python dependencies as above.
2. Start a server instance (needs privileges to bind port 80; you can run with sudo or change the code to use a different port):

```bash
# run as root / with sudo (or run inside Mininet where IPs are available)
python3 server/server.py --id 1 --servers 10.1.0.1,10.1.0.2,10.1.0.3
```

3. Visit the server UI in a browser (if reachable):

```
http://10.1.0.1/
```

If running outside Mininet on localhost you will need to adapt the server IP and server list or use `/etc/hosts` entries and appropriate routing.

## Running the full topology (Mininet)

This script launches a Mininet topology, opens xterms for each server and runs the server script inside the simulated hosts.

1. Ensure Mininet is installed and accessible in your Linux environment.
2. Run:

```bash
# default runs 8 servers and launches xterms with each server
python3 start_topology.py --nb-servers 8 --script server/server.py
```

3. Mininet will open xterms and start the servers. Use the Mininet CLI (opened automatically) to inspect hosts and the network. Once servers are up, you can point a browser (from the Mininet host or via the NAT) to the server IPs (e.g. `http://10.1.0.1/`).

Important: Mininet's `makeTerm` opens xterm windows. If running under WSL, you must have an X server running on Windows and X11 forwarding configured.

## Running lab test scripts

Once servers are running (either in Mininet or manually started), you can run the helper test scripts in `server/` to generate load and test behavior:

```bash
python3 server/lab1task1.py
python3 server/lab1task2.py
python3 server/lab1task3sce1.py
python3 server/lab1task3sce2.py
```

These use `requests` to send POSTs to `http://10.1.0.X:80/board` and assume the servers are available at those IPs.

## Project structure

- `server/server.py` — main server and protocol
- `start_topology.py` — Mininet-based topology launcher
- `server/templates/` — HTML templates, static css/js used by the UI
- `server/lab1task*.py` — small client/test scripts used in the lab exercises

## Design notes

- Inputs: HTTP POST/GET requests from clients and other servers.
- Outputs: HTML pages for UI, HTTP responses and propagation messages to other servers.
- Success criteria: server accepts writes, a leader is elected and writes are propagated to all servers.
- Error modes: unreachable servers cause retries; leader election is re-triggered when leader can't be reached.

Edge cases to be aware of:
- Port 80 requires elevated privileges — use sudo or run inside Mininet where ports are virtualized.
- Running on Windows without Mininet: use WSL2 or a Linux VM.
- Network partitions in Mininet may cause retries/elections — that's part of the lab.

## Troubleshooting

- Bind errors on port 80: run with sudo or modify `server.py` to use a higher port for development (e.g., 8080).
- Cannot run `start_topology.py` on Windows: Mininet isn't supported on plain Windows — use WSL2 or a Linux VM.
- Xterm windows not showing: ensure an X server is running (VcXsrv or Xming) and your DISPLAY is configured.

## Development tips

- To test locally without Mininet, you can run multiple server processes on different ports/IPs by editing `server.py` (change `PORT` and `server_ip`) or by running them in Docker containers with the 10.1.0.0/24 network.
- The templates are standard Bottle templates located in `server/templates/`.

