"""Capability registry: every place the studio asks a model for something is a named capability.

A capability says how hard it is (complexity 1-5), which model tier should try it first, and whether the
cloud may ever help. Model tiers have a `power` (studio.yaml ai.models.<tier>.power, defaults below).
The Delegation Gateway compares the two. When a stronger local model is installed, raise its power (or point the
`large` tier at it) and capabilities move from cloud to local with no code change.

Everything that can be computed (scores, schedules, routing, gates, file checks) is plain Python and is NOT
a capability. The list below is the complete set of model calls in the studio.
"""
from dataclasses import dataclass, field

DEFAULT_POWER = {"small": 2, "large": 3, "cloud": 5}


@dataclass
class Capability:
    name: str
    complexity: int                 # 1 trivial .. 5 needs frontier reasoning
    tier: str = "small"             # first local tier to try
    decomposable: bool = False      # the agent can split it into smaller calls (OPTIMIZED_LOCAL)
    cloud_allowed: bool = True      # may ever go to the External AI Supervisor
    cloud_preferred: bool = False   # in hybrid mode, go to the cloud first (within budget)
    temperature: float = 0.2
    max_tokens: int = 1200
    note: str = ""
    schema: dict = field(default_factory=dict)


S = {"type": "string"}


def obj(props, required=None):
    return {"type": "object", "properties": props, "required": required or list(props), "additionalProperties": False}


CAPS = {c.name: c for c in [
    Capability("topic.angles", 2, "small", note="3 angles + titles for one researched topic",
               temperature=0.6, schema=obj({"angles": {"type": "array", "minItems": 1, "maxItems": 3, "items": obj({
                   "title": {"type": "string", "minLength": 10, "maxLength": 100},
                   "angle": {"type": "string", "minLength": 10, "maxLength": 300},
                   "hook": {"type": "string", "minLength": 10, "maxLength": 300}})}})),
    Capability("research.facts", 2, "small", note="extract dated, numeric facts from one source text",
               schema=obj({"facts": {"type": "array", "maxItems": 12, "items": obj({
                   "claim": {"type": "string", "minLength": 8, "maxLength": 300},
                   "number": S, "date": S, "quote": {"type": "string", "maxLength": 300}})}})),
    Capability("script.outline", 3, "large", note="section plan of a long video from facts",
               schema=obj({"title": {"type": "string", "minLength": 10, "maxLength": 100},
                           "sections": {"type": "array", "minItems": 3, "maxItems": 10, "items": obj({
                               "heading": {"type": "string", "minLength": 3, "maxLength": 80},
                               "goal": {"type": "string", "minLength": 10, "maxLength": 300},
                               "fact_ids": {"type": "array", "items": {"type": "integer", "minimum": 0}},
                               "open_loop": {"type": "string", "maxLength": 200}})}})),
    Capability("script.section", 3, "large", decomposable=True, temperature=0.5, max_tokens=1600,
               note="one script section, narration + visual cues, from the outline and its facts only",
               schema=obj({"narration": {"type": "string", "minLength": 200},
                           "cues": {"type": "array", "maxItems": 30, "items": obj({
                               "before": {"type": "string", "minLength": 3, "maxLength": 120},
                               "cue": {"type": "string", "minLength": 3, "maxLength": 200}})}})),
    Capability("script.short", 2, "large", temperature=0.5, note="45-60 s Short script from one fact cluster",
               schema=obj({"hook": {"type": "string", "minLength": 10, "maxLength": 160},
                           "narration": {"type": "string", "minLength": 200, "maxLength": 1200},
                           "payoff": {"type": "string", "minLength": 5, "maxLength": 200}})),
    Capability("storyboard.cue", 1, "small", note="map one free-text visual cue to a shot kind the renderer knows",
               schema=obj({"kind": {"type": "string", "enum": ["photo", "clip", "kinetic", "number", "map", "bars", "line",
                                                               "ledger", "docket", "quote", "timeline", "logo", "chapter", "headline", "plan"]},
                           "text": {"type": "string", "maxLength": 200},
                           "search": {"type": "string", "maxLength": 120}})),
    Capability("qa.hook", 2, "small", note="rubric score of the first 30 s (hook) with reasons",
               schema=obj({"clarity": {"type": "integer", "minimum": 0, "maximum": 10},
                           "curiosity": {"type": "integer", "minimum": 0, "maximum": 10},
                           "stakes": {"type": "integer", "minimum": 0, "maximum": 10},
                           "fix": {"type": "string", "maxLength": 400}})),
    Capability("qa.factcheck", 3, "large", note="does each claim appear in the listed source text (entailment check)",
               schema=obj({"checks": {"type": "array", "items": obj({
                   "claim_id": {"type": "integer", "minimum": 0},
                   "supported": {"type": "boolean"},
                   "why": {"type": "string", "maxLength": 200}})}})),
    Capability("seo.metadata", 2, "small", note="title variants, description intro, tags from the approved script",
               schema=obj({"titles": {"type": "array", "minItems": 2, "maxItems": 5, "items": {"type": "string", "maxLength": 100}},
                           "intro": {"type": "string", "minLength": 80, "maxLength": 900},
                           "tags": {"type": "array", "minItems": 5, "maxItems": 20, "items": {"type": "string", "maxLength": 40}}})),
    Capability("supervisor.diagnose", 5, "large", cloud_preferred=True,
               note="explain a repeated failure the system could not fix; advice only, never acts",
               schema=obj({"diagnosis": {"type": "string", "minLength": 10}, "steps": {"type": "array", "items": S}})),
]}


def get(name):
    if name not in CAPS:
        raise KeyError(f"unknown capability {name}")
    return CAPS[name]
