"""Inspect the pinned ESCO source bytes, without extracting or importing into a database.

The 1.2.1 official ZIP has a leading slash in its member name. Never extract it
using a member-supplied filesystem path. This preflight does not qualify RDF
semantics or activate a catalogue.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET
import zipfile

RELEASE = "1.2.1"
MODEL_RELEASE = "2.0.0"
ARCHIVE_NAME = "ESCO dataset - v1.2.1 - classification -  - ttl.zip"
ARCHIVE_SHA256 = "2f3d468ab42b9caea47fde4a39ef7e2638969254002d20958290c95477aa4b3f"
MODEL_SHA256 = "65dc9b2cfd345f246a1e7bd3ee8688e2646f6f6042f1f587b552eb5d49b53360"
MEMBER = "/esco-v1.2.1.ttl"
MODEL_URI = "http://data.europa.eu/esco/model"
ATTRIBUTION = "Ce service utilise la classification ESCO de la Commission européenne."


def _digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inspect_sources(root: Path) -> dict:
    """Require the selected, byte-pinned release, and read the ZIP to EOF for CRC.

    A different distribution must be explicitly reviewed rather than silently
    accepted under the same version. ``root`` is the directory named esco.
    """
    root = Path(root)
    archive = root / "classification" / RELEASE / ARCHIVE_NAME
    model = root / "ontology" / MODEL_RELEASE / "model.rdf"
    archive_hash, model_hash = _digest(archive), _digest(model)
    if archive_hash != ARCHIVE_SHA256 or model_hash != MODEL_SHA256:
        raise ValueError("ESCO source SHA256 mismatch; review distribution before use")
    with zipfile.ZipFile(archive) as zipped:
        members = zipped.infolist()
        regular = [m for m in members if not m.is_dir()]
        if len(regular) != 1 or regular[0].filename != MEMBER:
            raise ValueError("Unexpected ESCO archive member layout")
        member = regular[0]
        ttl_hash = hashlib.sha256()
        size = 0
        with zipped.open(member) as stream:
            while chunk := stream.read(1024 * 1024):
                size += len(chunk)
                ttl_hash.update(chunk)
        if size != member.file_size:
            raise ValueError("ESCO TTL length mismatch")
    rdf = "http://www.w3.org/1999/02/22-rdf-syntax-ns#"
    owl = "http://www.w3.org/2002/07/owl#"
    tree = ET.parse(model).getroot()
    if tree.tag != f"{{{rdf}}}RDF" or not any(
        node.attrib.get(f"{{{rdf}}}about") == MODEL_URI
        for node in tree.findall(f"{{{owl}}}Ontology")
    ):
        raise ValueError("Unexpected ESCO ontology identity")
    return {
        "format": "konnaxion.ekoh.esco-source-inspection/1",
        "source": "European Commission ESCO",
        "classification_release": RELEASE,
        "ontology_release": MODEL_RELEASE,
        "attribution_fr": ATTRIBUTION,
        "archive": {"name": ARCHIVE_NAME, "bytes": archive.stat().st_size, "sha256": archive_hash},
        "turtle": {"member": MEMBER, "bytes": size, "sha256": ttl_hash.hexdigest(), "crc_checked": True},
        "ontology": {"name": "model.rdf", "bytes": model.stat().st_size, "sha256": model_hash, "uri": MODEL_URI},
        "qualification": {"pinned_source_bytes": True, "rdf_semantics": False, "catalogue_imported": False},
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True, help="Directory containing classification/ and ontology/")
    args = parser.parse_args(argv)
    try:
        report = inspect_sources(args.source_root)
    except (OSError, ValueError, zipfile.BadZipFile, ET.ParseError) as error:
        parser.exit(1, f"ESCO preflight failed: {error}\n")
    print(json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
