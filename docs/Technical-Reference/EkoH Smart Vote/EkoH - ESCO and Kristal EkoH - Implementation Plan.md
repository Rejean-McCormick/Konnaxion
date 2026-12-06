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

## Lot 02 — implémentation du catalogue de référence

Le parseur RDFLib 7.5.0 travaille par blocs bornés du format physique de la distribution épinglée, sans extraction du ZIP. Ce découpage n'est pas un parseur Turtle générique. Les enregistrements sélectionnés sont analysés par RDFLib : compétences et professions, catégories SKOS utiles, termes directs SKOS, relations URI, descriptions indirectes et objets d'association. Les objets de labels SKOS-XL et les autres sous-graphes (dont NACE) ne sont pas intégralement projetés ; les relations externes sont conservées sous forme d'URI. Les descriptions RDF/HTML sont du texte de source non fiable à afficher brut ou à assainir, pas du HTML de confiance. Les langues sans traduction restent absentes ; le tag `und` représente une chaîne source sans langue.

La projection SQLite temporaire n'est pas la base de production. Aucun fichier fourni par un tiers n'est accepté comme contrat d'import SQL. Pour reproduire l'analyse hors SQL depuis `backend` :

```powershell
python -m konnaxion.ekoh.catalog.projection --source-root "D:\Konnaxion\10_sources\esco" --output "D:\Konnaxion\30_working\esco\esco-1.2.1-projection.sqlite"
```

Le fichier de sortie doit être nouveau et le volume doit accepter les liens physiques (publication sans écrasement). Prévoir plusieurs Go de travail. L'import SQL prépare ou réutilise une projection locale vérifiée dans `--work-dir/projection-cache`, puis la copie dans PostgreSQL dans une transaction. `--apply` est obligatoire ; `--activate` est distinct. Le rejeu même version/même provenance conserve les identités ; un conflit de rapport ou d'empreinte échoue. Une nouvelle version exige l'adaptation explicite du pin et du profil d'extraction. Les tables historiques sont conservées ; aucune réécriture d'une version n'est fournie. Les données de référence sont lues via `public.ekoh_catalog_*`, sans modifier le search_path World. La sélection active est globale à l'instance ; le pin d'une version par WorldRelease n'est pas encore implémenté. Les noms de schéma de contrôle autres que `public` sont rejetés par ce lot.

**Vérification réelle :** 19 077 concepts, 14 257 compétences (13 939 `released`, 318 `obsolete`), 3 046 professions, 1 110 220 termes, 487 602 descriptions résolues, 1 302 271 arêtes et 120 374 objets d'association. 28 langues de compétences, couverture partielle selon la langue. Zéro groupe de libellés préférés en double, zéro description obligatoire ou association non résolue. 62 440 arêtes ciblent des ressources hors projection ; elles restent référencées et ne sont pas déclarées équivalentes à des compétences. Le graphe complet n'a pas été reconstitué. Voir qualification.

**Qualification :** migration, import réel et recherche sur PostgreSQL jetable réussis sous Windows après Fix01. Requalifier le cache et le rejeu de Fix02, puis le vrai routeur et deux Worlds avec la dépendance conforme au verrou. Aucun import ni migration sur Neon ou un environnement partagé sans autorisation. Les déclarations personnelles et l'admission native v7 restent hors de ce lot.

### Fix01 et Fix02 — reprise et observabilité

Fix01 ferme explicitement le curseur SQLite avant la connexion, y compris si COPY échoue (verrou Windows reproduit). L'opérateur a ensuite obtenu 14/14 tests, l'import officiel actif et la recherche exacte de la compétence mécanique.

Fix02 journalise la vérification source, la lecture RDF (octets décompressés, pourcentage approximatif à la frontière des graphes, débit MiB/s, compteurs et temps), la résolution finale et les étapes COPY PostgreSQL sur stderr ; le JSON final reste sur stdout. Le pourcentage ne représente pas le temps restant ni la phase SQL. La résolution finale et chaque COPY peuvent rester silencieux entre deux étapes.

Le cache local est indexé par les sources vérifiées, le format, le SHA256 du code de projection, RDFLib et la version Unicode. Chaque utilisation relit et vérifie les sources originales (SHA256, CRC), puis vérifie l'empreinte, la taille et le rapport de la projection. La publication du dossier complet se fait après validation ; un cache invalide est refusé, jamais réparé ou écrasé silencieusement. Utiliser un répertoire de travail privé de l'opérateur, non partagé avec des auteurs non fiables : le manifeste n'est pas une signature ni une preuve contre un attaquant capable de réécrire le cache et son manifeste. Les projections sont reconstructibles, pas des sources officielles. Le premier import après Fix02 doit encore construire le cache ; un rejeu évite l'analyse RDF mais pas la vérification des sources ni les contrôles SQL.

L'environnement de qualification Windows utilise `uv pip install --python PATH rdflib==7.5.0` si nécessaire, dans le `.venv` existant. Le script livré avec Fix02 vérifie la recherche sur l'import réel puis rejoue le même import, avec le même cache, dans la base PostgreSQL jetable. Aucun changement de migration, de contrat de version ou de verrou Worlds.
