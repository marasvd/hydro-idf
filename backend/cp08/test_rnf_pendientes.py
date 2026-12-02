"""
RNF pendientes y brechas detectadas en la revisión del repositorio.
Complementa cp08/test_rnf.py, cp08/test_rnf08_regiones.py y cp08/test_rnf_api.py.

Colocar en  backend/cp08/  y ejecutar desde  backend/ :
    python -m pytest cp08/test_rnf_pendientes.py -v -s -rx

- No depende de archivos fuera del repositorio (a diferencia de test_rnf_api.py).
- Las pruebas marcadas xfail(strict=True) documentan una BRECHA CONFIRMADA: hoy fallan a
  propósito. Cuando se corrija el código pasarán a XPASS (strict => error) y entonces se
  quita el marcador xfail.
"""
import os
import re
import statistics
import time
from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django
django.setup()

from django.test.utils import setup_test_environment
try:
    setup_test_environment()          # permite el host 'testserver'
except RuntimeError:                  # ya estaba activo
    pass

import numpy as np
import pandas as pd
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from curvas_idf import utils
from curvas_idf.utils import REGIONES_INVIAS, calcular_M, calcular_idf, detectar_region

BACKEND = Path(__file__).resolve().parents[1]
UMBRAL_SEGUNDOS = 10
COD_MESETAS = "32075050"   # R4, está en el catálogo


# ------------------------------------------------------------------ utilidades
def serie(anios=30, semilla=42, inicio=1990, codigo=COD_MESETAS, nombre="MESETAS"):
    """Serie diaria sintética sin faltantes, con las columnas del CSV DHIME."""
    rng = np.random.default_rng(semilla)
    fechas = pd.date_range(f"{inicio}-01-01", periods=anios * 365, freq="D")
    valores = rng.gamma(shape=0.8, scale=9.0, size=len(fechas)).round(1)
    return pd.DataFrame({
        "CodigoEstacion": codigo, "NombreEstacion": nombre,
        "Fecha": fechas.strftime("%Y-%m-%d %H:%M:%S"), "Valor": valores,
    })


def _cliente():
    c = APIClient()                       # sin credenciales
    c.raise_request_exception = False     # un 500 se ve como 500
    return c


def _post(cliente, *dfs):
    archivos = [SimpleUploadedFile(f"parte{i}.csv", d.to_csv(index=False).encode(),
                                   content_type="text/csv") for i, d in enumerate(dfs)]
    return cliente.post("/api/calcular/", {"archivos": archivos}, format="multipart")


def _medir(fn, repeticiones):
    ts = []
    for _ in range(repeticiones):
        t0 = time.perf_counter()
        fn()
        ts.append(time.perf_counter() - t0)
    return ts


# ------------------------------------------------------------------ RNF-03
@pytest.mark.parametrize("anios", [30, 100])
def test_rnf03_tiempos_registrados(anios, record_property):
    """Cierra el pendiente 'tiempos exactos no recuperados': IMPRIME y registra cada tiempo.
    Mide (a) el flujo núcleo y (b) el endpoint real /api/calcular/ con un CSV sintético."""
    df = serie(anios)
    t_nucleo = _medir(lambda: calcular_idf(calcular_M(df)[0], REGIONES_INVIAS[detectar_region(COD_MESETAS)]), 5)
    c = _cliente()
    t_api = _medir(lambda: _post(c, df), 3)
    r = _post(c, df)
    assert r.status_code == 200, r.content[:200]

    print(f"\n[RNF-03] {anios} años | núcleo: mediana {statistics.median(t_nucleo):.3f} s, "
          f"máx {max(t_nucleo):.3f} s | endpoint: mediana {statistics.median(t_api):.3f} s, "
          f"máx {max(t_api):.3f} s | criterio < {UMBRAL_SEGUNDOS} s")
    record_property(f"rnf03_{anios}a_nucleo_max_s", round(max(t_nucleo), 4))
    record_property(f"rnf03_{anios}a_endpoint_max_s", round(max(t_api), 4))
    assert max(t_nucleo) < UMBRAL_SEGUNDOS and max(t_api) < UMBRAL_SEGUNDOS


# ------------------------------------------------------------------ RNF-05
def test_rnf05_endpoint_mismo_csv_mismo_json():
    """Reproducibilidad a nivel de API (los tests existentes solo cubren el flujo núcleo)."""
    df = serie(30)
    c = _cliente()
    j1, j2 = _post(c, df).json(), _post(c, df).json()
    assert j1 == j2


@pytest.mark.xfail(strict=True, reason="BRECHA: procesar_csvs_ideam toma código/nombre del primer archivo "
                                       "y concatena sin validar que todos sean la misma estación.")
def test_rnf05_rechaza_mezcla_de_estaciones():
    a = serie(15, inicio=1990, codigo=COD_MESETAS, nombre="MESETAS")
    b = serie(15, semilla=7, inicio=2005, codigo="21205791", nombre="EL DORADO")
    r = _post(_cliente(), a, b)
    assert 400 <= r.status_code < 500, f"HTTP {r.status_code}: se calculó una curva con dos estaciones distintas"


@pytest.mark.xfail(strict=True, reason="BRECHA: las filas con fecha/valor inválido se eliminan con dropna "
                                       "sin avisar al usuario cuántas fueron.")
def test_rnf05_informa_filas_descartadas():
    df = serie(25).astype({"Valor": object})
    df.loc[df.sample(frac=0.03, random_state=1).index, "Valor"] = "S/D"
    r = _post(_cliente(), df)
    assert r.status_code == 200
    assert "descart" in str(r.json()).lower(), "La respuesta no informa de filas descartadas"


@pytest.mark.xfail(strict=True, reason="BRECHA: _rosner_esd se detiene en el primer paso no significativo; "
                                       "la prueba Generalized ESD declara el mayor i con R_i > lambda_i.")
def test_rnf05_rosner_ejemplo_clasico_de_rosner_1983():
    """54 datos; la referencia (NIST) declara 3 atípicos: 6.01, 5.42, 5.34."""
    datos = [-0.25, 0.68, 0.94, 1.15, 1.20, 1.26, 1.26, 1.34, 1.38, 1.43, 1.49, 1.49, 1.55, 1.56, 1.58,
             1.65, 1.69, 1.70, 1.76, 1.77, 1.81, 1.91, 1.94, 1.96, 1.99, 2.06, 2.09, 2.10, 2.14, 2.15,
             2.23, 2.24, 2.26, 2.35, 2.37, 2.40, 2.47, 2.54, 2.62, 2.64, 2.90, 2.92, 2.92, 2.93, 3.21,
             3.26, 3.30, 3.59, 3.68, 4.30, 4.64, 5.34, 5.42, 6.01]
    assert sorted(utils._rosner_esd(datos, max_outliers=10)) == [5.34, 5.42, 6.01]


# ------------------------------------------------------------------ RNF-04
@pytest.mark.xfail(strict=True, reason="BRECHA: upload.js inserta data.estacion.nombre/codigo (texto del CSV "
                                       "subido) dentro de un template asignado a innerHTML => XSS.")
def test_rnf04_front_no_interpola_datos_del_csv_en_innerhtml():
    js = (BACKEND / "curvas_idf" / "static" / "js" / "upload.js").read_text(encoding="utf-8")
    bloques = re.findall(r"\.innerHTML\s*=\s*`(.*?)`\s*;", js, flags=re.S)
    peligrosos = [b for b in bloques if re.search(r"\$\{\s*data\.estacion\.(nombre|codigo)\s*\}", b)]
    assert not peligrosos, "Datos del CSV interpolados en innerHTML sin escapar"


# ------------------------------------------------------------------ RNF-08
# Valores del manual INVIAS (ejemplo Mesetas, 2.6.6.3), tipeados a mano; mismos que cp07.
MESETAS_M = 103.548
MESETAS_MANUAL_R4 = {(2, 10): 135.1, (5, 10): 157.8, (10, 10): 177.5, (50, 10): 233.4, (100, 10): 262.6,
                     (2, 60): 43.7, (10, 60): 57.4, (100, 60): 84.9,
                     (2, 180): 21.9, (10, 180): 28.7, (50, 180): 37.8, (100, 180): 42.5}


def test_rnf08_valor_dorado_mesetas_con_dataset_del_repo():
    """Activa el 'valor dorado' (hoy test_rnf08_valor_dorado_mesetas está skipped por CSV_MESETAS=None).
    Los esperados salen del manual, no del software. LIMITE: el dataset es sintético (1 día pico/año)."""
    df = pd.read_csv(BACKEND / "cp07" / "mesetas_sintetico.csv")
    M, n, _, _ = calcular_M(df)
    assert n == 25
    assert M == pytest.approx(MESETAS_M, abs=1e-3)
    tabla = pd.DataFrame(calcular_idf(M, REGIONES_INVIAS[detectar_region(COD_MESETAS)])).set_index("duracion_min")
    for (T, t), esperado in MESETAS_MANUAL_R4.items():
        assert tabla.loc[t, f"T{T}"] == pytest.approx(esperado, abs=0.15), f"T={T}, t={t}"


def test_rnf08_parametros_del_front_iguales_a_backend():
    """upload.js duplica los parámetros (PARAMS) y el CSV descargado usa ESA copia."""
    js = (BACKEND / "curvas_idf" / "static" / "js" / "upload.js").read_text(encoding="utf-8")
    en_js = {m.group(1): tuple(float(m.group(i)) for i in range(2, 6)) for m in re.finditer(
        r"(R\d):\s*\{[^}]*?a:\s*([\d.]+),\s*b:\s*([\d.]+),\s*c:\s*([\d.]+),\s*d:\s*([\d.]+)", js)}
    en_py = {k: (v["a"], v["b"], v["c"], v["d"]) for k, v in REGIONES_INVIAS.items()}
    assert en_js == en_py


def test_rnf08_todo_departamento_del_catalogo_tiene_region():
    cat = pd.read_csv(utils._CATALOGO_PATH, dtype=str, low_memory=False)
    cat.columns = cat.columns.str.strip().str.lower()
    sin_region = sorted(set(cat["departamento"].str.strip()) - set(utils.DEPARTAMENTO_A_REGION))
    assert not sin_region, f"Departamentos sin región: {sin_region}"


@pytest.mark.xfail(strict=True, reason="BRECHA latente: detectar_region devuelve 'R1' (con logger.warning) si el "
                                       "departamento no está en el mapa; contradice 'no inventar valores'.")
def test_rnf08_sin_fallback_silencioso_a_R1(monkeypatch):
    monkeypatch.setattr(utils, "_catalogo_cache", {"123456": "Departamento Inexistente"})
    with pytest.raises(ValueError):
        detectar_region("123456")

@pytest.mark.parametrize("codigo, region, estacion", [
    ("0021205791", "R1", "El Dorado (Bogotá)"),
    ("0022060090", "R1", "Olaya Herrera (Tolima)"),
    ("0026130010", "R1", "Pereira (Risaralda)"),
    ("0029045190", "R2", "Aeropuerto E. Cortissoz (Atlántico)"),
    ("0011030050", "R3", "Quibdó (Chocó)"),
])
def test_rnf08_estaciones_de_referencia(codigo, region, estacion):
    assert detectar_region(codigo) == region

@pytest.mark.parametrize("codigo, region, estacion", [
    ("0053115010", "R3", "Aeropuerto Buenaventura (Valle)"),
    ("0051039010", "R3", "Tumaco (Nariño)"),
    ("0026050110", "R1", "Cali, PLTA Río Cauca (interior, sigue R1)"),
])
def test_rnf08_costa_pacifica_en_departamentos_andinos(codigo, region, estacion):
    assert detectar_region(codigo) == region