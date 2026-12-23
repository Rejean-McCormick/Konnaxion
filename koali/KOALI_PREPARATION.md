# Ouvrir une instance locale et préparer ses données

## Ouverture ordinaire

L’API locale ne lance plus de migration. L’ouverture habituelle de Koali prépare encore ses dépendances, puis vérifie l’état de Konvergence. Si la base n’est pas prête, ce contrôle peut arrêter le démarrage. Un état indisponible ne donne jamais l’autorisation d’initialiser une base. Examiner les variables héritées, le fichier local de configuration Django et les cibles réelles avant toute ouverture. Le fonctionnement courant des applications peut toujours lire ou écrire leurs propres données.

## Préparation explicite du propriétaire

La préparation est réservée à une opération distincte du responsable de la cible. Elle passe par le paramètre PowerShell `-PrepareKonnaxion` du script de bootstrap Koali. Ne pas combiner ce paramètre avec `-CheckOnly`. Un démarrage ordinaire ne le transmet jamais. L’installateur de correctifs ne lance aucun de ces scripts.

- En mode isolé, `KOALI_KX_TEST_PROFILE=1` conserve les variables de test et les vérifications de `Use-KoaliKonnaxionTest.ps1`. Le profil est fixe et ne prend aucun fichier de cible.
- En mode normal, fournir aussi `-KonnaxionTargetFile` avec le chemin absolu d’un JSON local préparé indépendamment des variables héritées. Ne le remplir qu’à partir d’une cible explicitement identifiée, sans mot de passe. Les sept champs sont des chaînes. Les quatre premiers correspondent à la configuration Django, `redis` au point de terminaison Redis sans identifiants, et les deux derniers à la connexion PostgreSQL effective, y compris si un port est redirigé.

Exemple fictif sans valeur de déploiement.

```json
{
  "host": "127.0.0.1",
  "port": "5544",
  "database": "exemple_local",
  "user": "exemple",
  "redis": "redis://127.0.0.1:6001/1",
  "serverAddress": "127.0.0.1",
  "serverPort": "5544"
}
```

Le contrôle vérifie le module Django local, l’unique alias PostgreSQL, l’URL effective Worlds, le courtier et le stockage de résultats puis interroge la connexion en lecture seule. Il refuse les paramètres de routage non couverts et les URL PostgreSQL comportant une requête. Les deux commandes du propriétaire utilisent le même processus Django. Le contrôle est répété entre migration et application du paquet. Si le second contrôle échoue, la migration déjà effectuée reste en place. L’identité Redis est vérifiée sur sa configuration, sans preuve de l’instance distante.

Le fichier de cible exprime une intention locale. Il ne remplace ni le contrôle des droits ni une procédure de mise en production. La vérification compare des identifiants de connexion, elle ne démontre pas que le contenu d’une base est celui attendu. Conserver une sauvegarde de données indépendante.

Références du projet — `docs/README.md`, `docs/Technical-Reference/UNIVERSES_WORLDS_INTEGRATION.md`, `backend/config/settings/base.py`, `koali/Use-KoaliKonnaxionTest.ps1` et le chargeur `backend/worlds_config/settings.py` du moteur Worlds.
