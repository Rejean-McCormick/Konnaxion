# Reprise des décisions Konnaxion vers Orgo

Cette extension de l’adaptateur utilise le profil adopté `governance.decision.execute/1.0.0`. Voir `INTERACTION_KERNEL_INTEGRATION.md` pour les responsabilités et `QUALIFICATION_STATUS.md` pour les qualifications historiques. Une acceptation reste distincte du résultat métier.

## Compatibilité

Les nouvelles décisions avec provenance complète utilisent une clé `decision:v2:` suivie de l’empreinte JCS du tableau de chaînes qui contient le World source, le numéro de version de la release source, le numéro de décision, la révision, l’organisation destinataire et le World cible. La corrélation emploie le même suffixe et des points comme séparateurs. Le contenu reste dans l’empreinte sémantique IK. Les numéros de World sont remplacés ici par les clés de World uniques du moteur. Deux installations Konnaxion indépendantes utilisant les mêmes clés et numéros ne sont pas distinguées.

La recherche en base conserve la clé, l’enveloppe, le statut et l’identifiant antérieurs. Si les deux générations existent ou si le contenu diffère, arrêter le rejeu et rapprocher les deux enregistrements chez leurs propriétaires. Une ancienne émission sans provenance complète demande un examen manuel. Ne jamais la renommer pour forcer son passage.

## Reprise bornée

Exécuter depuis le backend dans l’environnement prévu. Remplacer les deux identifiants numériques par ceux de la release d’origine. Les exemples ne font que lire les candidats. Les deux modes requièrent le contexte exact. Le mode `deliver` accepte les lignes en file depuis 60 secondes par défaut, les reprises échues et les tentatives abandonnées dont le bail a expiré. Le mode `receipts` se limite aux lignes acceptées et utilise GET. Le résultat final vérifie le signal, l’acceptation, le workflow, l’interaction, l’organisation, la corrélation et l’empreinte.

```sh
python manage.py ik_recover_emissions --world-id 7 --release-id 12 --mode deliver
python manage.py ik_recover_emissions --world-id 7 --release-id 12 --mode receipts
```

L’option `--apply` déclenche des échanges réels et modifie le suivi local. L’option `--limit` borne la taille du lot. Poursuivre avec `--after-id` selon la sortie `more_due_after_id`, puis repartir de zéro au passage suivant. Surveiller les erreurs, le nombre de candidats et l’ancienneté, y compris celle des acceptations. Une erreur de lecture ne justifie jamais de republier une décision. Les statuts `dead` et `delivered` nécessitent un examen. Aucun ordonnanceur installé automatiquement.

Chaque opération prend une réservation dans `world_release_scope`, sort de la transaction avant HTTP puis revérifie le World, la release, le numéro de tentative et le bail avant écriture. Une panne après le POST peut nécessiter de refaire la requête identique. L’unicité dépend du maintien des enregistrements d’idempotence Orgo. L’ordre de mise à niveau est décrit dans la note Orgo `IK_RECONCILIATION_DECISIONS.md`.
