# 🛡️ HA Guardian

Surveillance et intervention sur **Home Assistant** depuis un **NAS Synology** (Docker).

- **Tableau de bord** : HA (version, latence, état « lent »), mini-PC (disque, mémoire, charge, température, durée de fonctionnement), SSH, SLZB-06, capteurs témoins Zigbee, prise connectée.
- **Chien de garde** à paliers : réveil Wake-on-LAN → redémarrage de HA Core (SSH) → redémarrage du mini-PC (SSH) → coupure de la prise. Il inclut un double contrôle, une période de grâce, un délai entre actions et un nombre maximum de coupures par jour.
- **Zigbee2MQTT** : alerte si le pont reste déconnecté de l'adaptateur (2 min par défaut) et relance optionnelle de l'app, par exemple après une coupure réseau du mini-PC pendant laquelle le Supervisor a renoncé à la redémarrer.
- **Mode maintenance** (pause 1 h / 4 h), activé automatiquement pendant les mises à jour.
- **Sauvegardes** HA quotidiennes copiées sur le NAS, avec rotation, téléchargement et alerte si elles sont trop anciennes.
- **Mises à jour HA** visibles dans l'interface et installées après une sauvegarde.
- **Alertes** ntfy / Telegram, **rappels** tant qu'une panne dure, **boutons d'action** dans les notifications ntfy, **rapport hebdomadaire**, **signal de vie** (healthchecks.io).
- **Mise à jour en un clic** de HA Guardian depuis GitHub.

---

## 1. Préparer Home Assistant et le mini-PC

1. **Jeton** : *Profil* > *Sécurité* > **Jetons d'accès longue durée** > *Créer*. Le copier dans `HA_TOKEN`.
2. **Add-on SSH** : installer **Advanced SSH & Web Terminal**, puis régler le port **22** dans l'onglet *Réseau*. La clé du NAS sera ajoutée à l'étape 4.
3. **BIOS du mini-PC** :
   - **Restore on AC Power Loss = Power On** : le PC redémarre seul après une coupure de la prise.
   - **Wake on LAN = Enabled**, si tu veux utiliser le réveil à distance (et renseigner `HA_MAC`).

## 2. Préparer le NAS (DSM 7.1.1)

1. *Panneau de configuration* > *Terminal & SNMP* > **Activer le service SSH**.
2. Avec **File Station**, créer le dossier `docker/ha-guardian`. Y déposer `docker-compose.yml` et `.env.example` depuis ce dépôt.
3. Créer aussi le dossier des sauvegardes, par exemple `backup/home-assistant`.

## 3. Configurer et démarrer

En SSH sur le NAS :

```sh
cd /volume1/docker/ha-guardian
cp .env.example .env
openssl rand -hex 24          # copier le résultat dans UPDATE_TOKEN
vi .env                       # APP_PASSWORD, HA_URL, HA_TOKEN, BACKUP_PATH, UPDATE_TOKEN…
sudo docker-compose pull
sudo docker-compose up -d
```

Ouvrir ensuite **http://IP_DU_NAS:8099**.

> Le conteneur utilise le réseau de l'hôte, ce qui est nécessaire au Wake-on-LAN. Le port se règle avec `PORT` dans `.env`.

## 4. Autoriser le NAS en SSH

Dans l'interface, va dans *Réglages* > **SSH** > *Copier la clé*. Colle-la ensuite dans la configuration (YAML) de l'add-on :

```yaml
ssh:
  username: hassio          # = SSH_USER dans .env
  authorized_keys:
    - ssh-ed25519 AAAA… ha-guardian@synology
```

Redémarre l'add-on. À la première connexion, l'empreinte du mini-PC est mémorisée, puis vérifiée à chaque connexion. Après une réinstallation de HA, utilise *Réinitialiser l'empreinte*.

> Si `ha host reboot` ou `ha backups new` renvoie une erreur de permission, désactive le **mode protection** de l'add-on.

## 5. Tester, puis activer

1. Vérifier que toutes les tuiles sont vertes et que la santé du mini-PC s'affiche (sous 5 minutes environ).
2. Ajouter 1 ou 2 **capteurs témoins** : des capteurs Zigbee qui remontent souvent (température, prise avec mesure).
3. Lancer *Sauvegarder maintenant* et vérifier que le fichier arrive dans `BACKUP_PATH`.
4. Tester les actions manuelles, *Tester les alertes*, puis activer la **sauvegarde automatique** et le **chien de garde**.

| Palier | Action | Par défaut |
|---|---|---|
| Alerte | notification (avec boutons) | 2 échecs (~2 min) |
| Rappel | nouvelle notification tant que la panne dure (durée, actions déjà tentées) | toutes les 30 min |
| 1 | Wake-on-LAN si le PC est injoignable, sinon `ha core restart` | 3 échecs |
| 2 | `ha host reboot` | 6 échecs |
| 3 | coupure de la prise | 10 échecs |

---

## Réseau et routeurs Asus AiMesh

Dans *Réglages* > **Réseau**, déclare un équipement par ligne : `Nom ; adresse IP [; port ou URL] [; critique]`.

```
Routeur principal ; 192.168.1.1 ; critique
Routeur étage (AiMesh) ; 192.168.1.2
```

- Chaque équipement est contrôlé à chaque cycle (ping, port TCP ou page web). Une alerte part après N échecs consécutifs.
- **critique** : si cet équipement ne répond plus, HA Guardian considère que la panne vient du réseau et **n'intervient pas** sur Home Assistant. Ça évite de couper le mini-PC pour rien.
- Pour plus de détails sur le maillage, renseigne `ASUS_URL`, `ASUS_USER` et `ASUS_PASSWORD` dans `.env`. Le routeur principal est alors interrogé toutes les 5 min : modèle, firmware, CPU, RAM, nombre d'appareils et **état de chaque nœud AiMesh**, avec une alerte si un nœud se déconnecte.

> Les routeurs Asus n'acceptent qu'une session d'administration à la fois : la lecture peut déconnecter l'interface web si elle est ouverte au même moment. Cette API n'est pas officielle et son format varie selon les firmwares. Si la lecture échoue, le ping continue de fonctionner.
> Sécurité : désactive l'accès à l'administration du routeur depuis Internet (*Administration* > *Système* > *Enable Web Access from WAN* = Non) et garde le firmware à jour.

## Options utiles

- **Boutons dans les notifications ntfy** : renseigner `PUBLIC_URL` avec une adresse joignable depuis le téléphone (VPN, Tailscale ou l'adresse publique décrite plus bas). Les liens sont signés, valables 12 h et **utilisables une seule fois**.
- **Signal de vie** : créer un « check » gratuit sur healthchecks.io (période 5 min) et mettre son URL dans `HEARTBEAT_URL`. Tu es alors prévenu si le NAS ou HA Guardian s'arrête.
- **HTTPS** : voir la section suivante (proxy inversé de DSM).

## Accès depuis Internet (proxy inversé)

Un VPN (VPN Server de DSM, Tailscale) reste la solution la plus sûre : l'interface peut redémarrer HA et couper le mini-PC. Si tu l'exposes quand même, par exemple sur `haguardian.ton-domaine.fr`, fais-le **uniquement en HTTPS, derrière le proxy inversé de DSM**, jamais en ouvrant le port 8099.

**Protections intégrées** : blocage de l'adresse IP après N mots de passe faux (5 par défaut, réglable dans *Réglages* > *Sécurité de la connexion*, avec la durée du blocage), notification à chaque connexion et à chaque blocage, sessions de 7 jours (réglable) et bouton « Déconnecter les autres appareils », cookie `Secure`/`HttpOnly`/`SameSite=Strict`, protection CSRF, en-têtes de sécurité (CSP stricte, HSTS en https, anti-iframe), liens de notification à usage unique. La liste des adresses bloquées et le bouton *Débloquer* sont dans *Réglages* > *Sécurité*.

1. **Mot de passe** : mets dans `APP_PASSWORD` un mot de passe long (au moins 12 caractères, idéalement une phrase de passe ou `openssl rand -base64 18`). L'interface signale un mot de passe trop faible.
2. **DNS** : chez ton registrar, crée un enregistrement `A` `haguardian` vers l'IP publique de ta box (ou un `CNAME` vers ton adresse DDNS Synology si l'IP change).
3. **Box / routeur** : redirige les ports **443** (et **80**, utile au renouvellement Let's Encrypt) vers le NAS. Ne redirige **pas** le port 8099.
4. **Certificat** : DSM > *Panneau de configuration* > *Sécurité* > *Certificat* > *Ajouter* > *Let's Encrypt*, nom de domaine `haguardian.ton-domaine.fr`.
5. **Proxy inversé** : DSM > *Panneau de configuration* > *Portail de connexion* > *Avancé* > *Proxy inversé* > *Créer* :
   - Source : `HTTPS`, nom d'hôte `haguardian.ton-domaine.fr`, port `443`, cocher **Activer HSTS** ;
   - Destination : `HTTP`, `localhost`, port `8099` (bien `localhost` : c'est ce qui permet à HA Guardian de faire confiance aux en-têtes du proxy) ;
   - *En-tête personnalisé* : ajoute `X-Forwarded-For` = `$proxy_add_x_forwarded_for` et `X-Forwarded-Proto` = `$scheme` s'ils n'y sont pas déjà.
   Puis dans *Certificat* > *Paramètres*, associe le certificat Let's Encrypt à cette entrée du proxy.
6. **Vérifier** : ouvre `https://haguardian.ton-domaine.fr` depuis le téléphone **en 4G** (Wi-Fi coupé). Dans *Réglages* > *Sécurité*, « Ton adresse vue par HA Guardian » doit être ton IP 4G. Si elle affiche `127.0.0.1`, le proxy ne transmet pas l'adresse réelle : le blocage bloquerait alors tout le monde en même temps (corrige l'étape 5 avant d'aller plus loin).
7. Mets `PUBLIC_URL=https://haguardian.ton-domaine.fr` dans `.env` pour les boutons des notifications, et **protège ton sujet ntfy** (sujet au nom imprévisible et `NTFY_TOKEN`, ou Telegram) : les liens d'action y circulent.
8. Optionnel : `LISTEN_HOST=127.0.0.1` dans `.env` pour que l'interface ne soit plus joignable qu'à travers le proxy (le port 8099 n'écoute plus sur le réseau local).

Si le proxy n'est pas sur le NAS (autre machine, Cloudflare Tunnel…), indique son adresse dans `FORWARDED_ALLOW_IPS` (par défaut `127.0.0.1,::1`). N'y mets jamais `*` : n'importe qui pourrait alors se faire passer pour une autre adresse et contourner le blocage.

**Bloqué toi-même ?** Le blocage expire tout seul après la durée réglée. Sinon, connecte-toi depuis une autre adresse (Wi-Fi de la maison si tu étais en 4G, ou l'inverse) et clique sur *Débloquer*.

## Mise à jour de HA Guardian

Une **version** est publiée quand le numéro du fichier `VERSION` change sur `main`. GitHub Actions :
1. lance les tests ;
2. construit l'image et la démarre pour vérifier qu'elle répond ;
3. l'analyse avec Trivy (une faille critique bloque la publication) ;
4. publie `ghcr.io/jgondellier/ha-guardian:latest` et `:X.Y.Z`, avec une attestation de provenance signée ;
5. crée la release GitHub avec les notes du `CHANGELOG.md`.

Ensuite, dans l'interface (vérification toutes les 6 h ou avec le bouton *Vérifier*), un bandeau **« Nouvelle version disponible »** liste les nouveautés. Clique sur **Mettre à jour** : Watchtower télécharge l'image et recrée le conteneur, puis la page se recharge. L'historique, les réglages et la clé SSH sont conservés.

Les modifications poussées sans changer `VERSION` ne produisent qu'une image `edge`, jamais proposée à la mise à jour.

**Revenir à une version précédente** : dans `docker-compose.yml`, remplace `:latest` par la version voulue (par exemple `:2.0.0`), puis lance `sudo docker-compose up -d`. Remets `:latest` pour suivre à nouveau les mises à jour.

**Vérifier qu'une image vient bien de ce dépôt** (depuis un poste avec la CLI GitHub) :
```sh
gh attestation verify oci://ghcr.io/jgondellier/ha-guardian:latest --owner jgondellier
```

> Le paquet GHCR doit être **public** pour que le NAS le télécharge sans authentification : sur GitHub, ouvre *Packages* > *ha-guardian* > *Package settings* > *Change visibility*.

## Développement

```sh
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest
```

## Sécurité

- Ne publie jamais le port 8099 sur Internet. Pour un accès à distance : VPN, ou proxy inversé HTTPS (voir « Accès depuis Internet »).
- `.env` contient le jeton HA et n'est jamais envoyé sur GitHub (voir `.gitignore`).
- Les conteneurs tournent avec un système de fichiers en lecture seule et sans élévation de privilèges.
- Watchtower a accès au Docker du NAS (c'est nécessaire pour remplacer le conteneur). Son API n'écoute que sur le NAS lui-même et exige `UPDATE_TOKEN`. La principale protection reste donc ton compte GitHub : active la double authentification.

## Dépannage

- **Journaux** : `sudo docker logs -f ha-guardian` et `sudo docker logs ha-guardian-watchtower`.
- **`can't start new thread`** (ne devrait pas arriver avec l'image Alpine) : ajouter `security_opt: [seccomp:unconfined]` au service `ha-guardian`.
- **« Watchtower injoignable »** : vérifier que le conteneur `ha-guardian-watchtower` tourne et que `UPDATE_TOKEN` est rempli dans `.env`, puis relancer `sudo docker-compose up -d`.
- **Le bouton « Mettre à jour » ne change rien** : la raison s'affiche dans le bandeau et dans le journal (à partir de la 2.5.3). Pour mettre à jour à la main, depuis le dossier du projet sur le NAS : `sudo docker-compose pull && sudo docker-compose up -d --force-recreate`. Cette commande réaligne aussi le jeton `UPDATE_TOKEN` entre les deux conteneurs.
- **Construire localement sans GitHub** : dans `docker-compose.yml`, décommenter `build: .`, puis lancer `sudo docker-compose up -d --build`.
