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
`worker.selftest`. Workers build the command themselves from the kind and a validated payload; the controller never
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

### Add a worker (Windows or Linux)

1. Install Python 3.10+, Git, and the tools for the work it should do (ffmpeg, Node.js, Git Bash on Windows).
2. Clone this repository and run `pip install -r studio/requirements.txt`.
3. Put the API keys this PC may use in `studio/.env` (never in git), for example the `YOUTUBE_*` variables.
4. In the dashboard: Workers, New join token. On the PC:
   `python -m studio worker --server http://<controller-ip>:8765 --join <token> --name render-pc`
5. To lend its GPU for models: run Ollama with `OLLAMA_HOST=0.0.0.0`, then add
   `--ollama http://127.0.0.1:11434 --advertise-ollama http://<this-pc-lan-ip>:11434`. Only do this on a trusted
   home network: Ollama itself has no authentication.
6. Run a `worker.selftest` task from the Tasks API to check it.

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
