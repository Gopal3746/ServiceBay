import re


FIELD_PATTERNS = {
    "symptom": [
        r"\bcustomer reported\s+([^.!?\n]+)",
        r"\bcustomer reports\s+([^.!?\n]+)",
        r"\bcomplaint was\s+([^.!?\n]+)",
    ],
    "diagnosis": [
        r"\bfound\s+([^.!?\n]+)",
        r"\bdiagnosed\s+([^.!?\n]+)",
        r"\bidentified\s+([^.!?\n]+)",
    ],
    "fix": [
        r"\breplaced\s+([^.!?\n]+)",
        r"\brepaired\s+([^.!?\n]+)",
        r"\binstalled\s+([^.!?\n]+)",
    ],
    "outcome": [
        r"\bconfirmed that\s+([^.!?\n]+)",
        r"\bverified that\s+([^.!?\n]+)",
        r"\bconfirmed\s+([^.!?\n]+)",
    ],
}


def extract_repair_data(transcript: str) -> dict:
    data = {}
    flags = ["human_review_required"]

    for field, patterns in FIELD_PATTERNS.items():
        match = None

        for pattern in patterns:
            match = re.search(
                pattern,
                transcript,
                flags=re.IGNORECASE,
            )

            if match:
                break

        if match:
            data[field] = {
                "value": match.group(1).strip(" ,;"),
                "evidence": match.group(0).strip(),
            }
        else:
            data[field] = {
                "value": None,
                "evidence": None,
            }

            flags.append(f"missing_{field}")

    uncertain_terms = re.search(
        r"\b(maybe|possibly|suspect|seems|appears)\b",
        transcript,
        flags=re.IGNORECASE,
    )

    if uncertain_terms:
        flags.append("uncertain_language")

    return {
        "data": data,
        "review_flags": flags,
        "review_status": "needs_review",
    }
