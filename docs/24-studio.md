# 24. Studio: local-AI controller, distributed workers, multi-channel scheduler

The studio (folder `studio/`) runs the whole production line from one controller PC with local models,
any number of worker PCs, and a dashboard. It adds to the existing system; it does not replace it.
Every stage still runs the same scripts in `pipeline/`, with the same gates (docs/10, 21, 22, 23).
The GitHub workflows keep working unchanged and can still be used by hand.

## 1. Audit: what depended on an online model before

| Part of the old system | Who did it | Now |
|---|---|---|
| Topic ideas, angles, titles | chat sessions with an online model | Python score from `research.py` numbers + `topic.angles` on the small local model |
| Research and fact list | chat sessions | `studio/research.py` (Wikipedia API, Google News RSS, any URL; no AI) + `research.facts` (small model), number-checked in Python |
| Script and sources | chat sessions | `studio/agents/script.py`: outline + one call per section on the large local model; every number checked against its facts |
| Script checks | chat sessions | `studio/qa.py` Q1-Q8 in Python + `qa.hook` rubric (small model) |
| Storyboard and scout needs | chat sessions | `studio/agents/storyboard.py`: 79% of cues mapped by rules (88% on film channels), the rest by `storyboard.cue` |
| Scheduling, which stage next, retries | the owner and chat sessions | `studio/scheduler.py` and `studio/orchestrator.py`, pure Python |
| Edit decision list (`shots.json`) and asset picks | chat sessions looking at scout sheets | **still manual** (see section 12) |
| Visual review (`review/visual.json`) | owner | owner (unchanged; it is a human gate) |
| Music listening review R9 | Gemini (free) | unchanged, optional gate |
| Voice | Gemini TTS (free) | unchanged; runs as a `voice.generate` worker task |

No code in `pipeline/` called a paid language model. The online "brain" was the chat sessions that
wrote scripts, picked topics and decided the next step. The studio moves all of that to local models and rules.

## 2. Architecture

```
            owner (dashboard, http://<controller>:8765)
                          |
   +----------------------------------------------------+
   | Controller (python -m studio serve)                |
   |  scheduler.py   plans slots, picks topics, capacity |
   |  orchestrator.py production state machine, gates   |
   |  ai/gateway.py  Model Gateway + Delegation Gateway  |
   |  ai/supervisor.py External AI Supervisor (cloud)    |
   |  tasks/queue.py durable queue (SQLite)              |
   |  allocation.py  resource-aware dispatch             |
   |  server/app.py  worker API + dashboard API          |
   +----------------------------------------------------+
        | HTTP (pull)          | HTTP (pull)         | Ollama HTTP (optional, LAN)
   worker PC A            worker PC B             GPU PC running Ollama
   (render, ffmpeg)       (downloads, voice)      (local models)
```

Technology choices, and why:

- **FastAPI + uvicorn** for the controller: small, typed, runs the same on Windows and Linux.
- **SQLite in WAL mode** for every state (tasks, workers, channels, content, AI calls, ledger). One controller
  writes; the load is a few writes per second. PostgreSQL and Redis would add two services to install and back up on
  a home PC for no gain at this scale. The queue code uses plain SQL, so moving to PostgreSQL later is a driver change.
- **No Celery or Dramatiq.** Celery has no supported Windows worker, and both need a broker. Workers here pull tasks
  over HTTP, which also works through home routers and VPNs (the worker connects out; nothing connects in).
- **Ollama first** for models, through a provider interface. Any OpenAI-compatible server (llama.cpp server,
  LM Studio, vLLM) is a second provider kind. The cloud supervisor uses the same OpenAI-compatible kind.

## 3. AI modes

Set in Settings or the AI page (`ai.mode`):

| Mode | Local models | Web research | Cloud model |
|---|---|---|---|
| `fully_offline` | yes | cache only | never |
| `offline_first` (default) | yes, first | yes | only after every local tier failed, within budget |
| `hybrid` | yes | yes | capabilities marked `cloud_preferred` may go first, within budget |
| `cloud_fallback_disabled` | yes | yes | never |

The default cloud budget is `$0`, so no paid request is ever sent until the owner sets a budget.

## 4. Model Gateway and Delegation Gateway

Every model call is a named **capability** (`studio/ai/capabilities.py`). That list is the complete set of model
calls in the studio. Everything else is Python.

| Capability | Complexity | First tier | What it does |
|---|---|---|---|
| `topic.angles` | 2 | small | 3 angles and titles for a topic that already passed the numbers |
| `research.facts` | 2 | small | facts with numbers/dates from one chunk of source text |
| `script.outline` | 3 | large | section plan that cites fact ids |
| `script.section` | 3 | large | one section of narration + cues, only from its facts (decomposable) |
| `script.short` | 2 | large | a 45-60 s Short |
| `storyboard.cue` | 1 | small | one free-text cue the rules could not map |
| `qa.hook` | 2 | small | hook rubric |
| `qa.factcheck` | 3 | large | claim-in-source check (available; not yet wired into QA) |
| `seo.metadata` | 2 | small | titles, intro, tags (available; `describe.py` still writes the metadata) |
| `supervisor.diagnose` | 5 | large | explain a repeated failure (advice only) |

Model tiers have a power (small 2, large 3, cloud 5; set `ai.models.<tier>.power`). The Delegation Gateway
(`studio/ai/delegation.py`) decides before any call:

- **LOCAL**: a local tier's power covers the complexity. Tiers are tried cheapest first, starting at the
  capability's preferred tier.
- **OPTIMIZED_LOCAL**: the capability is one power step too hard but decomposable; the agent splits it into small,
  checked calls (the script agent does this).
- **CLOUD_ASSIST**: no local tier can do it, or every local tier failed. Only that one capability goes to the
  supervisor, and only if the mode and the budget allow it.

Measured results change the route: after 5 calls, a model with under 50% valid answers for a capability is skipped.
When a stronger local model is installed, change the tier's model and power in the AI page; capabilities move
from cloud to local with no code change.

What the gateway does on every call: cache lookup (identical requests never run twice), call, JSON extraction
(handles `<think>` blocks and code fences), schema coercion and validation, the agent's own check (for example
"every number must be in the facts"), one repair re-ask with the exact errors, then the next tier. Ollama has a
known issue where `format` is ignored for Qwen3.5 with thinking off; the Python validation covers it.
One generation runs per endpoint at a time, so two models never fight over VRAM.

## 5. External AI Supervisor and the cloud budget

`studio/ai/supervisor.py` is provider-independent: `ai.models.cloud` names a provider (default: the OpenAI API, so
ChatGPT models) and a model. The key comes only from the environment variable named in the provider config
(`OPENAI_API_KEY`). The supervisor never runs the studio and never acts; it answers one capability's prompt, and the
answer goes through the same schema checks.

Before a paid request, `cloud_ledger` gets a row with the capability, the task, the reason, every local attempt
(model, error, the start of its answer) and the estimated cost. After it, the row gets the real tokens, cost and
answer. Requests refused by the budget are logged as `blocked`. When the budget is exhausted the task stops for
the owner (`on_budget_exhausted: hold`). The AI page shows the ledger.

## 6. Tasks and workers

Task statuses: `pending, queued, assigned, running, completed, failed, retrying, cancelled`.
Each task has a UUID, an optional idempotency key (a second create returns the same task), dependencies, a timeout,
an attempt counter and a lease. Workers heartbeat every 15 s.

- A worker with no heartbeat for 60 s is offline. Leases expire after 90 s; the task goes to `retrying`, the worker
  is added to the task's avoid list, and another worker gets it after the backoff (1, 2, 4 ... 30 min).
- A worker that comes back late cannot report a result: every report needs the current lease token (HTTP 409).
- Assigned tasks that a worker does not start within 2 minutes go back to the queue.
- Cancel: queued tasks stop at once; running tasks stop at the worker's next heartbeat (the whole process tree is
  killed, on Windows with `taskkill /T`).
- Everything is in the database, so a controller restart loses nothing; the reaper runs at start-up.
- Logs (streamed lines), events (every status change), errors and output files are kept per task.

Task kinds (`studio/tasks/kinds.py`) map to the existing scripts: `research.topic`, `research.competitors`,
`learn.channel`, `voice.generate`, `assets.scout`, `render.video` (`studio/scripts/produce.sh`, the same steps as
produce-video.yml / produce-short.yml), `render.3d`, `gates.final`, `publish.upload_private`, `publish.golive`,
`worker.selftest`. The controller builds the command from the kind and a validated payload and sends it as an argument list; it never
sends a shell string. Inputs (files the controller made, such as `script.md`) are downloaded before the run; outputs
are uploaded after it, and only paths declared for that kind are accepted. The final video stays on the worker
that rendered it; the upload task is sent to that same worker.

### Resource-aware allocation

Workers report cores, RAM, GPU, VRAM, disk, live CPU/RAM/GPU use and installed tools (ffmpeg, node, bash, blender,
Ollama models, which API credentials exist; names only). Power = cores + 0.5 x RAM GB + 3 x VRAM GB, class weak /
medium / strong / gpu. Task weights light / medium / heavy / gpu go to the matching class; a heavy task prefers a
strong CPU box over a GPU box to keep the GPU free; same priority, the most constrained task is placed first.
Hard limits are never broken (tools, RAM, VRAM, disk, free slot). Scores use the latest heartbeat, so placement
follows real load.

### Add a worker (Windows or Linux): installer, no repository

A worker PC needs no clone of the repository and no project files. It gets one file, the agent
(`studio/workers/agent.py`, saved as `studio_worker.py`; Python standard library only), and the controller sends
everything else over the worker API:

- **Runtime bundle** (`studio/workers/bundle.py`): the code and small shared data the pipeline scripts need
  (`pipeline/`, `channels/`, `studio/scripts/`, the text files under `research/`), about 2 MB, versioned by a hash
  of its files. The heartbeat and every task answer carry the current version; the agent downloads a new bundle
  only when the version changed and no task runs, installs `studio/worker-requirements.txt` into its own venv when
  that file changed, and replaces itself when the bundle holds a newer agent (then restarts).
- **Task workspace**: the folders a task works in (`videos/<channel>/<id>` for voice, scout, render, gates,
  publish), sent as a tar for that task only, with its lease token. Video files (`*.mp4`, `*.mov`) and the 3D frame
  cache are never sent. Outputs go back as before: only the paths declared for the kind are accepted.
- **Run spec**: the controller builds the argument list from `studio/tasks/kinds.py` (`run_spec`) and sends it with
  the task. The agent runs only lists that start with `{py}`, `{py_voice}` or `bash`, never a shell string, and
  accepts only safe relative paths (tar members too: no links, no `..`, no absolute paths).

Steps:

1. Dashboard, Workers: type a PC name (optional), click **Add a worker**. The window shows a one-time join token
   (one PC, 24 h) and three ways to install with it:
   - Windows: **Download installer (.cmd)**, copy it to the PC, double-click it. Or paste the PowerShell line.
   - Linux: the `curl ... | sh` line.
2. The Windows installer (`studio/workers/install/worker.ps1`, per user, no administrator rights except what winget
   asks for): finds Python 3.10+ (installs 3.12 with winget when missing), installs Git (for bash), FFmpeg and
   Node.js LTS when missing (`-NoTools` skips this), makes `%LOCALAPPDATA%\StudioWorker` with a venv and the agent,
   joins the controller, and adds the scheduled task `StudioWorker` that starts the agent hidden at log-on and
   restarts it when it stops. Linux (`worker.sh`): `~/.studio-worker`, a systemd user service (or a @reboot cron
   line).
3. API keys this PC may use go in `worker.env` in that folder (`KEY=VALUE`; a template is written). Only the keys a
   task kind declares are passed to that task. Restart the agent after a change.
4. Run a `worker.selftest` task to check it. Log: `worker.log` in the same folder.
5. Remove: the same installer command with `-Uninstall` (Linux `--uninstall`), then **Revoke** in the dashboard.

#### Workers in other places through your web hosting (shared hosting, PHP only)

Ordinary web hosting (a file manager and PHP, no shell) cannot run the controller, and the controller must stay on
the owner's PC next to the local models. The host then serves as a meeting point: `studio/relay/relay.php`.

1. On the controller PC: `python -m studio relay-setup --url https://studio.example.com` (the address where the
   file will be: a subdomain, or a folder such as `https://example.com/studio`). It writes `relay.php` with a new
   random relay key and `.htaccess` into `studio/data/relay/`, and remembers address and key in
   `studio/data/relay.json`.
2. Upload both files into an empty folder or subdomain with the host's file manager. Keep `relay.php` private.
3. `python -m studio serve`. The controller connects to the relay by itself (4 long-polling connections) and uses
   the relay address in installer links. Open the relay address in a browser for the dashboard.

How it works: a worker's or browser's request to the relay is stored as a file in `relay-data/` (closed to the
web); the controller collects it with the relay key, answers it from its local server, and sends the answer back in
4 MB chunks; the relay returns it to the waiting client and deletes the files. Every PC only connects out; the
address never changes. Worker and admin tokens pass through and are checked by the controller, not the relay.
Some hosts drop the `Authorization` header, so workers also send `X-Worker-Token`. A big answer (a task workspace
of about 25 MB) takes as long as the controller PC's upload needs; the relay keeps the client waiting while the
answer grows. Tested with PHP 8.3 (built-in server); needs PHP 7.4+ and `mod_rewrite` (or the `relay.php/...` form).

#### Controller on your own server (recommended when you have one)

Clone the repository on the server (Linux, systemd), then:
`sudo bash studio/deploy/install-controller.sh --domain studio.example.com` (HTTPS with a free certificate through
Caddy; the domain's DNS record must point at the server) or `--ip` (plain HTTP on the server's public IP and port
8765; tokens are then not encrypted on the way). The script makes the venv, the admin token in `studio/.env`, the
`studio` systemd service and the firewall rules, and sets `STUDIO_PUBLIC_URL`, so installer links use that address.
No tunnel is needed. Five wrong admin tokens from one address block login for 10 minutes.

Model calls go from the controller to Ollama. On a server, either run Ollama on the server itself or on a machine
the server can reach; a worker's Ollama behind a home router is not reachable from the server.

#### Workers in other places (different networks, no shared router)

Start the controller with `python -m studio serve --tunnel` (or set `server.tunnel: cloudflare`). The controller
then runs a free Cloudflare quick tunnel (`cloudflared`, downloaded once into `studio/data/bin` when it is not
installed): it connects out to Cloudflare and gets a public https address such as
`https://<words>.trycloudflare.com`. No account, no domain, no port opening on the router. The installer commands
and the dashboard use that address, and the dashboard works from anywhere too (admin token login).

A quick-tunnel address changes when the controller restarts. The controller then posts the new address as a notice
signed with a random key on a random topic of a free relay (`server.relay`, default `https://ntfy.sh`), and again
every 6 hours. Workers get the topic and key over their authenticated heartbeat. A worker without contact for
90 s reads the topic, accepts only a correctly signed notice newer than its current address, and switches. Code:
`studio/tunnel.py`; the agent part is `Worker.discover`.

Limits: quick tunnels have no uptime guarantee and a 100 MB request limit (task files are far smaller; the final
video never leaves the worker). Everything on the controller faces the internet: keep the generated admin token.

The controller address in the commands is `server.public_url` when set, else the address the browser used, with
`localhost` replaced by the controller's LAN address. Set `server.public_url` when workers reach the controller
through a VPN or another address.

To lend a worker's GPU for models: run Ollama with `OLLAMA_HOST=0.0.0.0` and put
`STUDIO_OLLAMA_URL=http://127.0.0.1:11434` and `STUDIO_ADVERTISE_OLLAMA=http://<this-pc-lan-ip>:11434` in
`worker.env`. Only on a trusted home network: Ollama itself has no authentication.

Developer mode (a PC that already has a checkout, runs the checkout's code and pulls with git):
`python -m studio worker --server http://<controller-ip>:8765 --join <token> --name dev-pc`.

## 7. Channels

`channels/<id>/` stays the source of truth: `channel.yaml` (identity, language, audience, voice, style, rules, edit
profile), `seo.yaml`, `competitors.yaml`, `shorts.yaml`, `brand/`. The new `studio:` block in `channel.yaml` holds
`active`, `cadence`, `max_per_day`, `auto_publish`, `human_gates`, `strategy` and `topic_seeds`. History comes from
`videos/<id>/`, performance from the metrics table. A new channel is a new folder; no code change.
Isolation: agents get one channel's context only; paths outside `videos/<id>/`, `research/` and `channels/<id>/` are
refused; topics are unique per channel.

## 8. Scheduler

Every 5 minutes (`scheduler.tick_seconds`): plan slots for 7 days per channel from its cadence (owner default:
long, short, repeat), start production when a slot reaches its lead time (long 3 days, short 1), pick the best topic
at or above 75 points (research score + asset estimate + measured performance), ask for research of the channel's
seeds when the bank is empty, limit active productions to the measured render capacity, move slots whose content is
late to the next free day, and run a weekly analytics task. It never starts a production for a weak topic: the slot
stays open with the reason. The calendar shows every slot and its reason.

## 9. Production stages and owner gates

`topic (owner) > script > script QA > script approval (owner) > voice > storyboard > scout > edit (editor files) >
render > video QA > final review (owner) > private upload > public release (owner) > go live`.

Channels can remove topic/script/final gates in `human_gates`. Public release always needs the owner unless the
channel sets `auto_publish: true` AND `publishing.require_owner_approval` is false.

## 10. QA and automatic fixes

Script QA: Q1 length, Q2 hook, Q3 sources, Q4 every number in sources.md, Q5 open loops, Q6 banned phrases,
Q7 sentence length, Q8 cue density, QH hook rubric (local model). Video QA reads the existing gate reports
(`build/review/*.json`) and sends each failed blocker to the stage that fixes it (for example R5 loudness to render,
G5 sources to script, U metadata to render/SEO). The failure list goes into the next attempt as feedback.
After `qa.max_fix_attempts` (3) the content stops as `blocked` for the owner, with the full report.

## 11. Learning from YouTube data

`learn.channel` (weekly) runs `pipeline/learn/learn.py` with the channel's credentials and writes
`research/channel/<id>/learn.json`; the controller loads it into the metrics table. `studio/analytics.py` then
measures topic words against the channel median (n >= 2), Shorts against long videos (n >= 3 each), publish hours
(n >= 3) and CTR / view % / 30-second hold. Below those samples it reports "not enough data" and changes nothing.
With data, topic scores move by -10..+10 and the Shorts-per-long ratio moves within 1..3.

## 12. Stage report (2026-12-05)

Done and tested (25 tests, `python -m pytest studio/tests`):

1. Local AI controller, Model Gateway, Delegation Gateway, four AI modes, capability registry, cache, JSON
   validation and repair, cloud budget and ledger, provider-independent External AI Supervisor.
2. Durable task queue with every status, leases, heartbeats, timeouts, retries with backoff, duplicate protection,
   restart recovery, cancel and re-run, logs, events and files.
3. Worker agent for Windows and Linux with hardware/tool probing, enrollment and token auth, process-tree kill;
   tested over real HTTP with real subprocesses, including a worker dying mid-task.
4. Resource-aware allocation.
5. Channel profiles with isolation; `studio:` blocks for Priced In and Minute Zero Files with topic seeds.
6. Scheduler with slots, lead times, capacity, replanning, topic bar.
7. Dashboard (Overview, Channels, Workers, Tasks, AI, Calendar, Settings) with real controls.
8. Script QA, video QA routing, fix limit.
9. Analytics ingest and data-gated effects on planning.

Not done yet, stated plainly:

- **No real local model was run in this environment** (the build machine cannot reach Ollama's model registry).
  The gateway was tested against servers that speak the Ollama and OpenAI wire protocols. Run
  `python -m studio ai-check` on the controller after `ollama pull qwen3.5:4b` and `ollama pull qwen3.5:9b`.
  Script quality from 4B/9B models is unmeasured until then; the owner's script approval gate stays on.
- **The edit step is still manual**: `shots.json` (the edit decision list with props) and `assets.json` (picks from
  the scout sheets). The studio waits at `edit` until both files exist, then continues by itself.
- `render.video` on a worker has not been run end to end outside GitHub Actions; it mirrors the workflow steps.
- Shorts use the long-form stages with the Short composition; the Shorts planner (`shorts.py`) is not yet called.
- `qa.factcheck` and `seo.metadata` capabilities exist but are not wired in.
- Gemini TTS (free cloud TTS) is still the voice; a local TTS fallback is a later step.

## 13. Run, back up, roll back

- Controller: `pip install -r studio/requirements.txt`, then `python -m studio serve`. The admin token is
  `STUDIO_ADMIN_TOKEN` or the generated file `studio/data/admin_token`.
- Database backup: daily automatic (14 kept in `studio/data/backups`), or `python -m studio backup`.
  Restore with the server stopped: `python -m studio restore <file>` (the current file is kept next to it).
- Roll back: the studio only adds the `studio/` folder, this document, the `studio:` blocks in two channel files and
  two `.gitignore` lines. `git revert` of the studio commits returns the repository to the previous state;
  nothing in `pipeline/` or `.github/` was changed.
