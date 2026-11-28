"""Zigbee2MQTT : détection du pont déconnecté et redémarrage automatique encadré."""
import time
from datetime import datetime, timezone

from app import db, devices, network, watchdog, zigbee
from conftest import run

NOW = 1_800_000_000.0


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def settings(**over):
    s = dict(db.DEFAULT_SETTINGS, z2m_autorestart=True, cooldown_minutes=5)
    s.update(over)
    return s


def blocker(s=None, offline_for=600, last=0.0, today=0, maintenance=False, grace=0.0, net=False):
    return zigbee.restart_blocker(s or settings(), offline_for, NOW, last, today,
                                  maintenance, grace, net)


def test_etat_du_pont():
    assert zigbee.offline_since({"state": "on"}, NOW) is None
    assert zigbee.offline_since({"state": "unknown"}, NOW) is None  # démarrage de HA
    assert zigbee.offline_since({"state": "off", "last_changed": iso(NOW - 300)}, NOW) == NOW - 300
    assert zigbee.offline_since({"state": "unavailable"}, NOW) == NOW


def test_garde_fous_du_redemarrage():
    assert blocker() is None
    assert blocker(settings(z2m_autorestart=False)) == "désactivé"
    assert blocker(offline_for=60) == "trop tôt"
    assert blocker(maintenance=True) == "maintenance"
    assert blocker(grace=NOW + 60) == "grâce"
    assert blocker(net=True) == "réseau"
    assert blocker(last=NOW - 120) == "délai"
    assert blocker(today=3) == "limite"


def fake_ha(monkeypatch, state, offline_seconds):
    async def ha_state(entity_id):
        return {"entity_id": entity_id, "state": state,
                "last_changed": iso(time.time() - offline_seconds)}
    services = []

    async def ha_service(domain, service, data=None, timeout=20):
        services.append((service, data))
        return f"{domain}.{service} exécuté"
    monkeypatch.setattr(devices, "ha_state", ha_state)
    monkeypatch.setattr(devices, "ha_service", ha_service)
    monkeypatch.setattr(zigbee, "_last_restart", {"ts": 0.0})
    return services


def test_relance_apres_deconnexion_prolongee(env, monkeypatch):
    services = fake_ha(monkeypatch, "off", 180)
    db.save_settings({"z2m_autorestart": True})
    run(zigbee.check(db.get_settings()))
    assert services == [("app_restart", {"app": "45df7312_zigbee2mqtt"})]
    assert "z2m" in watchdog.state["alerts"]
    assert any(c[1] == "🔧 Zigbee2MQTT relancé" for c in env)
    # Contrôle suivant : le délai empêche de relancer en boucle
    run(zigbee.check(db.get_settings()))
    assert len(services) == 1


def test_aucune_relance_par_defaut_ni_si_connecte(env, monkeypatch):
    services = fake_ha(monkeypatch, "off", 600)
    run(zigbee.check(db.get_settings()))          # désactivé par défaut
    assert services == [] and "z2m" in watchdog.state["alerts"]
    services = fake_ha(monkeypatch, "on", 600)
    db.save_settings({"z2m_autorestart": True})
    run(zigbee.check(db.get_settings()))
    assert services == [] and "z2m" not in watchdog.state["alerts"]


def test_pas_de_relance_si_reseau_critique_en_panne(env, monkeypatch):
    services = fake_ha(monkeypatch, "off", 600)
    db.save_settings({"z2m_autorestart": True})
    monkeypatch.setattr(network, "critical_down", lambda: ["Routeur principal"])
    run(zigbee.check(db.get_settings()))
    assert services == []


def test_ancien_nom_du_service(monkeypatch):
    calls = []

    async def ha_service(domain, service, data=None, timeout=20):
        calls.append(service)
        if service == "app_restart":
            raise RuntimeError("HTTP 400 : Service not found")
        return "ok"
    monkeypatch.setattr(devices, "ha_service", ha_service)
    assert run(zigbee.restart_app("45df7312_zigbee2mqtt")) == "ok"
    assert calls == ["app_restart", "addon_restart"]


def test_identifiant_dangereux_refuse():
    import pytest
    with pytest.raises(RuntimeError):
        run(zigbee.restart_app("x; reboot"))
