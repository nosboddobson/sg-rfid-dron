"""
test_jd_patio3.py
-----------------
Prueba de integración con JD Edwards para validar el soporte de Patio 3.

MODOS:
  --check            (por defecto) Verificaciones SIN efectos secundarios:
                       - Variables de entorno de JD configuradas
                       - Conectividad TCP al servidor JD
                       - Acceso a la carpeta compartida de JD
                       - Estado del archivo jsonout.txt

  --generate P30     ⚠️ EFECTO REAL: crea un conteo en JD para la ubicación indicada.
                     Usar solo cuando se quiera validar de verdad que JD acepta
                     los códigos de Patio 3 (P30..P35 / P3T).

  --wait             Después de --generate, espera y revisa si JD generó jsonout.txt
                     y si contiene ubicaciones P03 (Patio 3).

EJEMPLOS:
  python test/test_jd_patio3.py --check
  python test/test_jd_patio3.py --generate P30 --wait
"""

import argparse
import datetime
import json
import os
import socket
import sys
import time
from urllib.parse import urlparse

# Permitir importar Services/ desde la raíz del repo
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv(override=True)

from Services import JDService, DronService, PatioConfig


# ─────────────────────────────────────────────────────────────
# Utilidades de salida
# ─────────────────────────────────────────────────────────────
OK = "  [OK]  "
FAIL = "  [FAIL]"
WARN = "  [WARN]"
INFO = "  [INFO]"


def titulo(texto):
    print(f"\n{'=' * 62}\n {texto}\n{'=' * 62}")


# ─────────────────────────────────────────────────────────────
# PASO 1: Variables de entorno
# ─────────────────────────────────────────────────────────────
def check_env():
    titulo("PASO 1 · Variables de entorno de JD")
    requeridas = [
        "JD_AUTHORIZATION",
        "JD_URL_GENERACION_CONTEO",
        "JD_URL_RETORNO_CONTEO",
        "JD_URL_REPORTE_CONTEO",
        "JD_REMOTE_FOLDER",
        "JD_REMOTE_FOLDER_USERNAME",
        "JD_REMOTE_FOLDER_PASSWORD",
        "JD_DRON_FILE",
    ]
    faltantes = []
    for var in requeridas:
        valor = os.getenv(var)
        if valor is None or str(valor).strip() == "":
            print(f"{FAIL} {var} no configurada")
            faltantes.append(var)
        else:
            # No imprimir credenciales
            if "PASSWORD" in var or "AUTHORIZATION" in var:
                print(f"{OK} {var} = ****")
            else:
                print(f"{OK} {var} = {valor}")

    # Variables del ambiente QAS (usadas por Patio 3)
    print(f"\n{INFO} Ambiente JD por patio:")
    for patio in sorted(PatioConfig.PATIOS):
        amb = PatioConfig.ambiente_jd(patio) or "base"
        url = PatioConfig.env_jd(patio, "JD_URL_GENERACION_CONTEO")
        carpeta = PatioConfig.carpeta_jd(patio)
        print(f"         Patio {patio} -> ambiente={amb}")
        print(f"                    url={url}")
        print(f"                    carpeta={carpeta}")
        if not url:
            print(f"{FAIL} Patio {patio} sin URL de generación de conteo")
            faltantes.append(f"JD_URL_GENERACION_CONTEO[{patio}]")

    return len(faltantes) == 0


# ─────────────────────────────────────────────────────────────
# PASO 2: Conectividad TCP al servidor JD
# ─────────────────────────────────────────────────────────────
def check_tcp():
    titulo("PASO 2 · Conectividad TCP al servidor JD")
    ok = True
    for patio in sorted(PatioConfig.PATIOS):
        url = PatioConfig.env_jd(patio, "JD_URL_GENERACION_CONTEO") or ""
        parsed = urlparse(url)
        host = parsed.hostname
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        amb = PatioConfig.ambiente_jd(patio) or "base"

        if not host:
            print(f"{FAIL} Patio {patio} ({amb}): no se pudo extraer host de '{url}'")
            ok = False
            continue

        print(f"{INFO} Patio {patio} ({amb}): probando {host}:{port} (timeout 5s)...")
        try:
            with socket.create_connection((host, port), timeout=5):
                print(f"{OK} Patio {patio}: conexión TCP establecida con {host}:{port}")
        except socket.timeout:
            print(f"{FAIL} Patio {patio}: timeout conectando a {host}:{port}")
            ok = False
        except OSError as e:
            print(f"{FAIL} Patio {patio}: error conectando a {host}:{port} -> {e}")
            ok = False
    return ok


# ─────────────────────────────────────────────────────────────
# PASO 3: Carpeta compartida de JD
# ─────────────────────────────────────────────────────────────
def check_share(patio=3):
    titulo(f"PASO 3 · Carpeta compartida de JD (Patio {patio})")
    folder = PatioConfig.carpeta_jd(patio)
    archivo = os.getenv("JD_DRON_FILE", "jsonout.txt")
    ruta = os.path.join(folder, archivo)
    amb = PatioConfig.ambiente_jd(patio) or "base"

    print(f"{INFO} Ambiente: {amb}")
    print(f"{INFO} Carpeta: {folder}")
    print(f"{INFO} Archivo: {archivo}")

    if not os.path.exists(folder):
        print(f"{WARN} Carpeta no accesible aún. Intentando conectar...")
        try:
            DronService.connect_to_share_folder(
                folder,
                os.getenv("JD_REMOTE_FOLDER_USERNAME"),
                os.getenv("JD_REMOTE_FOLDER_PASSWORD"),
            )
        except Exception as e:
            print(f"{FAIL} Error conectando a la carpeta: {e}")
            return False

    if not os.path.exists(folder):
        print(f"{FAIL} Carpeta sigue inaccesible: {folder}")
        return False

    print(f"{OK} Carpeta accesible")

    if os.path.exists(ruta):
        mtime = datetime.datetime.fromtimestamp(os.path.getmtime(ruta))
        size = os.path.getsize(ruta)
        print(f"{OK} {archivo} existe (modificado {mtime:%Y-%m-%d %H:%M:%S}, {size} bytes)")
        try:
            with open(ruta, "r", encoding="utf-8", errors="replace") as f:
                data = json.load(f)
            inventario = data.get("Inventario") or []
            print(f"{INFO} Registros en jsonout.txt: {len(inventario)}")
            if inventario:
                ubicaciones = sorted({
                    str(item.get("Ubicacion", "")).strip()
                    for item in inventario
                    if item.get("Ubicacion")
                })
                print(f"{INFO} Ubicaciones presentes: {ubicaciones[:10]}")
                patios = {}
                for u in ubicaciones:
                    p = PatioConfig.patio_desde_ubicacion_fisica(u)
                    patios[p] = patios.get(p, 0) + 1
                print(f"{INFO} Distribución por patio: {patios}")
        except Exception as e:
            print(f"{WARN} No se pudo leer {archivo}: {e}")
    else:
        print(f"{WARN} {archivo} no existe todavía (normal si no hay conteo activo)")

    return True


# ─────────────────────────────────────────────────────────────
# PASO 4: Generar conteo real (EFECTO SECUNDARIO)
# ─────────────────────────────────────────────────────────────
def generate_count(ubicacion):
    titulo(f"PASO 4 · Generar conteo en JD para Ubicacion='{ubicacion}'")
    patio = PatioConfig.patio_desde_codigo_conteo(ubicacion)
    if patio is None:
        print(f"{FAIL} '{ubicacion}' no es un código de conteo válido.")
        print(f"{INFO} Válidos: {PatioConfig.TODAS_LAS_ZONAS}")
        return False

    print(f"{INFO} Patio detectado: {patio} ({PatioConfig.nombre_patio(patio)})")
    print(f"{INFO} Ambiente JD: {PatioConfig.ambiente_jd(patio) or 'base'}")
    print(f"{INFO} URL: {PatioConfig.env_jd(patio, 'JD_URL_GENERACION_CONTEO')}")
    print(f"{INFO} Sucursal: SGMINA")
    print(f"{WARN} Esta llamada CREA un conteo real en JD Edwards.")

    inicio = time.time()
    resultado = JDService.Generar_Conteo("SGMINA", ubicacion, patio)

    if resultado == "OK":
        print(f"{OK} JD aceptó el conteo para '{ubicacion}' (Patio {patio})")
        return True

    print(f"{FAIL} JD NO aceptó el conteo para '{ubicacion}'")
    return False


# ─────────────────────────────────────────────────────────────
# PASO 5: Esperar jsonout.txt y validar contenido
# ─────────────────────────────────────────────────────────────
def wait_for_file(inicio, patio=3, timeout=90):
    titulo(f"PASO 5 · Esperando jsonout.txt (máx {timeout}s) · Patio {patio}")
    folder = PatioConfig.carpeta_jd(patio)
    archivo = os.getenv("JD_DRON_FILE", "jsonout.txt")
    ruta = os.path.join(folder, archivo)
    print(f"{INFO} Ruta: {ruta}")

    esperado = 0
    while esperado < timeout:
        if os.path.exists(ruta):
            mtime = os.path.getmtime(ruta)
            if mtime > inicio:
                print(f"{OK} jsonout.txt generado tras {esperado}s")
                try:
                    with open(ruta, "r", encoding="utf-8", errors="replace") as f:
                        data = json.load(f)
                    inventario = data.get("Inventario") or []
                    print(f"{INFO} Registros: {len(inventario)}")
                    if inventario:
                        muestra = inventario[0]
                        print(f"{INFO} Primer registro:")
                        for k in ("NumeroConteo", "Bodega", "Ubicacion", "TransactionId"):
                            print(f"         {k}: {muestra.get(k)!r}")

                        ubicaciones = sorted({
                            str(i.get("Ubicacion", "")).strip()
                            for i in inventario if i.get("Ubicacion")
                        })
                        print(f"{INFO} Ubicaciones distintas: {len(ubicaciones)}")
                        print(f"         {ubicaciones[:8]}")

                        patios = {}
                        for u in ubicaciones:
                            p = PatioConfig.patio_desde_ubicacion_fisica(u)
                            patios[p] = patios.get(p, 0) + 1
                        print(f"{INFO} Distribución por patio: {patios}")

                        if 3 in patios:
                            print(f"{OK} ✓ Se detectaron ubicaciones de Patio 3 (P03...)")
                        else:
                            print(f"{WARN} No se detectaron ubicaciones P03 en el archivo")
                except Exception as e:
                    print(f"{WARN} No se pudo parsear jsonout.txt: {e}")
                return True
        time.sleep(5)
        esperado += 5
        print(f"{INFO} ... {esperado}s")

    print(f"{FAIL} jsonout.txt no se generó en {timeout}s")
    return False


# ─────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Prueba de integración JD para Patio 3")
    parser.add_argument("--check", action="store_true", help="Solo verificaciones sin efectos secundarios")
    parser.add_argument("--generate", metavar="UBICACION", help="Genera un conteo real (ej. P30, P3T)")
    parser.add_argument("--wait", action="store_true", help="Espera jsonout.txt tras --generate")
    args = parser.parse_args()

    print(f"\n{'#' * 62}")
    print(f"# Prueba JD · Patio 3 · {datetime.datetime.now():%Y-%m-%d %H:%M:%S}")
    print(f"{'#' * 62}")

    env_ok = check_env()
    tcp_ok = check_tcp()
    share_ok = check_share(3)

    if not (env_ok and tcp_ok and share_ok):
        titulo("RESULTADO")
        print(f"{FAIL} Verificaciones previas fallaron. No se intentará generar conteo.")
        return 1

    if args.generate:
        inicio = time.time()
        if not generate_count(args.generate):
            titulo("RESULTADO")
            print(f"{FAIL} JD rechazó el conteo para '{args.generate}'")
            return 1
        if args.wait:
            patio_gen = PatioConfig.patio_desde_codigo_conteo(args.generate) or 3
            wait_for_file(inicio, patio_gen)
    else:
        titulo("RESULTADO")
        print(f"{OK} Verificaciones completadas sin efectos secundarios.")
        print(f"{INFO} Para probar la generación real de un conteo de Patio 3:")
        print(f"         python test/test_jd_patio3.py --generate P30 --wait")

    return 0


if __name__ == "__main__":
    sys.exit(main())
