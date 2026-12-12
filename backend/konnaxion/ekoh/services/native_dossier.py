"""Narrow, read-only v9 native EkoH dossier adapter for the FakePlant cohort."""
from hashlib import sha256
import json

from konnaxion.integrations.interaction_kernel.jcs import canonicalize

CONTRACT = {"id": "konnaxion.ekoh.native-dossier", "version": "1.0"}
SOURCE_PIN = "543176d1bf5f3e8fb34fd9b9c53612b7fd58b914bab6a707ae84486d4d84c4ad"
NATIVE_PIN = "cbc9b4f5986eda77e7a29ccfef6a04d316544c11b616bb0274b4eb507d112b73"
LP = "kristal.logical/jcs-sha256-v1"
SP = "kristal.state-commitment/jcs-sha256-v1"


def require(condition):
    if not condition:
        raise ValueError("Invalid native FakePlant dossier")


def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def commitment(domain, profile, projection):
    return {"profile": profile, "digest": "sha256:" + sha256(
        ("\0".join(domain + [""]) + canonicalize(projection)).encode()).hexdigest()}


def recover(native, expected):
    require(set(native) == {"state", "artifact"})
    a, s = native["artifact"], native["state"]
    require(set(a) == {"schema_version", "artifact_type", "artifact_id",
                      "logical_contract", "payload", "logical_commitment"})
    require(set(s) == {"schema_version", "artifact_type", "state_ref", "members",
                      "references", "parents", "logical_commitment"})
    require(a["schema_version"] == s["schema_version"] == "9.0")
    require(a["artifact_type"] == "kristal_logical_artifact" and
            s["artifact_type"] == "kristal_state_snapshot")
    require(a["logical_contract"] == CONTRACT)
    p = a["payload"]
    require(set(p) == {"format", "source_candidate_sha256", "document"})
    require(p["format"] == "konnaxion.ekoh.native-dossier/1")
    d = p["document"]
    require(d == expected["candidate"] and d["synthetic"] is True and
            d["format"] == "arketype.kristal-ekoh.experience-candidate/0.2")
    require(digest(d) == p["source_candidate_sha256"] == expected["candidate_sha256"])
    require(s["state_ref"] == d["state_ref"] and
            a["artifact_id"] == d["state_ref"] + ":experience-dossier")
    require(a["logical_commitment"] == commitment(
        ["KRISTAL", "LOGICAL-COMMITMENT", LP, CONTRACT["id"], CONTRACT["version"]],
        LP, {"payload": p}))
    require(s["members"] == [{k: a[k] for k in
                              ("artifact_id", "logical_contract", "logical_commitment")}])
    require(s["references"] == s["parents"] == [])
    require(s["logical_commitment"] == commitment(
        ["KRISTAL", "STATE-COMMITMENT", SP], SP,
        {"members": s["members"], "references": []}))
    return d


def project_fixture(original_raw, native_raw):
    """Strict release-pinned bridge, not a general owner admission API."""
    require(sha256(original_raw).hexdigest() == SOURCE_PIN)
    require(sha256(native_raw).hexdigest() == NATIVE_PIN)
    original = json.loads(original_raw)
    native = json.loads(native_raw)
    require(original["format"] == "ekoh.fakeplant-simulation/1" and original["synthetic"] is True)
    require(native["format"] == "ekoh.fakeplant-native-simulation/1" and native["synthetic"] is True)
    require(native["source_fixture_sha256"] == SOURCE_PIN)
    require({k:v for k,v in native.items() if k not in ("format","profiles","source_fixture_sha256")}
            == {k:v for k,v in original.items() if k not in ("format","profiles")})
    require(len(original["profiles"]) == len(native["profiles"]) == 40)
    rows = []
    for old, new in zip(original["profiles"], native["profiles"]):
        require({k:v for k,v in new.items() if k != "native"} ==
                {k:v for k,v in old.items() if k != "candidate"})
        rows.append({**{k:v for k,v in new.items() if k != "native"},
                     "candidate": recover(new["native"], old)})
    return {**original, "profiles": rows}
