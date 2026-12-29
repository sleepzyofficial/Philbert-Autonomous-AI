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

Open this notebook in Colab:

```python
!git clone https://github.com/YOUR_USERNAME/philbert.git
%cd philbert
!pip install -r requirements.txt
!python -m philbert &
```

Replace `YOUR_USERNAME` with your actual GitHub username. After cloning, run the server cell and visit the public URL that Colab provides (you may need to add a tunnel/ngrok cell if you want remote access).

## Requirements

See `requirements.txt` for dependencies.

## License

MIT — use responsibly.