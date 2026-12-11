# EkoH — catalogue local ESCO, Kristal EkoH et découverte FakePlant

**État consolidé local — 10 décembre 2026.** Complément aux contrats GC1–GC4 et au registre de qualification. Le contrat de domaine EkoH, CITE-F et Smart Vote reste inchangé. Les résultats ci-dessous proviennent des journaux opérateur de la conversation et des packs de livraison identifiés ; ils ne constituent ni une nouvelle campagne globale ni une qualification de production.

## 1. Objectif fonctionnel

Une organisation peut chercher un savoir-faire, indépendamment du poste d'un employé. Le Kristal EkoH permet de conserver les expériences, la provenance de l'apprentissage (travail, formation, pratique personnelle, bénévolat, etc.), leur contexte, les valuations et citations. Le propriétaire choisit les extraits qu'il partage. Une compétence peut avoir des niveaux différents selon les conditions réelles de son exercice. Une autoévaluation n'est ni une attestation ni un score.

La recherche de personnes reste autorisée et limitée au contexte humain et WorldRelease actif. Le vocabulaire public sert à identifier la compétence ; une URI ESCO, un métier, un lien CITE-F ou une suggestion sémantique ne constitue pas une preuve de maîtrise. Aucune modification automatique des scores Smart Vote ou de la réputation.

## 2. Architecture de référence et stockage

| Couche | Propriétaire / stockage | Invariant |
|---|---|---|
| ESCO officiel | Commission européenne, distribution 1.2.1 TTL (28 langues) et modèle 2.0.0 RDF/XML, sources épinglées hors Git | Ne pas modifier la source. |
| Projection locale opérationnelle | Konnaxion, ESCO 1.2.1, six langues de travail Konstellation : de, en, es, fi, fr, it | Tous les concepts et associations sont conservés ; descriptions sans langue conservées (`und`). |
| Catalogue SQLite numérique | Un fichier public en lecture seule par génération, partagé par les lectures Konnaxion ; pas une copie par World ni par Kristal | URI/version stables ; vérification SHA-256 et métadonnées ; pas de données personnelles. |
| Dossiers personnels | PostgreSQL, tables EkoH du WorldRelease et autorisations locales | Identité, révisions, consentements, portée et isolation ne migrent pas vers SQLite. |
| Kristal EkoH | Arketype PRF-24, formats candidats 0.1 et 0.2 ; espace personnel | Ne pas embarquer le catalogue complet, ne pas confondre candidat et admission native. |

Les termes, synonymes et descriptions sont sélectionnés selon le périmètre linguistique. Les relations nécessaires et les identifiants ne sont pas traduits ni recréés. La source officielle complète permet une reconstruction ultérieure pour d'autres langues. La projection reste une référence dérivée, pas un nouveau standard.

La chaîne reproductible vérifie les sources, réutilise le cache de projection RDF qualifié, construit le fichier numérique, compare toutes les lignes des cinq familles et vérifie intégrité et références. Aucun import du gros catalogue dans Neon n'est requis pour ce mode. L'ancien stockage PostgreSQL est conservé en place tant que sa suppression n'est pas qualifiée et autorisée séparément. Aucun gain de taille de Neon n'est présumé du seul branchement du lecteur.

### Artefact local construit le 9 décembre

- Chemin opérateur : `C:\mycode\Konnaxion\Tandem_Local\ESCO-1.2.1\catalogue-sqlite-ml6\catalogue.sqlite`.
- Fichier : 252 268 544 octets (240,58 Mio).
- SHA-256 : `c92127569fed570a0c6fba5aaa755e4ad2faa455bde9e6a5c37234529042ce1b`.
- Projection : `konnaxion.ekoh.esco-projection/1`, version 1.2.1.
- 19 077 concepts, 120 374 associations, 351 346 termes, 920 436 arêtes, 105 767 descriptions.
- Source archive : `2f3d468ab42b9caea47fde4a39ef7e2638969254002d20958290c95477aa4b3f`.
- Turtle : `b003edd850f32d61a11e4713611ed4ad2a87597b413238de647ca08f5e0eb272`.
- Ontologie : `65dc9b2cfd345f246a1e7bd3ee8688e2646f6f6042f1f587b552eb5d49b53360`.

Ces empreintes identifient les octets qualifiés, non une version universelle de stockage. Une génération différente doit avoir son propre manifeste et sa qualification.

## 3. Lecteur applicatif et exploitation

Pack `Konnaxion-EkoH-Lecteur-SQLite.zip` : installer backend arrêté, via `Installer-Lecteur-SQLite.ps1`. Il contrôle la version des sources modifiées, reconstruit l'enrichissement canonique et vérifie son empreinte avant installation (SHA-256 du journal : `dee91dc2c46a0323849a885247e307ff47094a9047fa60e3597f03950bea086e`).

Deux variables locales opt-in dans `backend/.env` :

- `EKOH_CATALOGUE_SQLITE` : chemin absolu du fichier.
- `EKOH_CATALOGUE_SHA256` : empreinte hexadécimale de la génération.

Services dans `backend/konnaxion/ekoh/` : `catalog/storage.py`, `catalog/catalogue_refs.py`, `catalog/navigation.py`, `catalog/occupation_context.py`, `catalog/enrichment_service.py`, `services/expertise_reading.py` et `catalog/sqlite_reader.py`. Le curseur dédié ne touche pas la connexion World. Le lecteur utilise `mode=ro&immutable=1`, vérifie SHA et identité des sources, refuse les fichiers auxiliaires WAL/SHM/journal, puis passe en lecture seule ; il renvoie CatalogueUnavailable si la référence est invalide. Il adapte les requêtes SELECT internes à paramètres liés. Pas de repli silencieux sur un autre catalogue. L'import PostgreSQL est refusé lorsque le mode SQLite est actif.

Le mode PostgreSQL historique reste disponible après retour arrière du pack, backend arrêté (`Installer-Lecteur-SQLite.ps1 -RetourArriere`). Sauvegardes locales dans `%LOCALAPPDATA%/EkoH-Atelier/installations`. Redémarrer le backend après changement de mode et vérifier les lectures. Ne pas copier les secrets ni écrire la base ou ses tables pour effectuer un changement documentaire.

Les contrats de recherche, de navigation, de relations et les ponts directs/indirects CITE-F restent versionnés avec leurs règles de couverture. Le retour d'un candidat d'enrichissement ne certifie aucune compétence individuelle. Le rapprochement général de toutes les URI avec le miroir Wikidata local n'a pas été qualifié ; il est indépendant du lecteur SQLite.

## 4. FakePlant : 40 parcours, recherche et consentements

Pack `Kristal-EkoH-FakePlant-40.zip` : 40 dossiers candidats et index, installés dans `Tandem_Local/Kristal-EkoH-FakePlant-40`. Les profils présentent des expériences variées, pas uniquement professionnelles. Le pack `Konnaxion-FakePlant-EkoH-Simulation.zip` vérifie les sources organisationnelles, les URI ESCO et les ponts de personas avant installation. Il associe les 40 parcours à des codes du registre canonique, 164 expériences et 21 acteurs déjà présents dans des scénarios. Les autres alias n'inventent pas de nouveaux employés ; rôle et affiliation canoniques restent ceux du registre. Une contribution inconnue ne permet pas de découvrir une personne pour la capacité correspondante.

L'interface `/u/fakeplant/w/fp-electromecanique-informatique/keenkonnect/projects/fakeplant-video` présente le besoin de filmer une vidéo de formation. Elle contient deux parcours distincts :

- simulation fictive en lecture seule, avec `GET /api/u/{universe}/w/{world}/v1/ekoh/simulation/expertise/`, schéma de réponse `ekoh.fakeplant-discovery/1`, accès authentifié dans le World actif, phases before/shared/revoked, filtre par URI, locale et autorisations scénarisées ; aucun consentement réel, compte, ni score créé ;
- découverte personnelle habituelle, dont le catalogue fournit le concept puis la découverte s'effectue à travers les grants de la personne. Le lien Mon EkoH reste disponible.

Sources : `backend/konnaxion/ekoh/fixtures/fakeplant_expertise_simulation.json`, `services/fakeplant_simulation.py`, `views/fakeplant_simulation.py`, `urls.py`, `frontend/app/keenkonnect/projects/fakeplant-video/page.tsx`. Le pack épingle les releases et n'autorise pas une nouvelle release sans requalification. La simulation ne transforme pas les parcours candidats en admissions natives ou consentements réels.

### Démonstration dirigeant

Le scénario met en valeur la recherche de compétences parmi les employés : cinq résultats de recherche, divers contextes et niveaux déclarés. La vidéo ne doit pas faire d'une personne le sujet central. TeamBuilder, Orgo, Konfid, Katalyse et Konstellation-Light peuvent illustrer la suite du projet (équipe, coordination, accès, revue, transmission), sans affirmer une intégration opérationnelle non qualifiée. Les référentiels internationaux (CITE-F de l'UNESCO, ESCO européen) soutiennent ce langage commun. Les notices techniques et résultats de test restent dans la documentation de développement.

## 5. Compacité et décisions de déploiement

Mesures PostgreSQL sur la référence de test (16.13, six langues) : référence 691 314 688 octets ; version numérique PostgreSQL 449 003 520 ; gain 242 311 168 octets. Les deux représentations ont été comparées pour les lignes edge/term, 27 cas de lecture, caméra et test HTTP de consentement. La solution locale SQLite a ensuite retenu 252 268 544 octets, avec parité intégrale des cinq familles. Les deux mesures ne sont pas des mesures de gain effectif sur la base distante.

Diagnostic local du 10 décembre : base 788 029 440 octets, tables de catalogue PostgreSQL 222 281 728 octets. Six Worlds FakePlant PASS_SCHEMA, identifiants 132–137 ; aucun dossier personnel courant dans ce diagnostic avant installation de la simulation. Ces zéros ne démontrent pas la disparition ni la présence de données historiques ailleurs.

Les 40 dossiers téléchargés comptaient 10 868 164 octets logiques, dont 9 049 131 octets techniques dupliqués (14 fichiers techniques uniques) ; l'étude de déduplication ne prouve pas l'adoption d'une nouvelle structure native dans la cohorte. Le catalogue public n'est jamais dupliqué dans les Kristals. Toute migration de représentation doit préserver identités, sémantique, provenance et les contrats Framework/Kit épinglés.

## 6. Qualification et travaux ouverts

Voir le registre `../QUALIFICATION_STATUS.md` pour les preuves et dates. Les retours opérateur confirment construction SQLite, activation locale et contrôles FR/EN/DE/ES/IT/FI. Qualification Playwright le 10 décembre : PASS sur World électromécanique et informatique release 132, résultats 5/6/5 et visibilité du candidat ciblé false/true/false. Le film de présentation se sert des captures mais ne constitue pas une nouvelle qualification.

Restent à distinguer : retrait des anciennes tables de référence PostgreSQL (aucune suppression autorisée ici), qualification intégrale des autres Worlds et vérification des 44 mises à niveau historiques, mapping Wikidata, admission native Kristal, intégrations opérationnelles avec les autres systèmes et qualification de production. Le moteur Worlds demeure la propriété de Konnaxion_Worlds ; maintenir et qualifier le moteur là-bas.

Ce service utilise la classification ESCO de la Commission européenne.
