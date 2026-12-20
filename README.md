# Workload Drain Review

**Standalone Windows, macOS, and Linux setup:** Python 3.11+. The server opens the app in your browser and runs on this computer only. Run `py -3 server.py` on Windows or `python3 server.py` on macOS/Linux. If the browser does not open, visit the localhost URL printed in the terminal. This repo includes the shared local UI, API, and opt-in history, so the combined workbench is not required. Install native YAML input support with `python -m pip install -r requirements-yaml.txt`, or use the documented JSON format.

Default address: http://127.0.0.1:8792/. Run `python verify.py` for this app and HTTP tests. This is an AI-assisted portfolio project; the linked Devpost award belongs to the original team. [Maintainer portfolio](https://github.com/KALAISELVISENTHILKUMAR).

Paste or upload Kubernetes YAML or JSON (Pod, Deployment, StatefulSet, DaemonSet or List). Missing readiness, overlapping probe timeouts, zero grace with a preStop hook and insufficient measured drain time are review signals. Pass optional options.drain_seconds to compare grace against observed drain time. No cluster access or deployment occurs.

Original implementation inspired by [the Devpost submission](https://devpost.com/software/shhhh).

Run tests from this folder with `python -m unittest discover -v`. Python 3.11+; install PyYAML for YAML import where offered (JSON is always supported).
