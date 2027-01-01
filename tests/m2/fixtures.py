"""The approved M1 fixtures that M2 can compare with: every one whose M1 result is not a
run error. Read only."""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "infra"))
CURATED = ROOT / "tests" / "fixtures" / "curated"


class Fixture:
    def __init__(self, name, files):
        self.name = name
        self.input = files["input"]
        self.manifest_path = files["manifest"]
        self.manifest = json.loads(self.manifest_path.read_text())
        self.expected = json.loads(files["expected"].read_text())
        self.dataset = self.manifest["dataset_id"]


def load():
    found = []
    for case_path in sorted(CURATED.glob("*/case.json")):
        names = json.loads(case_path.read_text()).get("files", {})
        if not {"input", "manifest", "expected"} <= names.keys():
            continue
        files = {key: (case_path.parent / name).resolve() for key, name in names.items()}
        if json.loads(files["expected"].read_text())["status"] != "run_error":
            found.append(Fixture(case_path.parent.name, files))
    return found


def one(name):
    return next(f for f in load() if f.name == name)
