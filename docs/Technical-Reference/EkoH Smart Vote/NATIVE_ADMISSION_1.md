# Admission persistante native EkoH — C03
Migration 0007 et admission privée des Kristals natifs. La qualification en base jetable a réussi (19 tests unitaires, 2 tests HTTP/SQL). Le Lot03 installe le code après la mise à niveau vérifiée de toutes les releases actives. Les autres releases doivent être mises à niveau ou reconstruites avant promotion; elles ne sont pas modifiées automatiquement. Le mode de production n'est pas déclaré admis par cette qualification locale.

## Contrat de développement installé
Après l'aperçu Lot01, POST `me/native-dossier/admission/` dans le contexte World/release authentifié :
- scope : world_id et release_id résolus au contexte ;
- capsule : exactement l'artefact et le snapshot v9 déjà vérifiés ;
- accept : true, action explicite du titulaire ;
- expected_previous_revision : zéro à la première admission, sinon la révision précédente ;
- preview_sha256 : digest exact du candidat présenté.

GET de la même route : reçu de la dernière admission privée et capsule reconstruite vérifiable, ou null quand il n'existe aucune admission. Le reçu enregistre les projections créées lors de l'admission, pas une garantie qu'elles sont restées inchangées après des modifications manuelles.

## Garanties
- Une lignée admise par compte et release. Le titulaire est conservé après la première admission, même après rotation de la clé de prévisualisation. Un transfert entre releases/hosts reste une opération explicite à concevoir, jamais un clonage de données personnelles.
- Le document candidat est stocké une fois par révision, en JSON texte compact exact (évite la normalisation numérique du JSONB); les engagements sont reconstruits. Les expériences et compétences utilisent les services propriétaires existants et des UUID déterministes. Pas de duplication du référentiel ESCO ou des fichiers de preuve.
- L'expérience conserve le contexte, les tâches et les références. Les valuations du dossier évaluent l'expérience entière : aucun niveau n'est attribué arbitrairement à une compétence particulière. Les valuations et preuves restent dans le document source; les citations projetées sont non vérifiées.
- Admission limitée aux expériences autodéclarées. Le synthétique, les tiers non liés et les références ESCO invalides restent refusés.
- Rejeu identique sans nouvelle ligne, conflit de révision refusé; changement de révision invalide les anciens partages par leurs révisions, sans créer de consentement. Une modification manuelle concurrente de projection provoque un conflit à l'admission suivante. Aucune disparition de référence ou d'expérience implicite : la réconciliation/retrait explicite reste à compléter.
- Une transaction crée les projections et le reçu ou annule tout. Pas de score, Smart Vote, attestation ni divulgation automatique. La table native est non clonable au même titre que les déclarations et consentements existants.
- Mise à niveau par migration 0007 seulement. Le service de mise à niveau refuse tout autre écart de schéma, de migration, de fixture ou de canari; conserve l'identité active et les données existantes. Le Lot03 exécute ce service uniquement sur les releases actives, puis vérifie l'inventaire et le rejeu.

## Relation au Lot01
Le document NATIVE_PREVIEW_1.md décrit le contrat initial de prévisualisation sans persistance. Après 0007, le contexte renvoie native_admission=true uniquement si une lignée a été admise dans cette release. Un Kristal vierge ne peut plus être relié à nouveau lorsqu'une lignée existe. La prévisualisation demeure sans écriture.

## Tests
19 tests unitaires (contrats existants + projection native) ; deux tests HTTP/SQL ciblés avec sessions, CSRF, isolation, rollback après une écriture, découverte avant/après partage/révision, clonage physique et migration/rejeu d'une release existante. Docker et venv doivent être disponibles. Aucun test HTTP sur la base réelle dans ce lot.
