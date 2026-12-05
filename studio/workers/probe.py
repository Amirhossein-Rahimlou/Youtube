"""Hardware and capability probe of a worker PC. The code lives in agent.py (the worker agent is one file, so it
can be installed alone); this module keeps the old import path and is the `worker.selftest` task:
  python -m studio.workers.probe
"""
import json
import os
import sys

from studio.workers.agent import capabilities, gpus, hardware, metrics, ollama, ram_gb  # noqa: F401

if __name__ == "__main__":  # worker.selftest task
    hw, caps = hardware("."), capabilities(os.environ.get("STUDIO_OLLAMA_URL"))
    print(json.dumps({"hardware": hw, "metrics": metrics("."), "caps": caps}, indent=1))
    print(f"STUDIO_OUTPUT cores={hw['cores']}")
    print(f"STUDIO_OUTPUT caps={','.join(caps['list'])}")
    sys.exit(0)
