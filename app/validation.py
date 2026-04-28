import os
import re

# Standard + ambiguous amino acids + selenocysteine (U) + pyrrolysine (O)
_VALID_AA = set("ACDEFGHIKLMNPQRSTVWYBXZJOUU")
_CHAIN_SEP = ":"


def validate_sequence(raw: str) -> str | None:
    """Return an error message, or None if the sequence is valid."""
    # Strip FASTA headers
    lines = [l for l in raw.splitlines() if not l.startswith(">")]
    seq = "".join(lines).replace(_CHAIN_SEP, "").upper().replace(" ", "")

    if not seq:
        return "Sequence cannot be empty."

    invalid = sorted(set(seq) - _VALID_AA)
    if invalid:
        return f"Invalid characters: {', '.join(invalid)}. Only amino acid letters are accepted."

    max_len = int(os.environ.get("MAX_SEQUENCE_LENGTH", "1500"))
    if len(seq) > max_len:
        return f"Sequence is too long ({len(seq)} residues). Maximum allowed: {max_len}."

    return None


def sanitise_jobname(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]", "_", name.strip())[:50]
