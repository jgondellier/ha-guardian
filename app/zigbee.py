"""Zigbee2MQTT : surveille l'état du pont (connexion à l'adaptateur Zigbee) et relance
l'app quand il reste déconnecté, par exemple après une coupure réseau du mini-PC
pendant laquelle le Supervisor a renoncé à la redémarrer."""
import logging
import re
import time

from . import db, devices, network, notify, watchdog

log = logging.getLogger("guardian.zigbee")

RESTART_PREFIX = "Redémarrage auto de Zigbee2MQTT"
OFFLINE_STATES = {"off", "unavailable"}
_SLUG_RE = re.compile(r"^[a-z0-9_\-]+$")

_last_restart: dict = {"ts": 0.0}


def offline_since(st: dict | None, now: float) -> float | None:
    """Instant depuis lequel le pont est déconnecté, ou None s'il est connecté
    (ou dans un état inconnu, par exemple au démarrage de HA)."""
    if not st or st.get("state") not in OFFLINE_STATES:
        return None
    return devices._parse_ts(st.get("last_changed")) or now


def restart_blocker(settings: dict, offline_for: float, now: float, last_restart: float,
                    restarts_today: int, maintenance: bool, grace_until: float,
                    network_down: bool) -> str | None:
    """Raison de ne PAS relancer l'app, ou None si le redémarrage est autorisé."""
    s = settings
    if not s["z2m_autorestart"]:
        return "désactivé"
    if offline_for < s["z2m_offline_minutes"] * 60:
        return "trop tôt"
    if maintenance:
        return "maintenance"
    if now < grace_until:
        return "grâce"
    if network_down:
        return "réseau"
    # Laisser à Z2M le temps de redémarrer et de se reconnecter avant de réessayer
    wait = max(s["cooldown_minutes"], s["z2m_offline_minutes"]) * 60
    if now - last_restart < wait:
        return "délai"
    if restarts_today >= s["z2m_max_restarts_per_day"]:
        return "limite"
    return None


async def restart_app(slug: str) -> str:
    if not _SLUG_RE.match(slug):
        raise RuntimeError("Identifiant d'app invalide")
    try:
        return await devices.ha_service("hassio", "app_restart", {"app": slug}, timeout=90)
    except RuntimeError as exc:
        if "HTTP 400" not in str(exc):
            raise
        # HA antérieur à 2026.2 : le service s'appelle encore « addon_restart »
        return await devices.ha_service("hassio", "addon_restart", {"addon": slug}, timeout=90)


async def check(settings: dict) -> None:
    """Appelé à chaque contrôle, quand Home Assistant répond."""
    entity = settings["z2m_entity"].strip()
    if "." not in entity:
        watchdog.state["z2m"] = None
        return
    now = time.time()
    try:
        st = await devices.ha_state(entity)
    except Exception as exc:  # noqa: BLE001
        watchdog.state["z2m"] = {"ok": None, "error": type(exc).__name__}
        return
    if st is None:
        watchdog.state["z2m"] = {"ok": None, "error": f"Entité introuvable : {entity}"}
        return

    since = offline_since(st, now)
    offline_for = 0 if since is None else now - since
    threshold = settings["z2m_offline_minutes"] * 60
    watchdog.state["z2m"] = {"ok": since is None, "state": st.get("state"),
                             "offline_since": since}

    await watchdog.alert(
        "z2m", since is not None and offline_for >= threshold, "🐝 Zigbee2MQTT déconnecté",
        f"Le pont Zigbee2MQTT est déconnecté depuis {int(offline_for // 60)} min.",
        recovered="Zigbee2MQTT de nouveau connecté")
    if since is None:
        await watchdog.alert("z2m_limit", False, "", "")
        return

    blocker = restart_blocker(
        settings, offline_for, now, _last_restart["ts"],
        db.count_events_since(RESTART_PREFIX, now - 86400),
        bool(watchdog.maintenance_until()), watchdog.state["grace_until"],
        bool(network.critical_down()))
    if blocker == "limite":
        if "z2m_limit" not in watchdog.state["alerts"]:
            db.add_event("error", "Zigbee2MQTT : limite quotidienne de redémarrages atteinte")
        await watchdog.alert("z2m_limit", True, "🛑 Zigbee2MQTT toujours déconnecté",
                             "Limite quotidienne de redémarrages atteinte : "
                             "intervention manuelle requise.", priority=5)
        return
    if blocker:
        return

    slug = settings["z2m_app_slug"].strip()
    _last_restart["ts"] = now
    db.add_event("action", f"{RESTART_PREFIX} (déconnecté depuis {int(offline_for // 60)} min)")
    try:
        msg = await restart_app(slug)
        db.add_event("ok", f"Zigbee2MQTT : {msg}")
        await notify.send("🔧 Zigbee2MQTT relancé",
                          f"Pont déconnecté depuis {int(offline_for // 60)} min : app redémarrée.",
                          priority=3)
    except Exception as exc:  # noqa: BLE001
        db.add_event("error", f"{RESTART_PREFIX} : échec — {exc}")

