import pytest

import vuelos_baratos as vb


@pytest.fixture(autouse=True)
def sin_pausas(monkeypatch):
    """Las pruebas no esperan entre reintentos de la página de Google."""
    monkeypatch.setattr(vb, "PAUSA_PAGINA", 0)
