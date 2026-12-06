# EkoH — catalogue ESCO et Kristal EkoH

Statut : conception candidate et prévol des sources implémenté. Ce document complète les contrats EkoH et Smart Vote ; il ne les remplace pas. Les fonctionnalités de profils, d'admission, de recherche et de partage ci-dessous ne sont pas encore livrées.

## Responsabilités et limites

- `konnaxion.ekoh` possède l'import du catalogue officiel et ses projections applicatives ; CITE-F et les scores historiques gardent leurs responsabilités. Aucune déclaration ESCO ne modifie le poids Smart Vote.
- Arketype PRF-24 `kristal-ekoh` décrit un portfolio personnel candidat `arketype.kristal-ekoh.candidate/0.1`. Le brouillon Savoir-Faire n'est pas un second format adopté. Le Framework reste propriétaire de l'admission native ; la frontière Konnaxion demeure v7 `7.0.0-draft.3.1`. Un workspace v11 n'est pas automatiquement lisible ou admis par Konnaxion.
- Konnaxion Worlds possède la résolution de release et le routage. Les données personnelles et décisions de partage restent dans leur contexte. Un catalogue de référence partagé, immutable par version et explicitement routé, est la cible à qualifier sur PostgreSQL. Ne pas introduire de repli de requêtes personnelles vers `public` et ne pas changer l'empreinte fixture CITE-F.
- Wikidata, Skope, diK et Kristalizer peuvent contribuer aux alignements revus, mais ne sont pas des dépendances d'exploitation du catalogue ESCO. Aucun identifiant KQ n'est inventé.

## Sources retenues

Ce service utilise la classification ESCO de la Commission européenne.

| Élément | Version | Format |
|---|---|---|
| Distribution de classification, 28 langues | 1.2.1 | ZIP contenant Turtle |
| Ontologie | 2.0.0 | RDF/XML |

Conserver la distribution originale hors Git, dans un répertoire configurable. Pour la machine de préparation, `D:\Konnaxion\10_sources\esco`. Le prévol est en lecture seule, n'utilise ni Django ni PostgreSQL et refuse les octets différents du lot épinglé. Exécuter depuis `backend` :

```powershell
python -m konnaxion.ekoh.catalog.esco_source --source-root "D:\Konnaxion\10_sources\esco"
```

Le JSON de sortie distingue l'identité des fichiers, la lecture CRC complète et la qualification sémantique (non effectuée). Le prévol ne décompresse rien sur disque. Les données intermédiaires éventuelles appartiennent à `30_working`, les manifestes à `20_evidence`. Les chemins Windows sont des exemples, pas des paramètres codés en dur.

Tests autonomes depuis `backend` : `python -m unittest konnaxion.ekoh.tests.test_esco_source -v`.

## Contrat fonctionnel à qualifier

| Lot | Cible | Condition de passage |
|---|---|---|
| A | Prévol et analyse RDF | Vérifier les types, langues, libellés, relations, descriptions indirectes et statuts. Parser RDF conforme, traitement borné en mémoire ; ne pas utiliser de regex comme parseur Turtle. |
| B | Catalogue versionné | URI et révision, termes localisés (préférés et synonymes), relations sourcées, états des concepts ; import atomique et historique, rejeu, conflit d'empreinte ; lecture routée et qualification réelle PostgreSQL/Worlds. |
| C | Compétences et admission | Déclarations, acquisitions multiples, évaluations contextualisées avec source et preuves ; liaison serveur du sujet, émetteur autorisé et version. Un payload candidat valide n'est pas un sceau ni une attestation. |
| D | Partage et découverte | Consentement explicite par compétence/champ, audience et finalité, durée et révocation ; refus par défaut ; filtrage avant comptage, déduplication, classement et pagination. Les droits historiques de scores ne publient pas les compétences. |
| E | Alignement et qualification | Liens versionnés, revue exacte vs proche, pas de dépendance Wikidata ; tests de deux Worlds, release suivante, révocation et non-régression Smart Vote. |

Une autoévaluation n'est pas un mérite. Le repère `can_teach` du brouillon n'est pas ordinal ; une absence de niveau est « non évalué ». Les assertions personnelles, la vérification des pièces et les droits de divulgation sont des états différents. Ne pas récupérer les liens de preuves sur le réseau lors de l'admission. Une autorisation actuelle doit être revérifiée à chaque lecture, même si l'index ou le cache est ancien.

Le futur importeur doit conserver les termes de référence dans les 28 langues et normaliser seulement les formes de recherche. Les identités du sujet sont résolues avec les mécanismes propriétaires, non via un compte EkoH parallèle. Les applications consommatrices gardent invitations et affectations sous leur autorité.

## État du lot 01 — 2026-12-06

Arketype `6756b8f` et Konnaxion `7bc3b95` ont été poussés sur `main` selon les sorties GitSink du propriétaire. Le test PRF-24 (1/1), les cinq tests autonomes ESCO et le prévol réel sous Windows ont réussi. Le rapport JSON porte `catalogue_imported: false` et `rdf_semantics: false`. Voir [qualification](../QUALIFICATION_STATUS.md).

La distribution originale a été déplacée depuis EncyKlopedia vers `D:\Konnaxion\10_sources\esco` avec des empreintes inchangées. L'importeur futur utilise un chemin configurable ; aucune dépendance d'exploitation envers EncyKlopedia. Le prochain lot porte sur l'analyse RDF sémantique et le stockage versionné. La documentation canonique décrit la cible sans la déclarer livrée. Aucun changement de migration, d'API, de données, de verrous ni de Smart Vote n'est introduit par l'overlay documentaire.
