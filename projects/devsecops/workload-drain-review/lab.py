import base64
import binascii
import json
from pathlib import PurePosixPath


def uploads(payload, limit=4*1024*1024):
    files = {}
    for row in payload.get("files", []):
        try:
            name = PurePosixPath(row["name"]).name
            data = row["base64"]
            if not name or len(data) > 4 * (limit // 3 + 1):
                raise ValueError("Upload is unnamed or too large.")
            content = base64.b64decode(data, validate=True)
        except (KeyError, TypeError, binascii.Error) as e:
            raise ValueError("Invalid uploaded file.") from e
        if len(content) > limit or name in files:
            raise ValueError("Upload is too large or duplicates another filename.")
        files[name] = content
    return files


def document(value):
    try:
        return json.loads(value)
    except (ValueError, TypeError, RecursionError) as e:
        raise ValueError("Input contains invalid JSON.") from e


def obj(value, description):
    if not isinstance(value, dict):
        raise ValueError(f"{description} must be an object.")
    return value

INFO = {
    "title": "Workload Drain Review",
    "description": "Audit real Kubernetes workload manifests for probe and termination-drain gaps without contacting a cluster.",
    "input_help": 'Upload Deployment, StatefulSet, DaemonSet or Pod YAML/JSON (including Kubernetes List), or paste a manifest. Set options.drain_seconds to an observed drain budget, or leave it unset.',
    "source": "https://devpost.com/software/shhhh",
}


def documents(raw):
    try:
        return [json.loads(raw)]
    except (ValueError, TypeError, RecursionError):
        pass
    try:
        import yaml
    except ImportError as e:
        raise ValueError("YAML support requires PyYAML; upload JSON instead.") from e
    try:
        for i, token in enumerate(yaml.scan(raw)):
            if i > 50000 or isinstance(token, (yaml.tokens.AnchorToken, yaml.tokens.AliasToken)):
                raise ValueError("YAML is too complex or uses anchors/aliases. Expand it first.")
        return list(yaml.safe_load_all(raw))
    except (yaml.YAMLError, RecursionError, UnicodeError) as e:
        raise ValueError("Invalid Kubernetes YAML.") from e


def seconds(value, field, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}.")
    return value


def run(payload):
    files = uploads(payload)
    raw_text = payload.get("text", "").strip()
    if raw_text:
        if len(raw_text) > 4*1024*1024:
            raise ValueError("Pasted manifest is too large.")
        files["(pasted)"] = raw_text
    if not files or len(files) > 10:
        raise ValueError("Provide 1–10 manifest inputs.")
    raw_drain = payload.get("options", {}).get("drain_seconds")
    if isinstance(raw_drain, str) and raw_drain.isascii() and raw_drain.isdecimal() and len(raw_drain) <= 6:
        raw_drain = int(raw_drain)
    budget = None if raw_drain in (None, "") else seconds(raw_drain, "drain_seconds")
    results, skipped = [], []
    for filename, raw in sorted(files.items()):
        todo = documents(raw)
        for _ in range(100):
            if not todo:
                break
            item = todo.pop(0)
            if item is None:
                continue
            item = obj(item, "Manifest")
            kind = item.get("kind")
            if kind == "List":
                entries = item.get("items")
                if not isinstance(entries, list) or len(entries) > 100:
                    raise ValueError("Kubernetes List must have at most 100 items.")
                todo.extend(entries)
                continue
            label = obj(item.get("metadata", {}), "metadata").get("name", "(unnamed)")
            if kind not in ("Pod", "Deployment", "StatefulSet", "DaemonSet"):
                skipped.append({"source": filename, "kind": str(kind), "name": str(label)})
                continue
            spec = obj(item.get("spec"), "spec")
            if kind != "Pod":
                spec = obj(obj(spec.get("template"), "spec.template").get("spec"), "pod spec")
            grace = seconds(spec.get("terminationGracePeriodSeconds", 30), "terminationGracePeriodSeconds")
            containers = spec.get("containers")
            if not isinstance(containers, list) or not containers or len(containers) > 100:
                raise ValueError("Pod spec must contain 1–100 containers.")
            findings = []
            if budget is not None and budget > grace:
                findings.append({"issue": "grace_below_observed_drain_budget", "required_seconds": budget})
            for container in containers:
                container = obj(container, "Container")
                name = str(container.get("name", "(unnamed)"))
                if container.get("readinessProbe") is None:
                    findings.append({"container": name, "issue": "readiness_probe_missing"})
                for field in ("readinessProbe", "livenessProbe", "startupProbe"):
                    probe = container.get(field)
                    if probe is None:
                        continue
                    probe = obj(probe, field)
                    timeout = seconds(probe.get("timeoutSeconds", 1), f"{field}.timeoutSeconds", 1)
                    period = seconds(probe.get("periodSeconds", 10), f"{field}.periodSeconds", 1)
                    if timeout >= period:
                        findings.append({"container": name, "issue": "probe_timeout_meets_or_exceeds_period",
                                         "probe": field, "timeout_seconds": timeout, "period_seconds": period})
                if grace == 0 and obj(container.get("lifecycle", {}), "lifecycle").get("preStop") is not None:
                    findings.append({"container": name, "issue": "prestop_without_grace"})
            results.append({"source": filename, "kind": kind, "name": str(label),
                            "grace_seconds": grace, "findings": findings})
        else:
            if todo:
                raise ValueError("Process no more than 100 manifest objects per input.")
    return {"workloads": results, "skipped": skipped, "observed_drain_budget_seconds": budget,
            "limitations": "Static review. A passed check is not evidence that a rollout will avoid dropped requests."}
