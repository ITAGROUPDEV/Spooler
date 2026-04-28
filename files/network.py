#!/usr/bin/env python3
"""
Módulo de red: servidor socket y manejo de conexiones.
"""
import socket
import threading
import os
import time
import hashlib
from .utils import log, is_trivial_job
from .extraction import classify, extract_sale_details, extract_date_time, extract_boleta_number
from .printer import create_printer, print_sale_ticket, print_sale_ticket_58mm
from . import config
from .ted import generate_sale_txt_content


def handle_conn(conn: socket.socket, addr, outdir: str, idle_timeout: float, log_path: str | None,
                min_bytes: int, min_printables: int, printer_type: str, printer_ip: str, 
                printer_vid: str, printer_pid: str, force_release_usb: bool, debug_usb: bool, serial_dev: str, serial_baud: int):
    conn.settimeout(idle_timeout)

    ts = time.strftime("%Y%m%d-%H%M%S")
    tmp_path = os.path.join("/storage/emulated/0/spool/", f"{ts}-{threading.get_ident()}.tmp")
    hasher = hashlib.sha1()
    total = 0
    
    # DEBUG: Información de la conexión
    log(f"DEBUG SOCKET: Nueva conexión desde {addr[0]}:{addr[1]}", log_path)
    log(f"DEBUG SOCKET: Archivo temporal: {tmp_path}", log_path)

    try:
        os.makedirs(outdir, exist_ok=True)
        os.makedirs("/storage/emulated/0/spool/", exist_ok=True)
        with open(tmp_path, "wb") as f:
            while True:
                try:
                    chunk = conn.recv(4096)
                except socket.timeout:
                    break
                if not chunk:
                    break
                
                # DEBUG: Mostrar las líneas recibidas en consola
                try:
                    chunk_text = chunk.decode("latin-1", errors="ignore")
                    lines = chunk_text.split('\n')
                    for line in lines:
                        if line.strip():  # Solo mostrar líneas no vacías
                            log(f"DEBUG SOCKET: Recibido: '{line.strip()}'", log_path)
                except Exception as e:
                    log(f"DEBUG SOCKET: Error decodificando chunk: {e}", log_path)
                
                f.write(chunk)
                hasher.update(chunk)
                total += len(chunk)

        buf = b""
        if total > 0:
            with open(tmp_path, "rb") as f:
                buf = f.read()
            
            # DEBUG: Resumen de datos recibidos
            log(f"DEBUG SOCKET: Total de bytes recibidos: {total}", log_path)
            log(f"DEBUG SOCKET: Hash SHA1: {hasher.hexdigest()}", log_path)
            log(f"DEBUG SOCKET: Primeros 200 caracteres: {buf[:200].decode('latin-1', errors='ignore')}", log_path)

        # Clasificar ANTES de aplicar el filtro de trivialidad, para no descartar ventas/copias pequeñas
        kind = classify(buf)

        trivial, reason = is_trivial_job(total, buf, min_bytes, min_printables)
        # Solo descartar si es trivial y además no es un tipo reconocido (OTRO)
        if trivial and kind == "OTRO":
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            log(f"CONN {addr[0]}:{addr[1]} | TRIVIAL -> discarded ({reason})", log_path)
            return

        # Función auxiliar para imprimir directo con escpos.printer
        def forward_to_printer(buf: bytes, kind: str):
            try:
                # Crear nueva conexión de impresora para cada ticket
                printer = create_printer(printer_type, printer_ip, printer_vid, printer_pid, force_release_usb, debug_usb, serial_dev, serial_baud)
                if printer is None:
                    log(f"ERROR: No se pudo crear impresora {printer_type}", log_path)
                    return False
                
                success = False
                # Decidir qué función usar según el tipo y ancho de papel
                if kind == "VENTA" and config.PAPER_WIDTH == 58:
                    # Lógica específica para 58mm (requiere extracción previa de algunos datos)
                    try:
                        rut_cliente = config.RUT_CLIENTE
                        if config.FOLIO_ACTUAL is not None:
                            numero_boleta = str(config.FOLIO_ACTUAL)
                            log(f"🎫 IMPRESION 58mm: Usando folio {numero_boleta} del contador", log_path)
                        else:
                            numero_boleta = extract_boleta_number(buf)
                            log(f"🎫 IMPRESION 58mm: Usando folio extraído: {numero_boleta}", log_path)
                        
                        fecha_valor, hora_valor = extract_date_time(buf)
                        
                        success = print_sale_ticket_58mm(printer, buf, numero_boleta, fecha_valor, hora_valor, rut_cliente, log_path, printer_type)
                    except Exception as e58:
                        log(f"ERROR preparando impresión 58mm: {e58}", log_path)
                        success = False
                else:
                    # Lógica estándar (80mm o otros tipos de documentos)
                    # print_sale_ticket ahora maneja solo 80mm para VENTAS, y genérico para otros
                    success = print_sale_ticket(printer, buf, kind, printer_type, log_path)
                
                # Cerrar la conexión de la impresora explícitamente
                if hasattr(printer, 'close'):
                    printer.close()
                    
                if success:
                    log(f"PRINTED {len(buf)} bytes -> TYPE={kind}", log_path)
                else:
                    log(f"ERROR printing {len(buf)} bytes -> TYPE={kind}", log_path)
                    
                return success

            except Exception as e:
                log(f"ERROR forwarding to printer: {e}", log_path)
                return False

        if kind in ("REPORTE_Z", "REPORTE_X", "VENTA", "COPIA_VENTA"):
            forward_to_printer(buf, kind)
            
            # Guardar archivo según el tipo
            if os.path.exists(tmp_path):
                if kind == "VENTA":
                    # Para ventas originales, guardar archivo .txt con datos estructurados
                    try:
                        # Extraer datos de la venta para el archivo .txt
                        sale_details = extract_sale_details(buf)
                        fecha_valor, hora_valor = extract_date_time(buf)
                        
                        # Usar el folio actual del contador
                        if config.FOLIO_ACTUAL is not None:
                            numero_boleta = str(config.FOLIO_ACTUAL)
                        else:
                            numero_boleta = extract_boleta_number(buf)
                        
                        # Generar contenido del archivo .txt
                        txt_content = generate_sale_txt_content(
                            folio=numero_boleta,
                            fecha=fecha_valor,
                            hora=hora_valor,
                            sale_details=sale_details
                        )
                        
                        # Crear nombres de archivo
                        file_hash = hasher.hexdigest()[:8]
                        txt_filename = f"venta_{numero_boleta}_{ts}-{file_hash}.txt"
                        txt_path = os.path.join(outdir, txt_filename)
                        bin_filename = f"venta_{numero_boleta}_{ts}-{file_hash}.bin"
                        bin_path = os.path.join(outdir, bin_filename)
                        
                        # Guardar archivo .txt
                        with open(txt_path, "w", encoding="utf-8") as f:
                            f.write(txt_content)
                        log(f"SAVED TXT {len(txt_content)} chars -> {txt_filename} | TYPE={kind}", log_path)
                        
                        # Guardar SIEMPRE el .bin original además del .txt (desde el buffer en memoria)
                        with open(bin_path, "wb") as fb:
                            fb.write(buf)
                        log(f"SAVED BIN {len(buf)} bytes -> {bin_filename} | TYPE={kind}", log_path)
                        
                        # Eliminar el archivo temporal
                        if os.path.exists(tmp_path):
                            os.remove(tmp_path)
                        
                    except Exception as e:
                        log(f"ERROR guardando archivos de VENTA: {e}", log_path)
                        # Fallback: intentar al menos guardar el .bin desde el temporal
                        try:
                            file_hash = hasher.hexdigest()[:8]
                            bin_filename = f"{ts}-{file_hash}.bin"
                            bin_path = os.path.join(outdir, bin_filename)
                            if os.path.exists(tmp_path):
                                os.rename(tmp_path, bin_path)
                                log(f"FALLBACK: SAVED {total} bytes -> {bin_filename} | TYPE={kind}", log_path)
                            else:
                                # Si no existe el temporal, guardar desde el buffer
                                with open(bin_path, "wb") as fb:
                                    fb.write(buf)
                                log(f"FALLBACK: SAVED {len(buf)} bytes from buffer -> {bin_filename} | TYPE={kind}", log_path)
                        except Exception as e2:
                            log(f"FALLBACK ERROR guardando BIN: {e2}", log_path)
                else:
                    # Para reportes y copias, guardar archivo .bin como antes
                    file_hash = hasher.hexdigest()[:8]
                    bin_filename = f"{ts}-{file_hash}.bin"
                    bin_path = os.path.join(outdir, bin_filename)
                    
                    # Renombrar el archivo temporal a .bin
                    os.rename(tmp_path, bin_path)
                    log(f"SAVED {total} bytes -> {bin_filename} | TYPE={kind}", log_path)
        else:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            log(f"DISCARDED {total} bytes | TYPE={kind}", log_path)

    except Exception as e:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        log(f"ERROR {addr[0]}:{addr[1]} | {e}", log_path)
    finally:
        try:
            conn.close()
        except Exception:
            pass


def serve(host: str, port: int, outdir: str, idle_timeout: float, log_path: str | None,
          min_bytes: int, min_printables: int, printer_type: str, printer_ip: str, 
          printer_vid: str, printer_pid: str, force_release_usb: bool, debug_usb: bool, serial_dev: str, serial_baud: int):
    os.makedirs(outdir, exist_ok=True)
    os.makedirs("/storage/emulated/0/spool/logs", exist_ok=True)
    os.makedirs("/storage/emulated/0/spool/", exist_ok=True)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((host, port))
    s.listen(10)
    log(f"Listening on {host}:{port} -> {outdir} (idle_timeout={idle_timeout}s, min_bytes={min_bytes}, min_printables={min_printables}, printer_type={printer_type})", log_path)
    try:
        while True:
            conn, addr = s.accept()
            log(f"ACCEPT {addr[0]}:{addr[1]}", log_path)
            threading.Thread(
                target=handle_conn,
                args=(conn, addr, outdir, idle_timeout, log_path, min_bytes, min_printables, 
                      printer_type, printer_ip, printer_vid, printer_pid, force_release_usb, debug_usb, serial_dev, serial_baud),
                daemon=True
            ).start()
    except KeyboardInterrupt:
        log("Shutting down...", log_path)
    finally:
        s.close()
