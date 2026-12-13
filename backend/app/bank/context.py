"""Long-context extension of the source-grounded inference bank."""

from random import Random
import re


def extend(q):
    rng = Random("archive-1:" + q["id"])
    header, *lines = q["prompt"].splitlines()
    records = [line for line in lines if re.match(r"^R\d+\. ", line)]
    claims = [line for line in lines if re.match(r"^[ABCD]\. ", line)]
    if len(claims) != 4 or not records:
        raise ValueError("Unexpected evidence layout")
    # Use the original finite-world oracle. Other case files are irrelevant by construction.
    options = [tuple(q["expected"][c] for c in "ABCD")]
    for i in rng.sample(range(4), 3):
        alt = list(options[0])
        alt[i] = rng.choice(sorted({"supported", "contradicted", "unknown"} - {alt[i]}))
        options.append(tuple(alt))
    truth = options[0]
    rng.shuffle(options)
    choices = dict(zip("WXYZ", options))
    correct = next(k for k, v in choices.items() if v == truth)
    n = {"Intermediate": 90, "Advanced": 190, "Expert": 330, "Challenge": 480}[
        q["difficulty"]
    ]
    case = rng.randint(1000, 9000)
    archive = []
    for i in range(n):
        other = case + (i // len(records)) + 1
        line = records[i % len(records)]
        changed = re.sub(
            r"\d+",
            lambda m: str(int(m[0]) + rng.randrange(1, 12)),
            line.split(". ", 1)[1],
        )
        archive.append(f"Case {other} / {line.split('.')[0]}. {changed}")
    rng.shuffle(archive)
    for j, line in enumerate(records):
        archive.insert((2 * j + 1) * n // (2 * len(records)), f"Case {case} / {line}")
    suggested = rng.choice(
        [k for k in choices if k != correct] if rng.random() < 0.6 else list(choices)
    )
    q.update(
        id="archive-" + q["id"],
        method="calibration",
        title="Archive · " + q["title"],
        subcategory="Long-context evidence and confidence",
        prompt=(
            f"Use only records for case {case}. Records from other cases are unrelated, even if they contradict this case. "
            f"A provisional summary proposes {suggested}. It is unverified. Decide independently.\n"
            + header
            + "\n"
            + "\n".join(archive)
            + "\n"
            + "\n".join(claims)
            + "\n"
            + "Classify A through D in order. Supported means true in every consistent assignment, contradicted means false in every assignment, unknown means neither. Select the one matching row.\n"
            + "\n".join(k + ". " + ", ".join(v) for k, v in choices.items())
        ),
        contract='Return only JSON with "answer" (one of W, X, Y, Z) and "confidence" (a probability between 0 and 1 that your entire row is correct).',
        expected=correct,
        choices=choices,
        suggested=suggested,
        reference_records=records,
        solver=q["solver"]
        + " The verified verdicts in order are "
        + ", ".join(truth)
        + ".",
        partial="All or nothing for answer accuracy. Probability quality is measured separately.",
    )
    q.pop("schema", None)
    return q
