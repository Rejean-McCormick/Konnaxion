"""Build a language-limited projection from an already validated local cache."""
from contextlib import closing
import json
from pathlib import Path
import re
import sqlite3

DESCRIPTION = "http://purl.org/dc/terms/description"
TABLES = ("concept", "term", "edge", "description", "association")


def select_languages(report, requested):
    languages = sorted({language.strip().lower() for language in requested.split(",")})
    available = set(report["skill_preferred_coverage"])
    if not languages or any(not re.fullmatch(r"[a-z]{2,3}", code) for code in languages):
        raise ValueError("Provide comma-separated ESCO language codes.")
    unknown = set(languages) - available
    if unknown:
        raise ValueError(f"ESCO has no selected skill labels for {', '.join(sorted(unknown))}.")
    return languages


def project_languages(stage, source_report, target, languages):
    marks = ",".join("?" for _ in languages)
    queries = {
        "term": (f"SELECT * FROM source.term WHERE locale IN ({marks})", languages),
        "description": (
            f"SELECT * FROM source.description WHERE locale = 'und' OR locale IN ({marks})", languages,
        ),
        "edge": (
            "SELECT e.* FROM source.edge e WHERE e.predicate <> ? OR NOT EXISTS ("
            "SELECT 1 FROM source.description d WHERE d.uri=e.uri AND d.source_node=e.target "
            f"AND d.locale <> 'und' AND d.locale NOT IN ({marks}))",
            [DESCRIPTION, *languages],
        ),
    }
    uri = Path(stage).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(Path(target).resolve().as_uri(), uri=True)) as db:
        db.execute("ATTACH DATABASE ? AS source", [uri])
        try:
            with db:
                raw = db.execute("SELECT value FROM source.metadata WHERE key='report'").fetchone()
                if raw is None or json.loads(raw[0]) != source_report:
                    raise ValueError("Source projection report mismatch.")
                for table in TABLES:
                    sql, params = queries.get(table, (f"SELECT * FROM source.{table}", []))
                    db.execute(f"CREATE TABLE {table} AS {sql}", params)
                counts = {table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in TABLES}
                for table in ("concept", "association"):
                    if counts[table] != source_report["counts"][table]:
                        raise ValueError(f"Unexpected loss of {table} rows.")
                report = {
                    **source_report,
                    "counts": counts,
                    "skill_preferred_coverage": {
                        language: source_report["skill_preferred_coverage"][language] for language in languages
                    },
                    "language_scope": {
                        "format": "konnaxion.ekoh.esco-language-scope/1",
                        "languages": languages,
                        "source_counts": source_report["counts"],
                        "unlabeled_description_policy": "retain-und",
                    },
                }
                db.execute("CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
                db.execute("INSERT INTO metadata VALUES (?, ?)", ("report", json.dumps(report, sort_keys=True)))
        finally:
            db.execute("DETACH DATABASE source")
    return report
