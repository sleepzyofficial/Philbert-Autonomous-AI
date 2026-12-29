# Philbert

Philbert is an autonomous AI agent that runs on your machine (or in Google Colab).
It includes a web UI, a CLI, a goal manager, memory store, resource monitor, and more.

## Structure

```
philbert/
├── __init__.py
├── __main__.py
├── philbert.py        # Main orchestrator
├── communication.py   # Messaging / response system
├── console.py         # CLI interface
├── ui.py              # Web UI server
├── goals.py           # Goal manager
├── memory.py          # Memory store
├── reasoning.py       # Reasoning engine
├── executor.py        # Action executor
├── resources.py       # Resource monitor
├── auth.py            # Authentication helpers
├── security.py        # Security helpers
├── browser.py         # Browser automation
└── self_improvement.py # Self-improvement module
```

## Quick Start

### Local (your laptop)

```bash
cd philbert
pip install -r requirements.txt
python -m philbert
```

Then open `http://127.0.0.1:8765` in your browser, or use the CLI:

```bash
python -m philbert chat
python -m philbert send "hello"
python -m philbert status
```

### Google Colab

Open a new notebook at [colab.research.google.com](https://colab.research.google.com) and run:

```python
# Cell 1 — clone and install
!git clone https://github.com/sleepzyofficial/Philbert-Autonomous-AI.git
%cd Philbert-Autonomous-AI
!pip install -r requirements.txt
```

```python
# Cell 2 — start Philbert in the background
import subprocess
philbert_proc = subprocess.Popen(["python", "-m", "philbert", "ui"])
print("Philbert started, PID:", philbert_proc.pid)
```

```python
# Cell 3 — talk to him
import requests
print(requests.get("http://localhost:8765/api/status").json())
print(requests.post("http://localhost:8765/api/send", json={"message": "hello"}).json())
print(requests.get("http://localhost:8765/api/notifications").json())
```

```python
# Cell 4 (optional) — expose the UI in your browser with a tunnel
# Sign up free at dashboard.ngrok.com, get your authtoken, then:
!pip install pyngrok
from pyngrok import ngrok
ngrok.set_auth_token("YOUR_NGROK_TOKEN")
public_url = ngrok.connect(8765, "http")
print("Philbert UI:", public_url)
```

Note: Colab disconnects after ~90 minutes idle (free tier), so keep the tab open or interact regularly.

## Requirements

See `requirements.txt` for dependencies.

## License

MIT — use responsibly.