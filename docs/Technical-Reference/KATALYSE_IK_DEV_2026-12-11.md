# Katalyse IK draft owner adapter — FakePlant development

The project-scoped authenticated human owner action POST
`projects/{id}/katalyse-ik/` is enabled only for DEBUG and an unexpired
explicit local development lane scoped to FakePlant Atlas-47 (release 132).
The owner checks the same physical release schema and current project
manager permission on each call, including replay. The local transport
MAC is lane/issuer scoped; it is not a production identity federation.
It uses short-lived per-direction local keys controlled by the operator.

Intake issues a scoped IK envelope and intention; return verifies the
reviewed projection and register receipts; feedback explicitly records
a changes-requested test decision, not acceptance. ProjectResource control
records are transactionally persisted under the project lock; generic
resource mutations refuse their reserved namespace. These are private
development project metadata records, not Stockage capture, publication
or Orgo task writes. Deleting the project or administrator actions remain
owner-controlled. No new migration or World release change.

The exact installed IK draft profile/schema/runtime file SHA-256 values are
pinned; no implicit index activation. Production remains blocked until
peer identity and authorization are adopted and independently tested.


<!-- ekoh-video-p7-20261213:begin -->
## Extension de qualification FakePlant : projet vidéo p7

Le périmètre historique Atlas-47 (p4) reste disponible. La nouvelle
qualification permet de sélectionner explicitement, pour une seule lane
de développement à la fois, p4 ou p7, sur la release 132 du même World
FakePlant. Le contrôle du propriétaire, les signatures, l'expiration et
les profils IK draft restent obligatoires.

Le scénario vidéo p7 vérifie en lecture les trois références Task
canoniques Orgo et leurs références sources KeenKonnect. Les statuts
de chaque système restent distincts. Katalyse reçoit un instantané minimal
des tâches et de leurs références, sans dossiers personnels ni identifiants
d'accès Orgo. La proposition et la décision de retour non acceptante sont
des preuves de qualification de développement, pas une admission en production.
<!-- ekoh-video-p7-20261213:end -->
