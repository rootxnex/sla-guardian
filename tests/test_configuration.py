import importlib


def test_persistence_backend_defaults_to_memory(monkeypatch):
    monkeypatch.setenv("SLA_GUARDIAN_SKIP_ENV_FILE", "1")
    monkeypatch.delenv("PERSISTENCE_BACKEND", raising=False)
    import app.core.config as config

    reloaded = importlib.reload(config)
    assert reloaded.settings.persistence_backend == "memory"


def test_invalid_persistence_backend_is_rejected(monkeypatch):
    monkeypatch.setenv("PERSISTENCE_BACKEND", "unknown")
    import app.core.config as config

    try:
        importlib.reload(config)
        assert False, "invalid configuration must fail safely"
    except ValueError as exc:
        assert "PERSISTENCE_BACKEND" in str(exc)
    finally:
        monkeypatch.setenv("PERSISTENCE_BACKEND", "memory")
        importlib.reload(config)
