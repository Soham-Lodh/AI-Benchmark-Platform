"""Filter only exact hashes of generated digest and PNG fields. Never print matches."""

import hashlib, json, sys, base64, re
from pathlib import Path

bank = "backend/docs/bank-validation.json"
samples = "frontend/public/samples.json"


def digest(value):
    return hashlib.sha1(value.encode(), usedforsecurity=False).hexdigest()


allowed = {
    bank: {
        digest(q["hash"])
        for q in json.loads(Path(bank).read_text(encoding="utf-8"))["catalog"]
        if re.fullmatch("[a-f0-9]{64}", q["hash"])
    },
    samples: {
        digest(q["image"])
        for q in json.loads(Path(samples).read_text(encoding="utf-8"))
        if q.get("image")
        and base64.b64decode(q["image"], validate=True).startswith(b"\x89PNG\r\n\x1a\n")
    },
}
flagged = False
for path, findings in json.load(sys.stdin)["results"].items():
    for finding in findings:
        if finding["hashed_secret"] not in allowed.get(path, set()):
            print(path, finding["line_number"], finding["type"])
            flagged = True
sys.exit(int(flagged))
