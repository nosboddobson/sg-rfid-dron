"""
PatioConfig.py
--------------
Configuración centralizada de los patios administrados por el dron.

Cada patio define:
  - prefijo_fisico : prefijo de las ubicaciones físicas en Elementos_JDE.Ubicacion
                     (ej. 'P02' para Patio 2, 'P03' para Patio 3)
  - zonas          : códigos de conteo parcial (columna "D Conteo" en JD)
  - completo       : código de conteo completo del patio
  - nombre         : etiqueta para la UI
  - layout         : imagen del plano usada en la web
  - ambiente_jd    : sufijo de las variables de entorno de JD a usar.
                     None = variables base (JD_URL_*, JD_REMOTE_FOLDER).
                     'QAS' = variables con sufijo _QAS (JD_URL_*_QAS, JD_REMOTE_FOLDER_QAS).
"""

PATIOS = {
    2: {
        "nombre": "Patio 2",
        "prefijo_fisico": "P02",
        "zonas": ["PF1", "PF2", "PF3", "PF4", "PF5"],
        "completo": "PT",
        "layout": "PM2_3d_20250226.jpg",
        "video_habilitado": True,
        "ambiente_jd": None,   # ambiente base (variables sin sufijo)
    },
    3: {
        "nombre": "Patio 3",
        "prefijo_fisico": "P03",
        "zonas": ["P30", "P31", "P32", "P33", "P34", "P35"],
        "completo": "P3T",
        "layout": "Bodega planta Patio 3.png",
        "video_habilitado": False,
        "ambiente_jd": "QAS",  # Patio 3 opera por ahora contra JD QAS
    },
}

# Códigos de conteo (parcial + completo) de todos los patios
TODAS_LAS_ZONAS = []
for _p in PATIOS.values():
    TODAS_LAS_ZONAS.extend(_p["zonas"])
    TODAS_LAS_ZONAS.append(_p["completo"])


def patio_desde_ubicacion_fisica(ubicacion):
    """
    Deduce el número de patio a partir de una ubicación física
    (ej. 'P02002003' -> 2, 'P03001001' -> 3).

    Returns:
        int | None
    """
    if not ubicacion or not isinstance(ubicacion, str):
        return None
    ubicacion = ubicacion.strip().upper()
    for num, cfg in PATIOS.items():
        if ubicacion.startswith(cfg["prefijo_fisico"]):
            return num
    return None


def patio_desde_codigo_conteo(codigo):
    """
    Deduce el número de patio a partir de un código de conteo JD
    (ej. 'PF1'/'PT' -> 2, 'P30'/'P3T' -> 3).

    Returns:
        int | None
    """
    if not codigo or not isinstance(codigo, str):
        return None
    codigo = codigo.strip().upper()
    for num, cfg in PATIOS.items():
        if codigo in cfg["zonas"] or codigo == cfg["completo"]:
            return num
    return None


def zonas_de_patio(patio):
    """Retorna la lista de zonas parciales del patio indicado."""
    cfg = PATIOS.get(patio)
    return list(cfg["zonas"]) if cfg else []


def codigo_completo(patio):
    """Retorna el código de conteo completo del patio indicado."""
    cfg = PATIOS.get(patio)
    return cfg["completo"] if cfg else None


def nombre_patio(patio):
    """Retorna la etiqueta legible del patio ('Patio 2', 'Patio 3')."""
    cfg = PATIOS.get(patio)
    return cfg["nombre"] if cfg else ""


def video_habilitado(patio):
    """Indica si el patio soporta generación de video 3D."""
    cfg = PATIOS.get(patio)
    return bool(cfg and cfg.get("video_habilitado"))


def ambiente_jd(patio):
    """
    Retorna el sufijo de ambiente JD del patio (None = ambiente base, 'QAS' = QAS).
    """
    cfg = PATIOS.get(patio)
    return cfg.get("ambiente_jd") if cfg else None


def env_jd(patio, nombre_base, default=None):
    """
    Resuelve una variable de entorno de JD según el ambiente del patio.

    Si el patio tiene ambiente_jd = 'QAS', busca primero '<nombre_base>_QAS'
    y, si no existe, cae al nombre base. Si el patio no define ambiente,
    usa directamente el nombre base.

    Args:
        patio (int): número de patio (2, 3, ...)
        nombre_base (str): nombre de la variable sin sufijo (ej. 'JD_URL_GENERACION_CONTEO')
        default: valor por defecto si no se encuentra ninguna variable

    Returns:
        str | None
    """
    import os

    sufijo = ambiente_jd(patio)
    if sufijo:
        valor = os.getenv(f"{nombre_base}_{sufijo}")
        if valor is not None and str(valor).strip() != "":
            return str(valor).strip()

    valor = os.getenv(nombre_base)
    if valor is not None and str(valor).strip() != "":
        return str(valor).strip()

    return default


def carpeta_jd(patio):
    """Retorna la carpeta compartida de JD correspondiente al ambiente del patio."""
    return env_jd(patio, "JD_REMOTE_FOLDER")
