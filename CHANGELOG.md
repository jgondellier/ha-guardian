# Historique des versions

## 2.5.3
- Mise à jour de HA Guardian : si elle échoue, la raison s'affiche dans le bandeau et dans le journal (jeton refusé par Watchtower, Watchtower injoignable, image non remplacée…). Auparavant, un jeton refusé ne laissait aucune trace et le bouton « Mettre à jour » réapparaissait sans explication.
- README : commande de mise à jour manuelle en cas de blocage.

## 2.5.2
- Prise Shelly Gen2/Gen3/Gen4 : la coupure demande à la prise de se rallumer d'elle-même (`toggle_after`). Le mini-PC ne reste plus éteint si l'appel de rallumage échoue (coupure Wi-Fi, redémarrage du conteneur). HA Guardian vérifie ensuite l'état de la prise et force le rallumage si besoin.
- `.env.example` : précisions sur les modèles Shelly compatibles et le réglage du BIOS du mini-PC.

## 2.5.1
- Sécurité : le compteur d'échecs de connexion ne peut plus être remis à zéro en inondant HA Guardian depuis de nombreuses adresses (un préfixe IPv6 /48 suffisait). Seuls les échecs périmés, puis les adresses ayant le moins d'échecs, sont oubliés.
- Le lien « notes » d'une mise à jour de HA n'accepte plus que des adresses http(s).
- Dépendances à jour (Uvicorn 0.55, httpx 0.29, AsyncSSH 2.24.2, websockets 17.4, pytest 9.2) ; aucune faille connue (pip-audit).
- CI : version de Trivy épinglée au lieu de `latest` (le scanner reçoit le socket Docker du runner).

## 2.5.0
- Zigbee2MQTT : suivi de l'état du pont (`binary_sensor.zigbee2mqtt_bridge_connection_state`) à chaque contrôle, avec une tuile dans le tableau de bord et une alerte s'il reste déconnecté plus de 2 min (réglable).
- Redémarrage automatique optionnel de l'app Zigbee2MQTT (désactivé par défaut, *Réglages* > *Zigbee2MQTT*). Il couvre le cas où le mini-PC perd le réseau quelques minutes : Zigbee2MQTT ne joint plus le coordinateur, le Supervisor abandonne après une dizaine d'essais et l'app reste arrêtée.
- Garde-fous : mode maintenance, période de grâce, délai entre deux relances, aucune relance si un équipement réseau critique est en panne, et 3 relances max. par 24 h (puis alerte « intervention manuelle requise »).
- Le redémarrage passe par l'API de Home Assistant (`hassio.app_restart`, ou `hassio.addon_restart` avant HA 2026.2) : SSH n'est pas nécessaire.

## 2.4.0
- Sécurité pour un accès depuis Internet (derrière le proxy inversé HTTPS de DSM) : voir la section « Accès depuis Internet » du README.
- Blocage de l'adresse IP après N mots de passe faux (5 par défaut sur 15 min, blocage 60 min, tout est réglable dans *Réglages* > *Sécurité de la connexion*). Le nombre d'essais restants s'affiche, le blocage est conservé au redémarrage, et les adresses IPv6 sont comptées par préfixe /64.
- Notification à chaque connexion réussie et à chaque blocage (désactivable). Liste des adresses bloquées avec bouton *Débloquer*, et bouton « Déconnecter les autres appareils ».
- Sessions de 7 jours par défaut (réglable) ; changer `APP_PASSWORD` ferme toutes les sessions. **Après la mise à jour, il faut se reconnecter une fois.**
- Protection CSRF, politique de sécurité du contenu (CSP) stricte, HSTS en https, en-têtes anti-cache sur l'API, version masquée hors du NAS, en-tête `Server` supprimé.
- Les liens d'action des notifications ne servent plus qu'une fois, et un lien falsifié compte comme un échec de connexion.
- Nouvelles variables `.env` : `FORWARDED_ALLOW_IPS` (proxys de confiance, `127.0.0.1` par défaut) et `LISTEN_HOST` (`127.0.0.1` pour n'accepter que le proxy).
- L'interface avertit si le mot de passe est faible ou si le proxy ne transmet pas l'adresse réelle des visiteurs.

## 2.3.0
- Santé de Home Assistant : état des apps (ex add-ons), alerte si l'une s'arrête et redémarrage automatique optionnel (limité, respecte la maintenance).
- Intégrations en échec et réparations proposées par HA, nombre d'erreurs dans le journal (alerte en cas de pic), taille de la base de données.
- Batteries faibles et appareils à batterie injoignables, dans l'interface et le rapport hebdomadaire.
- Réseau : surveillance des équipements (ping, port ou URL) et des routeurs Asus AiMesh (nœuds, charge, appareils connectés).
- Si un équipement critique (routeur principal) tombe, aucune intervention n'est faite sur Home Assistant : la panne vient du réseau.
- Certificats TLS vérifiés pour les équipements surveillés par URL (un certificat auto-signé compte comme « joignable ») et pour le routeur Asus (`ASUS_VERIFY_TLS`). Nouveau réglage `HA_VERIFY_TLS` (désactivé par défaut, comportement inchangé) pour vérifier le certificat de HA en https.

## 2.2.0
- Rappels pendant une panne : tant que Home Assistant reste injoignable, une nouvelle notification part toutes les 30 min (réglable, 0 pour désactiver), avec la durée de la panne, les actions déjà tentées et les boutons d'action.
- Si l'alerte initiale a été retenue par le mode maintenance, un rappel part une fois la maintenance terminée si la panne continue.

## 2.1.2
- Correctif : les commandes `ha` lancées par SSH (sauvegarde avant mise à jour, sauvegardes, redémarrage de HA Core ou du mini-PC, disque dans la santé du mini-PC) passent par un shell de connexion. Elles étaient refusées par le Supervisor (« missing or invalid API token ») car le jeton de l'add-on SSH n'était pas chargé.

## 2.1.1
- Python 3.15 (image Alpine) et dépendances à jour (FastAPI, Uvicorn, httpx, AsyncSSH).
- Correctifs de sécurité Alpine appliqués à chaque construction de l'image ; pip et setuptools retirés de l'image finale (plus aucune faille connue de gravité haute ou critique).
- Actions GitHub mises à jour ; tests exécutés avec la même version de Python que l'image.

## 2.1.0
- Mises à jour par versions numérotées : le bandeau affiche les nouveautés de chaque version, et l'on peut revenir à une version précise (retour arrière).
- Tests automatiques (escalade, maintenance, alertes, sauvegardes, API) lancés à chaque modification.
- Chaque image est testée au démarrage puis analysée (Trivy) avant publication ; une faille critique bloque la publication.
- Attestation de provenance signée pour chaque image publiée.
- Conteneurs durcis : système de fichiers en lecture seule, pas d'élévation de privilèges.
- Dependabot et analyse CodeQL activés sur le dépôt.

## 2.0.0
- Mode maintenance (pause 1 h / 4 h), activé aussi automatiquement pendant les mises à jour HA.
- Double contrôle avant de compter un échec ; état « lent » au-delà d'un seuil de latence.
- Capteurs témoins : alerte si des capteurs (Zigbee) ne donnent plus signe de vie.
- Santé du mini-PC : disque, mémoire, charge, température, durée de fonctionnement + alertes.
- Sauvegardes HA quotidiennes copiées sur le NAS, rotation, téléchargement, alerte si trop anciennes.
- Mises à jour HA visibles dans l'interface, installation avec sauvegarde préalable.
- Wake-on-LAN (manuel et premier palier si le mini-PC est injoignable).
- Signal de vie (healthchecks.io) pour être prévenu si le NAS ou HA Guardian s'arrête.
- Boutons d'action dans les notifications ntfy (liens signés, valables 12 h).
- Rapport hebdomadaire.
- Empreinte SSH du mini-PC mémorisée et vérifiée ; cookie sécurisé derrière HTTPS.
- Image publiée sur GitHub (ghcr.io) et bouton « Mettre à jour » via Watchtower.

## 1.0.0
- Tableau de bord, actions manuelles, chien de garde à 3 paliers, alertes ntfy/Telegram.
