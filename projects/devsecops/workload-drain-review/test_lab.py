import importlib.util
import json
import unittest
from lab import run


class DrainTest(unittest.TestCase):
    def test_deployment_and_list(self):
        d = {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "gateway"},
             "spec": {"template": {"spec": {"containers": [{
                 "name": "main", "readinessProbe": {"httpGet": {"path": "/ready", "port": 8080},
                                                   "timeoutSeconds": 5, "periodSeconds": 5}
             }]}}}}
        inp = {"text": json.dumps({"apiVersion": "v1", "kind": "List", "items": [d]}),
               "files": [], "options": {"drain_seconds": "40"}}
        out = run(inp)["workloads"][0]
        self.assertEqual(out["grace_seconds"], 30)
        self.assertEqual([row["issue"] for row in out["findings"]],
                         ["grace_below_observed_drain_budget", "probe_timeout_meets_or_exceeds_period"])
        inp["options"]["drain_seconds"] = -1
        with self.assertRaises(ValueError):
            run(inp)

    @unittest.skipUnless(importlib.util.find_spec("yaml"), "optional YAML support")
    def test_yaml_pod(self):
        raw = "apiVersion: v1\nkind: Pod\nmetadata: {name: job}\nspec:\n  containers: [{name: app, image: example:1}]"
        out = run({"text": raw, "files": [], "options": {}})
        self.assertEqual(out["workloads"][0]["findings"][0]["issue"], "readiness_probe_missing")
