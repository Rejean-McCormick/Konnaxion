# Konnaxion : identité et collaboration dans les séances Ékole

Konnaxion conserve les identités, groupes et autorisations qui lui appartiennent. Un identifiant de groupe, un header World ou une proposition de rôle ne vaut jamais autorisation opérationnelle. Pour le pilote, configurer les vrais comptes Orgo de qualification et le World de qualification via les outils propriétaires; l'extension n'invente pas une identité, ne crée pas de compte et ne synchronise pas les groupes sans accord.

Orgo utilise son AuthGuard existant et interroge l'instance Worlds de qualification via un canal mTLS épinglé. La lecture Worlds locale n'est pas une attestation Konnaxion. Si le SSO est déjà configuré, l'utilisateur peut employer son parcours existant, mais aucun nouveau flux SSO ni fédération de classe n'est attesté par ce pack. Avant production, mettre en place l'autorité de membership vérifiée pour les releases/organisations réelles et qualifier révocation et délégation. Ne pas activer de pont d'identité par simple configuration d'un header.

## Parcours de classe : réutilisation de l'identité commune, sans couplage métier (phase 5)

Konnaxion et Orgo sont des clients du même fournisseur OIDC, non fournisseurs
l'un pour l'autre. Le domaine Education conserve ses contrôles d'organisation,
d'acteur, de permission, de World, de release et de rôle. Le portail Orgo
`/education-session` réutilise `auth/sso/start`, le callback `/sso` et
`auth/sso/complete`. Après authentification, le navigateur peut revenir à la
séance via un UUID en fragment URL, jamais un jeton. Aucun droit n'est déduit
d'une connexion Konnaxion. Associer chaque identité externe par **issuer +
subject**, pas par courriel. Une inscription ou un lien d'identité ne crée
pas de membre World ni de rôle de mission.

Configuration pilote : Konnaxion `COMMON_OIDC_ENABLED`,
`COMMON_OIDC_SERVER_URL`, client ID/secret propre; Orgo `OIDC_ISSUER`,
`KOA_SHARED_OIDC_ISSUER`, `OIDC_CLIENT_ID`, `ORGO_PUBLIC_URL` et
`KOA_TANDEM_SSO_MODE=ready` avec organisation et univers explicites.
Vérifier l'égalité exacte des issuers, les redirect URIs des deux clients et
la provision des identités; garder `COMMON_OIDC_ALLOW_AUTO_SIGNUP=false`
sauf décision d'exploitation documentée. Un passage à `enforce` nécessite
la validation de l'opérateur, y compris l'identité de secours. Ne jamais
activer l'auto-login administrateur sur un poste partagé.

Le fournisseur réel, ses limites de débit, les liens de comptes et les
autorisations réelles de classe doivent être testés sur une installation
dédiée. Aucun échange de données d'élèves ni appel Konnaxion métier n'est
ajouté par cet overlay. Les tests Orgo de connexion HTTP locale ne prouvent
pas l'interopérabilité OIDC en ligne.
