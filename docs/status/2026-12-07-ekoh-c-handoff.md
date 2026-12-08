# Passation C — EkoH / Konnaxion (GC4)

**Clôture du chantier local : 7 décembre 2026, après GC3c.** Destinataire : conversation maîtresse A (Arketype), B (Orgo), C (Konnaxion). Ce rapport consolide le snapshot documentaire fourni (`kOA_contexte_20261208_010227_cc974469.zip`), les overlays effectivement livrés jusqu'à GC3c et les rapports d'exécution opérateur. Il ne certifie ni la production ni l'état des autres produits. Aucun nouveau développement dans GC4.

## 1. Livrables et responsabilités

| Lot | Résultat |
|---|---|
| GC1a/b, ETF, enrichissement + Fix01 | Catalogue versionné, recherche typée, ponts sémantiques et couverture, référence uniquement |
| GC2-Preview / Contracts | Collecteur interne, déduplication, validations GA/GB et frontière candidate/native |
| GC2a + Fix01 / GC2b | Dossier privé et compétences/valuations par révisions, citations non vérifiées |
| GC2c / GC2d | Consentement révocable, lecture Lens personnelle explicite |
| GC2e / GC2f | Recherche autorisée par destinataire, Mon EkoH FR/EN, deux Lens comparables |
| GC3a | Campagne permanente KonnaxionDiag `ekoh-validation` |
| GC3b + Fix01 | HTTP de test, sessions, CSRF, JSON strict, Worlds, parcours et frontière Smart Vote |
| GC3c | Politique générique Worlds de non-clonage des lignes privées et qualification physique |
| GC4 | Alignement documentaire uniquement ; GC3d navigateur reporté à qualification globale |

Konnaxion reste propriétaire de ses déclarations, consentements et interprétations. Konnaxion_Worlds reste propriétaire du moteur WorldRelease et des opérations de copie. KonnaxionDiag orchestre la qualification ; il n'est pas un moteur métier ni un PEP. Arketype/Kristal restent propriétaires des formats et autorités de preuve ; Orgo de ses références de travail. Aucun système parallèle ajouté.

## 2. Catalogue et contrats de reprise

- ESCO classification 1.2.1, Turtle officiel 28 langues, ontologie 2.0.0. Import externe sous `D:\Konnaxion\10_sources\esco` (chemin configurable), cache de projection local et six tables `public.ekoh_catalog_*`. Pas de données personnelles dans ces tables. Catalogue complet constaté : 19 077 concepts, 14 257 compétences dont 13 939 actives, 3 046 professions dont 3 039 actives. CITE-F/ISCED-F 2013 demeure la taxonomie des domaines (profil 113 catégories). Les correspondances directes/indirectes, ETF et enrichies ne sont jamais des preuves. Rejeu SQL de l'enrichissement qualifié dans GC1-Fix01 ; 12 004/13 939 candidats, 13 932 avec candidat ou contexte. Voir le plan pour les sources, provenance et mesures de couverture ; une proposition IA n'est pas une correspondance institutionnelle.
- GA `arketype.kristal-ekoh.experience-candidate/0.2` / `arketype.kristal-ekoh.excerpt-preview/0.1` : fixtures synthétiques, validation de schéma, sujet, révision, contenu, type/URI et release ESCO. PRF-24 et candidat GA ne constituent pas une admission Kristal native. Aucun changement du verrou/profil Kristal adopté localement. Vérification des références n'est pas vérification de l'émetteur.
- GB `orgo.esco-work-references/1` : rôles/professions et annotations de tâches (occupation, savoir-faire, connaissance), référence exacte organisation/tâche/révision/événement/pièce selon contrat. Une assignation ou une tâche terminée ne démontre pas une contribution personnelle. Le dossier peut citer Orgo, sans lecture externe vérifiée. La coordination interproduits réelle reste à établir.

## 3. Parcours livré

Les six couches sont distinctes : faits et expériences → assertions/valuations → correspondances sémantiques → Expertise Lens → lecture d'expertise CITE-F → Lens d'application (Smart Vote séparée). Les API sont sous `/api/u/<universe>/w/<world>/v1/ekoh/` avec le runtime exact ; `me/experiences/`, `me/competences/`, `me/consents/`, `me/context/`, `shared/discovery/<uuid>/`, `shared/consultation/<uuid>/`, POST `me/expertise-reading/` et `me/expertise-discovery/`. Les contrats détaillés, modèles et chemins sont dans les références canoniques, pas réinventés ici.

Les trois migrations `0004`–`0006` existent et sont qualifiées sur base jetable ; pas de migration de base réelle par les overlays. Expériences et compétences sont révisées par append-only, tombstones terminaux ; consentements nominatifs séparés par finalité, scope et révision. Une lecture personnelle utilise uniquement les grants self-to-self admissibles. Recherche par profession/compétence exacte sans score possible ; domaine/threshold exige la paire découverte + calcul sur même compétence/révision/destinataire/scope. Filtrage avant déduplication, comptage, rang et pagination. Pas de cache privé, pas de profil public implicite, pas de staff bypass. Pseudonymat limité au destinataire/release, pas une garantie contre réidentification. Une Lens ajustable peut permettre d'inférer certaines mesures via des calculs répétés ; consentement explicite et avertissement UI nécessaires.

Lecture subjective autoévaluée, pas d'admission vérifiée. Méthodes/échelles explicites, qualité/maîtrise/fréquence distinctes de complexité ; manque != zéro. Bornes actuelles : 128 grants pour lecture personnelle, 256 projections autorisées pour découverte ; refus explicite plutôt que troncature. Moyenne des scores des domaines demandés pour classement, pas de ranking universel. `UserExpertiseScore` et poids Smart Vote ne sont pas alimentés automatiquement. Pas de registre Lens persistant. Interface `/ekoh/personal` intégrée, formulaires simples avec JSON avancé et destinataires par identifiant.

## 4. Qualification constatée

Dernier rapport utilisateur : KonnaxionDiag 4.2.5 run `20261208T005331Z-035c6f17`, 7 décembre 2026 19:53–19:56 heure de Toronto (8 décembre UTC). N00 PASS 0,5 s ; N02 PASS 166,4 s ; N03 PASS 34,6 s ; N04 PASS 3,2 s. GC3a tests diagnostic 7/7. Composition finale du script : 83 autonomes + 10 catalogue SQL + 22 dossier SQL + 6 HTTP/clonage + 8 contrats frontend + 6 payloads = 135 contrôles dans ces groupes (décompte reconstruit, le dernier résumé rapporte les quatre PASS, pas un compteur détaillé). Le rapport GC2f détaillé attestait 129/129, FR/EN 9 772 feuilles par langue et 124 clés. GC3b-Fix01 a corrigé la double lecture JSON POST sous session CSRF sans affaiblir la validation.

Rejouer en PS7, Docker Desktop actif, environnement backend et dépendances frontend installés :

```powershell
Set-Location C:\mycode\Konnaxion\KonnaxionDiag
python kdiag.py run ekoh-validation --target 'C:\mycode\Konnaxion\Konnaxion'
```

Les tests restent dans Konnaxion (`scripts/Test-EkoH.ps1`), rapports `.konnaxiondiag/current` remplaçables. PostgreSQL jetable, pas de données réelles, ni Git, ni lock de livraison, ni release admission. Aucun nouveau test exécuté pour GC4 documentaire.

## 5. Limites et points à reprendre globalement, sans rouvrir C

| Point | État / précaution |
|---|---|
| Native Kristal / attestations | Non admises ; contrat de vérification, identité et autorité à établir avec A |
| Orgo réel | Contrat GB qualifié sur fixtures/références ; lecture et vérification externe non branchées |
| Konfid | Non raccordé en runtime ; ne jamais remplacer le contrôle local obligatoire par un succès simulé |
| Smart Vote | Aucune nouvelle influence automatique ; admission de métriques vérifiées et politique d'application distinctes |
| Confidentialité | GC3c : `worlds_clone_rows = False` sur ExperienceRevision, CompetenceRevision, ExperienceConsent ; source intacte, cible vide. Promotion existante ≠ clone. Avant usage réel mettre à jour/redémarrer tous les processus de copie ; vérifier copies historiques et politiques backup/export/rétention. Pas de portabilité privée inter-release automatique |
| Qualification globale | Navigateur réel, environnement déployé, OIDC/MFA/proxy, migrations de production et cycle de livraison restent à qualifier ; le PASS ciblé n'est pas un verdict complet |
| Périmètre volontaire | Individus nommés, même WorldRelease ; pas d'audience collective/inter-World, registre Lens persistant, stockage de preuves externes, index privé ou purge historique |

Décision de clôture : ne pas lancer GC3d comme lot autonome, ne pas créer de nouveaux mécanismes ni imposer d'empreintes de livraison à ce stade. Consolider A/B/C dans la conversation maîtresse, puis y décider de l'intégration globale. Les autres chantiers ne sont pas modifiés.

## 6. Références canoniques de Konnaxion

- [État de qualification](../Technical-Reference/QUALIFICATION_STATUS.md)
- [Plan d'implémentation](../Technical-Reference/EkoH%20Smart%20Vote/EkoH%20-%20ESCO%20and%20Kristal%20EkoH%20-%20Implementation%20Plan.md)
- [Vue d'ensemble](../Technical-Reference/EkoH%20Smart%20Vote/EkoH%20-%20System%20Overview.md)
- [Modèle de données](../Technical-Reference/EkoH%20Smart%20Vote/EkoH%20and%20Smart%20Vote%20-%20Data%20Model.md)
- [Spécification technique](../Technical-Reference/EkoH%20Smart%20Vote/EkoH%20and%20Smart%20Vote%20-%20Technical%20Specification.md)
- [Architecture des fichiers](../Technical-Reference/EkoH%20Smart%20Vote/ekoh-module-file-architecture.md)
- Worlds : `docs/Technical-Reference/Worlds/12_SECURITY_AND_FAILURE_MODES.md` et `docs/status/2026-12-07-private-clone-row-policy.md` dans le dépôt propriétaire.
- KonnaxionDiag : `docs/EKOH_QUALIFICATION.md`.
