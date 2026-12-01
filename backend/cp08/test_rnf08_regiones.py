"""
RNF-08 — Tabla 2.12 completa: cada región del software contra los valores del manual.
Los valores de MANUAL se tipearon a mano desde la Tabla 2.12. NO copiarlos desde el software.
Ejecutar:  python -m pytest cp08/test_rnf08_regiones.py -v
"""
import numpy as np
import pytest

from curvas_idf.utils import REGIONES_INVIAS, calcular_idf
from cp08.test_rnf import params_de, separar, a_array, PERIODOS_T

MANUAL = {
    "R1": dict(a=0.94,  b=0.18, c=0.66, d=0.83),   # Andina
    "R2": dict(a=24.85, b=0.22, c=0.50, d=0.10),   # Caribe
    "R3": dict(a=13.92, b=0.19, c=0.58, d=0.20),   # Pacífico
    "R4": dict(a=5.53,  b=0.17, c=0.63, d=0.42),   # Orinoquía
}


def test_rnf08_software_tiene_exactamente_las_regiones_del_manual():
    en_software = sorted(str(k) for k in REGIONES_INVIAS)
    assert en_software == sorted(MANUAL), (
        f"Regiones en el software: {en_software}; en el manual: {sorted(MANUAL)}"
    )


@pytest.mark.parametrize("region", sorted(MANUAL))
def test_rnf08_parametros_de_cada_region_igual_al_manual(region):
    p = params_de(region)
    for k, esperado in MANUAL[region].items():
        assert p[k] == pytest.approx(esperado, abs=1e-12), (
            f"{region}: {k}={p[k]}, manual={esperado}"
        )


@pytest.mark.parametrize("M", [50.0, 103.548])
@pytest.mark.parametrize("region", sorted(MANUAL))
def test_rnf08_tabla_de_cada_region_igual_a_ecuacion_2_103(region, M):
    dur, I = separar(a_array(calcular_idf(M, params_de(region))))
    a, b, c, d = (MANUAL[region][k] for k in "abcd")
    esperado = np.array([[a * T**b * M**d / (t / 60) ** c for T in PERIODOS_T] for t in dur])
    assert I.shape == esperado.shape
    np.testing.assert_allclose(I, esperado, rtol=1e-3)