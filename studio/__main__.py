"""Studio command line.

  python -m studio serve [--host 0.0.0.0] [--port 8765]     controller + dashboard + scheduler
  python -m studio worker --server URL [--join TOKEN] [--name NAME] [--max-tasks 1] [--ollama http://127.0.0.1:11434]
                          [--advertise-ollama http://<this-pc-lan-ip>:11434]
  python -m studio worker-token                              one-time join token for a new worker (24 h)
  python -m studio ai-check                                  real call to every local model tier, prints latency and validity
  python -m studio tick                                      one scheduler run, prints what it decided
  python -m studio status                                    overview as JSON
  python -m studio backup | restore <file>                   database backup / restore (restore needs the server stopped)
"""
import argparse
import os
import json
import shutil
import sys
import time

from studio.config import load_dotenv


def main(argv=None):
    load_dotenv()
    ap = argparse.ArgumentParser(prog="python -m studio")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--host")
    s.add_argument("--port", type=int)
    s.add_argument("--tunnel", action="store_true", help="public https address via a free Cloudflare quick tunnel (workers anywhere)")
    w = sub.add_parser("worker")
    w.add_argument("--server", required=True)
    w.add_argument("--join")
    w.add_argument("--name")
    w.add_argument("--max-tasks", type=int, default=1)
    w.add_argument("--ollama", default=None, help="local Ollama URL to advertise for model work")
    w.add_argument("--advertise-ollama", default=None, help="URL the controller uses to reach this Ollama (LAN address)")
    w.add_argument("--state")
    w.add_argument("--once", action="store_true")
    rs = sub.add_parser("relay-setup", help="make relay.php for shared web hosting (workers anywhere)")
    rs.add_argument("--url", required=True, help="address where relay.php will be, e.g. https://studio.example.com")
    sub.add_parser("worker-token")
    sub.add_parser("ai-check")
    sub.add_parser("tick")
    sub.add_parser("status")
    sub.add_parser("backup")
    r = sub.add_parser("restore")
    r.add_argument("file")
    a = ap.parse_args(argv)

    if a.cmd == "worker":
        from studio.workers.agent import Worker
        Worker(a.server, a.state, a.name, a.join, a.max_tasks, a.ollama, a.advertise_ollama).run(once=a.once)
        return
    if a.cmd == "serve":
        import uvicorn
        from studio.orchestrator import Studio
        from studio.server.app import create_app
        from studio.server.app import lan_ips
        st = Studio()
        port = a.port or int(st.settings.get("server.port", 8765))
        print(f"dashboard: http://127.0.0.1:{port}   worker PCs use: " + ", ".join(f"http://{ip}:{port}" for ip in lan_ips()), flush=True)
        if os.name == "nt":
            print(f"if a worker PC cannot connect, allow the port once (PowerShell as administrator):\n"
                  f"  New-NetFirewallRule -DisplayName 'Studio {port}' -Direction Inbound -Protocol TCP -LocalPort {port} -Action Allow", flush=True)
        from studio import relay
        rcfg = relay.load(st.settings.path_setting("server.db_path").parent)
        if rcfg:
            os.environ.setdefault("STUDIO_PUBLIC_URL", rcfg["url"])
            st.relay = relay.Relay(rcfg["url"], rcfg["key"], port).start()
            print(f"relay: workers and dashboard anywhere use {rcfg['url']}", flush=True)
        if a.tunnel or str(st.settings.get("server.tunnel", "") or "").lower() == "cloudflare":
            from studio.tunnel import Tunnel
            st.tunnel = Tunnel(port, st.settings.path_setting("server.db_path").parent,
                               st.settings.get("server.relay", "https://ntfy.sh")).start()
            if st.tunnel.ready.wait(60):
                print(f"worker PCs anywhere use: {st.tunnel.url}  (dashboard there too; log in with the admin token)", flush=True)
            else:
                print("tunnel not up yet; it keeps trying (see messages above)", flush=True)
        uvicorn.run(create_app(st), host=a.host or st.settings.get("server.host", "0.0.0.0"), port=port, log_level="warning")
        return
    if a.cmd == "relay-setup":
        from studio import relay
        from studio.config import Settings
        out = relay.setup(Settings().path_setting("server.db_path").parent, a.url)
        print(f"relay files made in {out}")
        print(f"1. Upload relay.php and .htaccess from that folder into the folder of {a.url} on your host (file manager).")
        print("   Keep relay.php private: it holds the relay key.")
        print("2. Start the controller: python -m studio serve  (it connects to the relay by itself)")
        print(f"3. Open {a.url} in a browser: the dashboard opens; add workers there.")
        return
    if a.cmd == "restore":
        from studio.config import Settings
        dest = Settings().path_setting("server.db_path")
        if dest.exists():
            keep = dest.with_suffix(f".before-restore-{int(time.time())}.db")
            shutil.copy2(dest, keep)
            print(f"current database kept as {keep}")
        shutil.copy2(a.file, dest)
        for ext in ("-wal", "-shm"):
            p = dest.with_name(dest.name + ext)
            if p.exists():
                p.unlink()
        print(f"restored {a.file}")
        return
    from studio.orchestrator import Studio
    st = Studio()
    if a.cmd == "worker-token":
        print(st.registry.join_token())
    elif a.cmd == "backup":
        print(st.db.backup(st.settings.path_setting("server.backups_dir"), int(st.settings.get("server.backup_keep", 14))))
    elif a.cmd == "status":
        print(json.dumps(st.overview(), indent=1, default=str))
    elif a.cmd == "tick":
        from studio import scheduler
        print(json.dumps(scheduler.tick(st), indent=1, default=str))
    elif a.cmd == "ai-check":
        sys.exit(ai_check(st))


def ai_check(st):
    """Real end-to-end check of every local tier: one qa.hook call each (cache off), schema-validated."""
    from studio.ai import capabilities, schema as js
    cap = capabilities.get("qa.hook")
    prompt = ('Rate the opening of a YouTube documentary.\nOpening: "Boeing has 745 billion dollars of orders. '
              'This month it is cutting 2,500 jobs. How?"\nScores 0-10: clarity, curiosity, stakes. fix: one suggestion.\n'
              "Answer with JSON only, matching this JSON Schema:\n" + json.dumps(cap.schema))
    bad = 0
    for tier in st.settings.get("ai.models", {}):
        if tier == "cloud":
            continue
        model, conf, eps = st.gw.endpoints_for(tier)
        if not eps:
            print(f"{tier:6} {model:20} NOT FOUND on any endpoint (ollama pull {model})")
            bad += 1
            continue
        name, prov = eps[0]
        t = time.time()
        try:
            comp = prov.complete(model, prompt, schema=cap.schema, think=conf.get("think", False), ctx=conf.get("ctx", 8192), max_tokens=400)
            data = js.coerce(js.extract_json(comp.text), cap.schema)
            errs = js.validate(data, cap.schema)
            print(f"{tier:6} {model:20} {name:14} {time.time() - t:5.1f}s  {'valid JSON' if not errs else 'INVALID: ' + '; '.join(errs)}  {json.dumps(data)[:120]}")
            bad += bool(errs)
        except Exception as e:
            print(f"{tier:6} {model:20} {name:14} FAILED: {e}")
            bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    main()
