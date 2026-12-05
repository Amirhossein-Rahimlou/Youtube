"""JSON extraction and a small JSON Schema validator (the subset the agents use).

Small local models sometimes wrap JSON in prose, code fences or <think> blocks, and Ollama does not always
enforce `format` (known Qwen3.5 issue with thinking off). So every answer is parsed and validated here, in
Python, whatever the provider promised.
"""
import json
import re

_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S | re.I)


def extract_json(text):
    """Return the first JSON object or array found in text. Raises ValueError if none parses."""
    if text is None:
        raise ValueError("empty answer")
    s = _THINK.sub("", str(text)).strip()
    candidates = [s] + _FENCE.findall(s)
    for c in candidates:
        c = c.strip()
        try:
            return json.loads(c)
        except ValueError:
            pass
    # Scan for the first balanced {...} or [...] outside strings.
    for start, ch in enumerate(s):
        if ch not in "{[":
            continue
        depth, in_str, esc = 0, False, False
        for i in range(start, len(s)):
            c = s[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
                continue
            if c == '"':
                in_str = True
            elif c in "{[":
                depth += 1
            elif c in "}]":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(s[start:i + 1])
                    except ValueError:
                        break
    raise ValueError("no JSON found in answer")


_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "number": (int, float), "boolean": bool, "null": type(None)}


def validate(value, schema, path="$"):
    """Return a list of error strings (empty = valid)."""
    errs = []
    t = schema.get("type")
    if t:
        types = t if isinstance(t, list) else [t]
        ok = False
        for tt in types:
            py = _TYPES[tt]
            if isinstance(value, py) and not (tt in ("integer", "number") and isinstance(value, bool)):
                ok = True
        if not ok:
            return [f"{path}: expected {t}, got {type(value).__name__}"]
    if "enum" in schema and value not in schema["enum"]:
        errs.append(f"{path}: {value!r} not in {schema['enum']}")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errs.append(f"{path}: shorter than {schema['minLength']} characters")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            errs.append(f"{path}: longer than {schema['maxLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errs.append(f"{path}: does not match {schema['pattern']}")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errs.append(f"{path}: below {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errs.append(f"{path}: above {schema['maximum']}")
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errs.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            errs.append(f"{path}: more than {schema['maxItems']} items")
        if "items" in schema:
            for i, v in enumerate(value):
                errs += validate(v, schema["items"], f"{path}[{i}]")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for k in schema.get("required", []):
            if k not in value:
                errs.append(f"{path}: missing '{k}'")
        for k, v in value.items():
            if k in props:
                errs += validate(v, props[k], f"{path}.{k}")
            elif schema.get("additionalProperties") is False:
                errs.append(f"{path}: unexpected key '{k}'")
    return errs


def coerce(value, schema):
    """Cheap repairs that need no model call: drop unknown keys, trim long strings, clip numbers to range."""
    if isinstance(value, dict) and schema.get("type") == "object":
        props = schema.get("properties", {})
        out = {}
        for k, v in value.items():
            if k in props:
                out[k] = coerce(v, props[k])
            elif schema.get("additionalProperties") is not False:
                out[k] = v
        return out
    if isinstance(value, list) and "items" in schema:
        v = [coerce(x, schema["items"]) for x in value]
        return v[: schema["maxItems"]] if "maxItems" in schema else v
    if isinstance(value, str):
        if schema.get("type") in ("integer", "number"):
            try:
                value = float(value) if schema["type"] == "number" else int(float(value))
            except ValueError:
                return value
        elif "maxLength" in schema:
            return value[: schema["maxLength"]]
    if isinstance(value, (int, float)) and not isinstance(value, bool) and schema.get("type") in ("integer", "number"):
        if "minimum" in schema:
            value = max(value, schema["minimum"])
        if "maximum" in schema:
            value = min(value, schema["maximum"])
        if schema["type"] == "integer":
            value = int(round(value))
    return value
