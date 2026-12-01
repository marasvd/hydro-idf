"""
Prueba de mutación de RNF-08. NO modifica ningún archivo del proyecto:
cambia un parámetro del software solo en memoria, corre las pruebas de RNF-08
y lo restaura. Cada mutación DEBE hacer fallar al menos una prueba.

Ejecutar desde la carpeta backend, con el venv:
    python cp08/mutacion_rnf08.py
"""
import os
import sys

sys.path.insert(0, os.getcwd())          # para que 'curvas_idf' y 'cp08' se puedan importar

import pytest
from curvas_idf.utils import REGIONES_INVIAS

ARGS = ["cp08/test_rnf.py", "cp08/test_rnf08_regiones.py", "-k", "rnf08",
        "-q", "--no-header", "--tb=line", "-p", "no:cacheprovider"]

# (región, parámetro, valor equivocado)
MUTACIONES = [
    ("R4", "a", 5.54),
    ("R4", "d", 0.43),
    ("R1", "a", 0.95),
    ("R2", "b", 0.23),
    ("R3", "c", 0.59),
]


def correr(titulo, region=None, clave=None, nuevo=None):
    print(f"\n{'=' * 70}\n{titulo}\n{'=' * 70}")
    if region is None:
        return int(pytest.main(ARGS))
    original = REGIONES_INVIAS[region][clave]
    REGIONES_INVIAS[region][clave] = nuevo
    try:
        return int(pytest.main(ARGS))
    finally:
        REGIONES_INVIAS[region][clave] = original   # siempre se restaura


if __name__ == "__main__":
    base = correr("SIN MUTACION (debe pasar)")
    resultados = []
    for region, clave, nuevo in MUTACIONES:
        original = REGIONES_INVIAS[region][clave]
        titulo = f"MUTACION: {region} {clave} {original} -> {nuevo} (solo en memoria)"
        resultados.append((titulo, correr(titulo, region, clave, nuevo)))

    print("\n" + "=" * 70)
    print("RESUMEN")
    print("  Sin mutacion:", "PASA (correcto)" if base == 0 else f"FALLA/ERROR (codigo {base})  <-- revisar")
    todas = base == 0
    for titulo, r in resultados:
        estado = {1: "DETECTADA", 0: "NO DETECTADA  <-- ninguna prueba la vio"}.get(r, f"ERROR (codigo {r})")
        todas = todas and r == 1
        print(f"  {titulo.replace('MUTACION: ', '')}: {estado}")
    print("=" * 70)
    sys.exit(0 if todas else 1)