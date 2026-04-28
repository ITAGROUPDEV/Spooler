#!/usr/bin/env python3
"""
Módulo de utilidades: funciones de logging, formateo y otras utilidades.
"""
import os
import time
import string


# Variable global para el path del log
GLOBAL_LOG_PATH = None

PRINTABLE_SET = set(string.ascii_letters + string.digits + string.punctuation + " \t\r\náéíóúÁÉÍÓÚñÑ°€£$¢‰")


def set_global_log_path(log_path: str):
    """Establece el path global del log para que todas las funciones lo usen."""
    global GLOBAL_LOG_PATH
    GLOBAL_LOG_PATH = log_path


def log(msg: str, log_path: str | None = None):
    """
    Función de logging que guarda tanto en consola como en archivo.
    Si no se especifica log_path, usa el global.
    """
    global GLOBAL_LOG_PATH
    
    # Usar el log_path global si no se especifica uno
    if log_path is None:
        log_path = GLOBAL_LOG_PATH
    
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    print(line, flush=True)
    
    if log_path:
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
        except Exception:
            pass


def format_currency(amount: int) -> str:
    """
    Formatea un monto como moneda chilena.
    """
    try:
        print(f"DEBUG format_currency: Recibido amount={amount}, tipo={type(amount)}")
        formatted = f"{amount:,}".replace(",", ".")
        print(f"DEBUG format_currency: Resultado={formatted}")
        return formatted
    except Exception as e:
        print(f"DEBUG format_currency: Error formateando {amount}: {e}")
        return str(amount)


def format_giro(giro: str, max_width: int = 48, max_lines: int = 2) -> list[str]:
    """
    Formatea el giro comercial dividiéndolo en líneas de máximo max_width caracteres.
    Optimizado para papel de 80mm (48 caracteres con fuente A, 64 con fuente B).
    Retorna máximo max_lines líneas formateadas.
    Permite cortar palabras para aprovechar todo el espacio disponible.
    """
    if len(giro) <= max_width:
        return [giro]
    
    # Si el giro es muy largo, cortarlo directamente por caracteres para aprovechar todo el espacio
    lineas = []
    for i in range(max_lines):
        start = i * max_width
        end = start + max_width
        if start < len(giro):
            lineas.append(giro[start:end])
    
    return lineas


def count_printables(buf: bytes) -> int:
    txt = buf.decode("latin-1", errors="ignore")
    return sum(1 for ch in txt if ch in PRINTABLE_SET)


def is_trivial_job(total_bytes: int, buf: bytes, min_bytes: int, min_printables: int) -> tuple[bool, str]:
    """
    Regla simple para descartar 'ruido':
    - 0 bytes  -> trivial
    - < min_bytes -> trivial (típicos ESC @, ESC !, etc.)
    - muy pocos caracteres imprimibles -> trivial
    """
    if total_bytes == 0:
        return True, "EMPTY(0 bytes)"
    if total_bytes < min_bytes:
        return True, f"SMALL({total_bytes} < {min_bytes})"
    # chequeo imprimibles (protege contra jobs de solo comandos ESC)
    pr = count_printables(buf)
    if pr < min_printables:
        return True, f"LOW_PRINTABLES({pr} < {min_printables})"
    return False, ""
