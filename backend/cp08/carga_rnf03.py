"""
Prueba de carga y estrés (RNF-03 desempeño / escalabilidad) - solo librería estándar.

Colocar en  backend/cp08/  y ejecutar con el servidor corriendo (otra terminal):
    python manage.py runserver --noreload
    python cp08/carga_rnf03.py

Variables opcionales (PowerShell:  $env:LEVELS="1,5,10"):
    BASE     URL del servidor            (por defecto http://127.0.0.1:8000)
    LEVELS   usuarios concurrentes       (por defecto 1,5,10,25,50,100)
    ANIOS    años de la serie del CSV    (por defecto 30)
    TIMEOUT  segundos antes de dar la petición por fallida (por defecto 30)

Cada "usuario" es un hilo que hace peticiones seguidas sin pausa (peor caso).
Escenarios:
    A) GET  /api/estaciones/   lectura ligera (mapa)
    B) POST /api/calcular/     cálculo completo con CSV de N años (carga de CPU)
Criterio: 0 errores y p95 < 10 s (mismo umbral de RNF-03).
"""
import http.client
import os
import random
import statistics
import threading
import time
from urllib.parse import urlparse

BASE = os.environ.get("BASE", "http://127.0.0.1:8000")
LEVELS = [int(x) for x in os.environ.get("LEVELS", "1,5,10,25,50,100").split(",")]
ANIOS = int(os.environ.get("ANIOS", "30"))
TIMEOUT = float(os.environ.get("TIMEOUT", "30"))
UMBRAL = 10.0
ITER_GET, ITER_POST = 20, 5          # peticiones por usuario y por escenario
COD = "32075050"                     # Mesetas, está en el catálogo (R4)

U = urlparse(BASE)
HOST, PORT = U.hostname, U.port or 80


# ---------------------------------------------------------------- datos de prueba
def csv_sintetico(anios, semilla):
    from datetime import date, timedelta
    rng = random.Random(semilla)
    d0, n = date(1990, 1, 1), anios * 365
    filas = ["CodigoEstacion,NombreEstacion,Fecha,Valor"]
    for i in range(n):
        f = d0 + timedelta(days=i)
        filas.append(f"{COD},MESETAS,{f:%Y-%m-%d} 00:00:00,{rng.gammavariate(0.8, 9.0):.1f}")
    return "\n".join(filas).encode()


def multipart(contenido):
    b = "----carga" + str(random.getrandbits(48))
    cuerpo = (f'--{b}\r\nContent-Disposition: form-data; name="archivos"; filename="serie.csv"\r\n'
              f"Content-Type: text/csv\r\n\r\n").encode() + contenido + f"\r\n--{b}--\r\n".encode()
    return cuerpo, f"multipart/form-data; boundary={b}"


CUERPOS = [multipart(csv_sintetico(ANIOS, s)) for s in range(8)]   # se generan una vez


# ---------------------------------------------------------------- peticiones
def peticion(metodo, ruta, cuerpo=None, ctype=None):
    """Devuelve (segundos, motivo). motivo = 'ok' o el tipo de error (código HTTP / excepción)."""
    t0 = time.perf_counter()
    try:
        c = http.client.HTTPConnection(HOST, PORT, timeout=TIMEOUT)
        c.request(metodo, ruta, body=cuerpo, headers={"Content-Type": ctype} if ctype else {})
        r = c.getresponse()
        r.read()
        c.close()
        return time.perf_counter() - t0, "ok" if r.status == 200 else f"HTTP {r.status}"
    except Exception as e:
        return time.perf_counter() - t0, type(e).__name__


def usuario(escenario, resultados, k):
    for i in range(ITER_GET if escenario == "GET" else ITER_POST):
        if escenario == "GET":
            r = peticion("GET", "/api/estaciones/")
        else:
            cuerpo, ct = CUERPOS[(k + i) % len(CUERPOS)]
            r = peticion("POST", "/api/calcular/", cuerpo, ct)
        resultados.append(r)


def etapa(escenario, usuarios):
    resultados, hilos = [], []
    t0 = time.perf_counter()
    for k in range(usuarios):
        h = threading.Thread(target=usuario, args=(escenario, resultados, k))
        hilos.append(h)
        h.start()
    for h in hilos:
        h.join()
    dur = time.perf_counter() - t0
    tiempos = sorted(t for t, _ in resultados)
    motivos = {}
    for _, m in resultados:
        if m != "ok":
            motivos[m] = motivos.get(m, 0) + 1
    errores = sum(motivos.values())
    p = lambda q: tiempos[min(len(tiempos) - 1, int(q * len(tiempos)))]
    ok = errores == 0 and p(0.95) < UMBRAL
    print(f"{escenario:4s} | {usuarios:3d} usuarios | {len(resultados):4d} peticiones | "
          f"{len(resultados)/dur:6.1f} req/s | mediana {statistics.median(tiempos):6.3f} s | "
          f"p95 {p(0.95):6.3f} s | máx {tiempos[-1]:6.3f} s | errores {errores:3d} | "
          f"{'CUMPLE' if ok else 'NO CUMPLE'}" + (f" {motivos}" if motivos else ""), flush=True)
    return ok


def main():
    print(f"[RNF-03 carga] servidor {BASE} | serie {ANIOS} años | criterio: 0 errores y p95 < {UMBRAL:.0f} s")
    print(f"[RNF-03 carga] inicio {time.strftime('%Y-%m-%d %H:%M:%S')}")
    if peticion("GET", "/api/estaciones/")[1] != "ok":
        raise SystemExit("El servidor no responde 200 en /api/estaciones/. ¿Está corriendo runserver?")
    for escenario in ("GET", "POST"):
        quiebre = None
        for n in LEVELS:
            if not etapa(escenario, n) and quiebre is None:
                quiebre = n
        print(f"--> {escenario}: " + (f"primer nivel que NO cumple = {quiebre} usuarios"
                                      if quiebre else f"cumple hasta {LEVELS[-1]} usuarios concurrentes"))
    print(f"[RNF-03 carga] fin {time.strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()
