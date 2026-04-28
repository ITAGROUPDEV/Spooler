#!/usr/bin/env python3
"""
Módulo principal: punto de entrada del script.
"""
import os
import time
import argparse
from .config import load_config_cliente, load_caf_data, load_or_create_folio_counter
from .network import serve
from .utils import set_global_log_path, log

DEFAULT_OUTDIR = "/storage/emulated/0/spool/ncat"
DEFAULT_LOG = os.path.join("/storage/emulated/0/spool/logs", f"log_{time.strftime('%d_%m_%Y')}.txt")


def main():
    # Cargar la configuración del cliente al inicio del script
    print("Iniciando spooler...")
    if load_config_cliente():
        print("✓ Configuración del cliente cargada exitosamente")
    else:
        print("⚠ Configuración del cliente no pudo ser cargada, usando valores por defecto")
    
    # Cargar datos del CAF y el contador de folios
    print("Iniciando carga de datos del CAF y contador de folios...")
    if load_caf_data():
        print("✓ Datos del CAF cargados exitosamente")
    else:
        print("⚠ No se pudieron cargar los datos del CAF, usando valores por defecto")
    
    if load_or_create_folio_counter():
        print("✓ Contador de folios cargado/creado exitosamente")
    else:
        print("⚠ No se pudo cargar/crear el contador de folios, usando valor por defecto")

    ap = argparse.ArgumentParser(description="Spooler TCP 9100 -> archivos .bin (Android/Termux) con filtro de ruido")
    ap.add_argument("--host", default="127.0.0.1", help="Host de escucha (default 127.0.0.1)")
    ap.add_argument("--port", type=int, default=9100, help="Puerto de escucha (default 9100)")
    ap.add_argument("--dir", default=DEFAULT_OUTDIR, help=f"Directorio de salida (default {DEFAULT_OUTDIR})")
    ap.add_argument("--idle-timeout", type=float, default=2.0, help="Segundos sin recibir datos para cerrar el job (default 2.0)")
    ap.add_argument("--log", default=DEFAULT_LOG, help=f"Ruta del log (default {DEFAULT_LOG})")
    ap.add_argument("--min-bytes", type=int, default=32, help="Descarta jobs con tamaño < min-bytes (default 32)")
    ap.add_argument("--min-printables", type=int, default=6, help="Descarta jobs con < N caracteres imprimibles (default 6)")
    ap.add_argument("--printer-type", choices=["network", "usb", "serial"], default="network", help="Tipo de impresora: network o usb (default network)")
    ap.add_argument("--printer-ip", default="192.168.1.147", help="IP de la impresora de red (default 192.168.1.147)")
    ap.add_argument("--printer-vid", default="0x0483", help="Vendor ID de la impresora USB (default 0x0483)")
    ap.add_argument("--printer-pid", default="0x5743", help="Product ID de la impresora USB (default 0x5743)")
    ap.add_argument("--serial-dev", help="Dispositivo serial ej: /dev/ttyS3")
    ap.add_argument("--serial-baud", type=int, default=115200, help="Baudrate serial (default 115200)")
    ap.add_argument("--force-release-usb", action="store_true", help="Intentar liberar automáticamente el dispositivo USB si está ocupado (requiere root)")
    ap.add_argument("--debug-usb", action="store_true", help="Modo de depuración para problemas USB")
    args = ap.parse_args()

    # Establecer el path global del log para que todas las funciones lo usen
    set_global_log_path(args.log)
    log(f"Iniciando spooler con configuración: host={args.host}, port={args.port}, printer_type={args.printer_type}")

    serve(
        args.host, args.port, args.dir, args.idle_timeout, args.log,
        args.min_bytes, args.min_printables,
        args.printer_type,
        args.printer_ip,
        args.printer_vid, args.printer_pid,
        args.force_release_usb, args.debug_usb,
        args.serial_dev, args.serial_baud
    )


if __name__ == "__main__":
    main()
