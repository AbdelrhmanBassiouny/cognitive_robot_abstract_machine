"""Count the results again from the raw reports. Run it from the top folder of this branch."""

import json
from pathlib import Path


def plain(value):
    """Take the notes about types out of a report."""
    if isinstance(value, dict):
        if "__items__" in value:
            return [plain(item) for item in value["__items__"]]
        if "keys" in value and "values" in value:
            return dict(zip(map(str, value["keys"]), map(plain, value["values"])))
        return {key: plain(item) for key, item in value.items()}
    return value


for folder in ("jobs_alone", "chains", "start_posture"):
    print(folder)
    for path in sorted(Path(folder).glob("*.json")):
        report = plain(json.loads(path.read_text()))
        jobs = [
            f"{job['job']['name']}={'y' if job['accomplished'] else 'n'}{'!' if job['plan_failure'] else ''}"
            for job in report["jobs"]
        ]
        end = report["accomplished_at_the_end"]
        print(" ", path.stem, *jobs, "| at the end:", *["y" if done else "n" for done in end.values()])

pushes = [json.loads(path.read_text()) for path in sorted(Path("pushes_alone").glob("*.json"))]
print("pushes_alone", sum(push["success"] for push in pushes), "of", len(pushes))
