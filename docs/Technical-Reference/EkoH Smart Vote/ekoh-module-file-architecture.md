# EkoH — active module file architecture (GC4)

<!-- ekoh-local-20261210:begin -->
**Complément du 10 décembre 2026 :** [carte des modules du lecteur SQLite et de la simulation FakePlant](EkoH%20-%20Local%20Catalogue%20and%20FakePlant%20-%202026-12-10.md). Les chemins historiques ci-dessous restent valides pour le mode PostgreSQL, les dossiers et les contrats.
<!-- ekoh-local-20261210:end -->

Current canonical owner: `backend/konnaxion/ekoh/` (not `modules/ekoh-smartvote/` or the compatibility `kollective_intelligence` package). This is a focused implementation map, not an exhaustive file inventory.

| Concern | Active path under `backend/konnaxion/ekoh/` |
|---|---|
| Reference source/projection/cache/storage | `catalog/esco_source.py`, `projection.py`, `cache.py`, `storage.py`, `models.py`, `apps.py`, `migrations/0001_initial.py`, `management/commands/import_esco.py` |
| Typed navigation and correspondence | `catalog/navigation.py`, `domains.py`, `indirect.py`, `etf.py`, `occupation_context.py`, `semantic_enrichment.py`, `enrichment_service.py`; pinned ETF/family/enrichment data |
| GA/GB reference contracts | `services/source_contracts.py`, `ga_experience_0_2.schema.json`, `ga_excerpt_0_1.schema.json` |
| Private declarations | `models/experience.py`, `models/competence.py`; `services/experience_input.py`, `experience_dossier.py`, `competence_input.py`, `competence_dossier.py` |
| Consent and projection | `models/consent.py`, `services/consent_input.py`, `experience_consent.py` |
| Lens and discovery | `services/score_math.py`, `expertise_lens.py`, `expertise_reading.py`, `discovery_query.py`, `expertise_discovery.py` |
| HTTP | `urls.py`, `views/catalogue.py`, `experience.py`, `competence.py`, `consent.py`, `expertise_lens.py`, `discovery.py` (strict JSON parser shared through the private view base) |
| Legacy score/rating | `models/`, `services/multidimensional_scoring.py`, `rating_access.py`, `contextual_analysis.py`, `tasks/recalc.py` (unchanged collection boundary) |
| Migrations | `0001_initial.py`, `0002_remove_expertisecategory_idx_cat_path_and_more.py`, `0003_rating_visibility_and_access.py`, `0004_experience_revision.py`, `0005_competence_revision.py`, `0006_experience_consent.py` |
| Qualification | `catalog/tests.py`, `catalog/test_source_contracts_sql.py`, `catalog/qualification_settings.py`, `tests/test_experience_dossier_sql.py`, `tests/dossier_qualification_settings.py`, `tests/test_ekoh_http.py`, `tests/http_qualification_settings.py`, `tests/http_qualification_urls.py`, focused autonomous tests |

Frontend: `frontend/app/ekoh/personal/page.tsx`, `frontend/modules/ekoh/personal/{PersonalWorkspace.tsx,contracts.ts}`, `frontend/services/ekohPersonal.ts`, existing dashboard/menu/routes and FR/EN locale files. Contract checks: `frontend/scripts/test-ekoh-personal.cjs` and `check-ekoh-personal-contracts.py`.

Permanent qualification: `scripts/Test-EkoH.ps1` invoked by sibling KonnaxionDiag campaign `ekoh-validation`. See [qualification status](../QUALIFICATION_STATUS.md).

Taxonomy loading uses `python manage.py load_isced` (version-pinned CITE-F profile). Shared reference catalogue is explicit `public`; private models use existing WorldRelease auxiliary provisioning. Worlds runtime and clone engine belong only to sibling `Konnaxion_Worlds`; host models mark `worlds_clone_rows = False`. The legacy schema is not a fallback for private records. No new score store, proof-byte store or parallel application. See [data model](EkoH%20and%20Smart%20Vote%20-%20Data%20Model.md) and [technical specification](EkoH%20and%20Smart%20Vote%20-%20Technical%20Specification.md).
