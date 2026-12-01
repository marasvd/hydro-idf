"""
Pruebas de RNF-03 (tiempo real), RNF-04 (subida) y RNF-06 (acceso) contra el API real
(Django REST Framework), usando los CSV reales del IDEAM/DHIME.
Ejecutar:  python -m pytest cp08/test_rnf_api.py -v -s
"""
import os
import time
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from django.test.utils import setup_test_environment
try:
    setup_test_environment()       # permite el host 'testserver'
except RuntimeError:               # ya estaba activo
    pass

import pytest
from django.conf import settings
from django.core.files import uploadhandler
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

# ------------------------------------------------------------
# CSV reales (estación 37055010). Son 3 partes de UNA misma serie:
# 1961-..., 1980-... y 2000-...; el endpoint las concatena.
# ------------------------------------------------------------
CARPETA_CSV = Path(r"C:\Users\maria\OneDrive\Escritorio\PRUEBA ORINOQUIA")
ARCHIVOS_CSV = ["descargaDhime3.csv", "descargaDhime1.csv", "descargaDhime.csv"]
UMBRAL_SEGUNDOS = 10


@pytest.fixture(scope="module")
def csvs_reales():
    rutas = [CARPETA_CSV / n for n in ARCHIVOS_CSV]
    faltan = [str(r) for r in rutas if not r.exists()]
    assert not faltan, f"Faltan CSV reales: {faltan}"
    return [(r.name, r.read_bytes()) for r in rutas]


@pytest.fixture
def cliente():
    c = APIClient()                      # sin credenciales: ni login, ni token, ni cookie
    c.raise_request_exception = False    # un 500 se ve como 500, no como excepción del test
    return c


def _subir(cliente, csvs):
    archivos = [SimpleUploadedFile(n, b, content_type="text/csv") for n, b in csvs]
    return cliente.post("/api/calcular/", {"archivos": archivos}, format="multipart")


# ------------------------------------------------------------
# RNF-03 — Rendimiento: tiempo del endpoint real con los 3 CSV
# (mide el servidor; no incluye red ni el dibujo de la gráfica en el navegador)
# ------------------------------------------------------------
def test_rnf03_calcular_endpoint_real_menos_de_10s(cliente, csvs_reales):
    """Mismo POST con los 3 CSV reales, dos veces en el mismo proceso:
    1) primera petición: incluye importar URLconf, pandas, scipy y matplotlib (en frío)
    2) segunda petición: servidor ya caliente (uso normal)
    El criterio se evalúa sobre la segunda; la primera se imprime para el informe.
    Para la cifra en frío, correr este test solo:  -k rnf03  (si no, otras pruebas ya importaron las librerías)."""
    tiempos = []
    for _ in range(2):
        t0 = time.perf_counter()
        r = _subir(cliente, csvs_reales)
        tiempos.append(time.perf_counter() - t0)
        assert r.status_code == 200, f"HTTP {r.status_code}: {r.content[:300]!r}"
    frio, caliente = tiempos
    print(f"\n[RNF-03] {len(csvs_reales)} CSV reales | primera petición (frío): {frio:.2f} s"
          f" | segunda (caliente): {caliente:.2f} s")
    assert caliente < UMBRAL_SEGUNDOS, f"En caliente tardó {caliente:.2f}s (máx {UMBRAL_SEGUNDOS}s)"


# ------------------------------------------------------------
# RNF-04 — Confidencialidad: la subida no se escribe a disco
# Django escribe a un archivo temporal las subidas que superan
# FILE_UPLOAD_MAX_MEMORY_SIZE. Se espía ese manejador.
# ------------------------------------------------------------
@pytest.mark.parametrize("n_archivos", [1, 3], ids=["1_archivo", "3_archivos"])
def test_rnf04_subida_no_se_escribe_a_disco(cliente, csvs_reales, monkeypatch, n_archivos):
    llamadas = []
    original = uploadhandler.TemporaryFileUploadHandler.new_file

    def espia(self, *args, **kwargs):
        llamadas.append(args)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(uploadhandler.TemporaryFileUploadHandler, "new_file", espia)
    _subir(cliente, csvs_reales[:n_archivos])
    total = sum(len(b) for _, b in csvs_reales[:n_archivos])
    assert not llamadas, (
        f"Django escribió la subida a disco temporal "
        f"({total} bytes de CSV; límite en memoria = {settings.FILE_UPLOAD_MAX_MEMORY_SIZE})"
    )


# ------------------------------------------------------------
# RNF-06 — Control de acceso (acceso libre, sin autenticación)
# ------------------------------------------------------------
def test_rnf06_calcular_con_csv_reales_sin_credenciales(cliente, csvs_reales):
    """El flujo principal completo funciona sin ninguna credencial."""
    r = _subir(cliente, csvs_reales)
    assert r.status_code == 200, f"HTTP {r.status_code}: {r.content[:300]!r}"


RUTAS = [
    ("get", "/"),
    ("get", "/api/estaciones/"),
    ("get", "/api/resumen/"),
    ("get", "/api/idf/xx/"),
    ("get", "/api/png/a/xx/"),
    ("get", "/api/imagen/a/xx/"),
    ("post", "/api/calcular/"),
    ("post", "/api/calcular/png/"),
]


@pytest.mark.parametrize("metodo,ruta", RUTAS)
def test_rnf06_ninguna_ruta_exige_credenciales(cliente, metodo, ruta):
    """Ninguna ruta responde 401/403. (Con datos inválidos responderá 400/404, y eso es correcto.)"""
    r = getattr(cliente, metodo)(ruta)
    assert r.status_code not in (401, 403), (
        f"{metodo.upper()} {ruta} exige credenciales (HTTP {r.status_code})"
    )


def test_rnf06_configuracion_drf_sin_autenticacion():
    """La configuración declara acceso libre; si alguien agrega IsAuthenticated, esto falla."""
    rf = settings.REST_FRAMEWORK
    assert rf.get("DEFAULT_AUTHENTICATION_CLASSES") == []
    assert rf.get("DEFAULT_PERMISSION_CLASSES") == []