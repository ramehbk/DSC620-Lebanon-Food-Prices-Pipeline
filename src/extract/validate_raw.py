
from pathlib import Path
import hashlib
import json

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def find_hashes(obj):
    """Find SHA-256 values in nested manifest objects."""
    matches = []

    if isinstance(obj, dict):
        for key, value in obj.items():
            key_lower = str(key).lower()

            if (
                isinstance(value, str)
                and len(value) == 64
                and all(c in "0123456789abcdefABCDEF" for c in value)
                and ("sha" in key_lower or "hash" in key_lower)
            ):
                matches.append(value.lower())

            elif isinstance(value, (dict, list)):
                matches.extend(find_hashes(value))

    elif isinstance(obj, list):
        for value in obj:
            matches.extend(find_hashes(value))

    return matches

def validate_raw_directory(raw_dir):
    raw_dir = Path(raw_dir)

    manifests = sorted(raw_dir.glob("*_manifest.json"))
    results = []

    for manifest_path in manifests:
        manifest = json.loads(
            manifest_path.read_text(encoding="utf-8")
        )

        expected_hashes = find_hashes(manifest)

        prefix = manifest_path.name.replace(
            "_manifest.json", ""
        )

        # Resolve the corresponding immutable source file.
        candidates = [
            raw_dir / (prefix + "_original.csv"),
            raw_dir / (prefix + "_original.json")
        ]

        source_path = next(
            (p for p in candidates if p.exists()),
            None
        )

        # Some manifests use a shorter name than the source.
        if source_path is None:
            candidates = sorted(
                p for p in raw_dir.glob(prefix + "*")
                if p.suffix in (".csv", ".json")
                and not p.name.endswith("_manifest.json")
            )

            source_path = (
                candidates[0] if len(candidates) == 1 else None
            )

        if source_path is None:
            status = "UNRESOLVED"
            actual_hash = None

        else:
            actual_hash = sha256_file(source_path)

            if not expected_hashes:
                status = "NO_HASH_IN_MANIFEST"
            elif actual_hash in expected_hashes:
                status = "PASS"
            else:
                status = "HASH_MISMATCH"

        results.append({
            "manifest": manifest_path.name,
            "source_file": (
                source_path.name if source_path else None
            ),
            "status": status,
            "actual_sha256": actual_hash,
            "expected_hashes": expected_hashes
        })

    return results
