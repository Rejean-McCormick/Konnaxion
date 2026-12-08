> **Implementation-alignment notice (2026-10-02):** the active EkoH owner is `backend/konnaxion/ekoh/`. The tree below preserves an older packaging sketch and is not authoritative for current paths. Current taxonomy loading uses `python manage.py load_isced`, not direct `loaddata`. See `EkoH - Expertise Taxonomy (ISCED-F 2013).md`.

## Current source layout — lot 02 (2026-12-06)

The active package is `backend/konnaxion/ekoh/`. Paths in the reconstructed snapshot plus lot 02:

```text
catalog/__init__.py
catalog/esco_source.py
catalog/projection.py
catalog/cache.py
catalog/storage.py
catalog/navigation.py
catalog/domains.py
catalog/apps.py
catalog/models.py
catalog/migrations/0001_initial.py
catalog/management/commands/import_esco.py
catalog/tests.py
catalog/qualification_settings.py
views/catalogue.py
tests/test_esco_projection.py
tests/test_esco_cache.py
tests/test_esco_domains.py
models/ (taxonomy, scores, privacy, access, config, audit)
services/ (multidimensional_scoring, contextual_analysis, rating_access)
serializers/profile.py
views/profile.py
db.py
urls.py
migrations/0001_initial.py
migrations/0002_remove_expertisecategory_idx_cat_path_and_more.py
migrations/0003_rating_visibility_and_access.py
tests/test_esco_source.py
```

The catalogue package now contains reference-only RDF projection, persistence and search. Disposable PostgreSQL import and lookup passed after Fix01. Fix02 cache and replay subsequently passed on disposable PostgreSQL. GC1a typed search, relation navigation and direct CITE-F candidates passed disposable SQL qualification. GC1b adds `catalog/indirect.py` (bounded knowledge prerequisite paths), an opt-in expanded domain response and `tests/test_esco_indirect.py`; new SQL qualification and real World qualification remain pending. No personal skill admission or disclosure index exists. The tree below is retained solely as a historical design sketch; it is not a proposed new directory structure.

F**ile architecture for the EkoH module alone** (everything lives under `modules/ekoh-smartvote/ekoh/`):

ekoh/                        \# Django app root  (namespace: konnaxion.ekoh)  
├── \_\_init\_\_.py  
├── apps.py                 \# EkohConfig – sets default schema search\_path  
├── models/                 \# One file per logical group  
│   ├── \_\_init\_\_.py  
│   ├── taxonomy.py         \# ExpertiseCategory (UNESCO codes)  
│   ├── scores.py           \# UserExpertiseScore, UserEthicsScore  
│   ├── config.py           \# ScoreConfiguration (weights)  
│   ├── privacy.py          \# ConfidentialitySetting  
│   ├── audit.py            \# ContextAnalysisLog, ScoreHistory  
│   └── signals.py          \# cross-model hooks  
├── migrations/  
│   ├── 0001\_initial.py     \# creates schema ekoh\_smartvote \+ tables  
│   ├── 0002\_unesco\_fixture.py  
│   └── 0003\_partition\_helpers.py  
├── serializers/            \# DRF serializers split by concern  
│   ├── \_\_init\_\_.py  
│   ├── profile.py  
│   ├── score\_admin.py  
│   └── audit.py  
├── views/  
│   ├── \_\_init\_\_.py  
│   ├── profile.py          \# /ekoh/profile/:uid (GET)  
│   ├── admin.py            \# /ekoh/score/recalc (POST)  
│   └── bulk\_ingest.py      \# /ekoh/score/bulk  
├── urls.py                 \# router for the three viewsets  
├── services/               \# pure-logic (no Django imports)  
│   ├── \_\_init\_\_.py  
│   ├── multidimensional\_scoring.py  
│   ├── contextual\_analysis.py  
│   ├── ethics\_evaluator.py  
│   └── taxonomy\_loader.py  
├── tasks/  
│   ├── \_\_init\_\_.py  
│   ├── recalc.py           \# Celery task ekoh\_score\_recalc  
│   ├── contextual.py       \# contextual\_analysis\_batch  
│   └── emerging\_expert.py  
├── fixtures/  
│   └── isced\_f\_2013.json  
├── admin.py                \# Django admin registrations  
├── tests/                  \# pytest; 90 % coverage target  
│   ├── \_\_init\_\_.py  
│   ├── test\_models.py  
│   ├── test\_services.py  
│   └── test\_api.py  
└── README.md               \# stand-alone quick-start for Ekoh app

Key points:

* **Self-contained:** no imports from Konnaxion core; only depends on `auth_user` table.

* **Schema isolation:** every migration opens with `schema_editor.execute("SET search_path TO ekoh_smartvote,public")`.

* **Pip-installable:** `pyproject.toml` at `modules/ekoh-smartvote/` exposes `konnaxion.ekoh` as a namespace package.

* **Taxonomy synchronization:** `python manage.py load_isced` upserts the version-pinned ISCED-F 2013 EkoH profile and preserves existing expertise scores.


### ETF institutional context (GC1-ETF)

`catalog/etf.py`, `etf_2022.csv`, `etf_2022_source.md` hold the pinned reference and pure resolver; `catalog/occupation_context.py` reads the same-release public catalogue, reports occupation context and non-overlapping contextual reach. `navigation.resolve_domains(mode='occupation')` exposes broad candidates only; `test_etf_context.py` and catalogue PostgreSQL tests cover source fidelity and scope. No new tables or scoring.

### GC1-enrichment — reference candidates

- `catalog/semantic_enrichment.py`: deterministic reference-only graph derivation and coverage.
- `catalog/family_proposals_1_2_1.json`: explicit AI-authored candidate rules, distinct from institutional data.
- `catalog/enrichment_1_2_1.json.gz`, `enrichment_service.py`: pinned compiled reference, SHA validation, read-only lookup and exact SQL rebuild qualification.
- Existing `catalogue/domains/`: `mode=enriched`, optional `occupation_uri` for a skill; all candidate results have `score_eligible=false`. Existing direct/expanded/occupation modes remain; occupation mode now recognizes published transitive ISCO unit links. No migration, cache or score changes.
