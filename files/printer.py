#!/usr/bin/env python3
"""
Módulo de impresora: funciones para manejo de impresoras USB, red y serial.
"""
import os
import time
import subprocess
from escpos.printer import Network, Usb, Serial
from PIL import Image
from .utils import log
from . import config
from .utils import format_currency, format_giro
from .extraction import extract_sale_details, extract_date_time, extract_boleta_number
from .ted import generate_ted_content
from .ted import generate_ted_content


def check_usb_device_available(vid: int, pid: int) -> bool:
    """
    Verifica si el dispositivo USB está disponible antes de intentar conectarlo.
    Retorna True si está disponible, False si no.
    """
    try:
        import usb.core
        import usb.util
        
        # Buscar el dispositivo USB
        device = usb.core.find(idVendor=vid, idProduct=pid)
        if device is None:
            print(f"⚠ Dispositivo USB no encontrado: VID={vid:04x}, PID={pid:04x}")
            return False
        
        # Verificar si el dispositivo está en uso
        try:
            # Intentar obtener el descriptor del dispositivo
            device.get_active_configuration()
            print(f"✅ Dispositivo USB encontrado y disponible: VID={vid:04x}, PID={pid:04x}")
            return True
        except usb.core.USBError as e:
            if "Resource busy" in str(e) or "ERRno 16" in str(e):
                print(f"⚠ Dispositivo USB ocupado por otro proceso: VID={vid:04x}, PID={pid:04x}")
                print(f"💡 Sugerencias para liberar el dispositivo:")
                print(f"   - Ejecuta: lsof /dev/bus/usb/*/* para ver qué proceso lo usa")
                print(f"   - Ejecuta: kill <PID> para terminar el proceso")
                print(f"   - O usa impresora de red: --printer-type network")
                return False
            else:
                print(f"⚠ Error verificando dispositivo USB: {e}")
                return False
                
    except ImportError:
        print("⚠ Módulo 'pyusb' no disponible, saltando verificación USB")
        return True  # Asumir que está disponible si no podemos verificar
    except Exception as e:
        print(f"⚠ Error verificando disponibilidad USB: {e}")
        return True  # Asumir que está disponible si hay error


def force_release_usb_device(vid: int, pid: int) -> bool:
    """
    Intenta liberar el dispositivo USB cerrando procesos que lo estén usando.
    Solo funciona en sistemas con permisos de root.
    """
    try:
        # Verificar si tenemos permisos de root
        if os.geteuid() != 0:
            print("⚠ No se tienen permisos de root para liberar el dispositivo USB")
            return False
        
        print(f"🔧 Intentando liberar dispositivo USB: VID={vid:04x}, PID={pid:04x}")
        
        # Buscar procesos que usen el dispositivo USB
        try:
            result = subprocess.run(['lsof', '/dev/bus/usb/*/*'], 
                                  capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                lines = result.stdout.strip().split('\n')
                for line in lines[1:]:  # Saltar la línea de encabezado
                    if line.strip():
                        parts = line.split()
                        if len(parts) >= 2:
                            command = parts[0]
                            pid_process = parts[1]
                            
                            # Verificar si es un proceso relacionado con impresión
                            if any(keyword in command.lower() for keyword in ['print', 'pos', 'apos', 'escpos']):
                                print(f"🔄 Terminando proceso {command} (PID: {pid_process})")
                                try:
                                    subprocess.run(['kill', '-9', pid_process], timeout=5)
                                    print(f"✅ Proceso {command} terminado")
                                except subprocess.TimeoutExpired:
                                    print(f"⚠ Timeout al terminar proceso {command}")
                                except Exception as e:
                                    print(f"⚠ Error terminando proceso {command}: {e}")
                
                # Esperar un momento para que el sistema libere el dispositivo
                time.sleep(2)
                return True
            else:
                print(f"⚠ No se pudieron obtener procesos USB: {result.stderr}")
                return False
                
        except subprocess.TimeoutExpired:
            print("⚠ Timeout al buscar procesos USB")
            return False
        except Exception as e:
            print(f"⚠ Error liberando dispositivo USB: {e}")
            return False
            
    except Exception as e:
        print(f"⚠ Error en force_release_usb_device: {e}")
        return False


def create_printer(
    printer_type: str,
    printer_ip: str,
    printer_vid: str,
    printer_pid: str,
    force_release_usb: bool = False,
    debug_usb: bool = False,
    serial_dev: str | None = None,
    serial_baud: int = 115200
):
    """
    Crea una instancia de impresora según el tipo especificado.
    Retorna la impresora configurada o None si hay error.
    """
    try:
        if printer_type == "network":
            log(f"🔗 Conectando a impresora de red: {printer_ip}")
            return Network(printer_ip, timeout=10, profile="TM-T88III")  # Reducir timeout
        elif printer_type == "usb":
            # Convertir VID y PID de string hex a int
            vid = int(printer_vid, 16)
            pid = int(printer_pid, 16)
            log(f"🔌 Conectando a impresora USB: VID={printer_vid}, PID={printer_pid}")
            
            if debug_usb:
                print(f"🔍 DEBUG USB: VID={vid:04x}, PID={pid:04x}")
                print(f"🔍 DEBUG USB: Verificando disponibilidad del dispositivo...")
            
            # Verificar disponibilidad del dispositivo USB antes de intentar conectar
            if not check_usb_device_available(vid, pid):
                print(f"❌ Dispositivo USB no disponible")
                
                if debug_usb:
                    print(f"🔍 DEBUG USB: Dispositivo no disponible, verificando procesos...")
                    try:
                        result = subprocess.run(['lsof', '/dev/bus/usb/*/*'], 
                                              capture_output=True, text=True, timeout=10)
                        if result.returncode == 0:
                            print(f"🔍 DEBUG USB: Procesos usando USB:")
                            print(result.stdout)
                        else:
                            print(f"🔍 DEBUG USB: Error ejecutando lsof: {result.stderr}")
                    except Exception as e:
                        print(f"🔍 DEBUG USB: Error en depuración: {e}")
                
                # Intentar liberar el dispositivo automáticamente si está habilitado
                if force_release_usb:
                    print(f"🔧 Intentando liberar el dispositivo USB automáticamente...")
                    if force_release_usb_device(vid, pid):
                        print(f"✅ Dispositivo USB liberado, continuando con la conexión...")
                        # Esperar un momento adicional para que el sistema se estabilice
                        time.sleep(3)
                    else:
                        print(f"❌ No se pudo liberar el dispositivo USB, saltando intentos de conexión")
                        return None
                else:
                    print(f"❌ Dispositivo USB ocupado. Usa --force-release-usb para liberarlo automáticamente")
                    return None
            
            # Intentar conectar directamente a la impresora USB
            try:
                if debug_usb:
                    print(f"🔍 DEBUG USB: Creando instancia Usb({vid:04x}, {pid:04x})...")
                
                printer = Usb(vid, pid, profile="TM-T88III")
                log(f"✅ Impresora USB conectada exitosamente")
                
                if debug_usb:
                    log(f"🔍 DEBUG USB: Impresora creada exitosamente: {type(printer)}")
                
                return printer
            except Exception as usb_error:
                error_msg = str(usb_error)
                log(f"❌ Error conectando a impresora USB: {error_msg}")
                
                if debug_usb:
                    print(f"🔍 DEBUG USB: Error detallado: {type(usb_error).__name__}: {error_msg}")
                    import traceback
                    print(f"🔍 DEBUG USB: Traceback completo:")
                    traceback.print_exc()
                
                print(f"💡 Sugerencias:")
                print(f"   - Verifica que la impresora esté conectada y encendida")
                print(f"   - Cierra otros programas que puedan estar usando la impresora")
                print(f"   - Desconecta y vuelve a conectar el cable USB")
                print(f"   - Verifica que los VID/PID sean correctos: {printer_vid}/{printer_pid}")
                print(f"   - Ejecuta: lsof /dev/bus/usb/*/* para ver qué proceso usa el dispositivo")
                print(f"   - Usa --force-release-usb para liberar el dispositivo automáticamente")
                print(f"   - Usa --debug-usb para más información de depuración")
                
                return None
        elif printer_type == "serial":
            if not serial_dev:
                print("❌ Impresora SERIAL seleccionada pero --serial-dev no fue especificado")
                return None

            log(f"🔌 Conectando a impresora SERIAL: {serial_dev} @ {serial_baud}")

            try:
                return Serial(
                    devfile=serial_dev,
                    baudrate=serial_baud,
                    bytesize=8,
                    parity='N',
                    stopbits=1,
                    timeout=1,
                    profile="TM-T88III"
                )
            except Exception as e:
                print(f"❌ Error conectando impresora SERIAL: {e}")
                return None

        else:
            print(f"❌ Tipo de impresora no válido: {printer_type}")
            return None
    except Exception as e:
        print(f"❌ Error general creando impresora {printer_type}: {e}")
        return None


def print_sale_ticket(printer, buf: bytes, kind: str, printer_type: str, log_path: str | None):
    """
    Imprime un ticket de venta con formato personalizado.
    """
    try:
        if kind == "VENTA":
            # Formato especial solo para tickets de venta original
            rut_cliente = config.RUT_CLIENTE
            
            # Usar el folio actual del contador en lugar del número de boleta extraído
            if config.FOLIO_ACTUAL is not None:
                numero_boleta = str(config.FOLIO_ACTUAL)
                print(f"🎫 IMPRESION: Usando folio {numero_boleta} del contador")
            else:
                numero_boleta = extract_boleta_number(buf)  # Fallback al método original
                print(f"🎫 IMPRESION: Usando folio extraído del ticket: {numero_boleta}")
            
            fecha_valor, hora_valor = extract_date_time(buf)
            
            # Log del folio usado
            log(f"Using folio number: {numero_boleta} (from counter: {config.FOLIO_ACTUAL})", log_path)
            log(f"Extracted date: {fecha_valor}, time: {hora_valor} from content", log_path)

            printer._raw(b'\x1B\x40')
            printer.set(align='center', bold=True, width=1, height=1, font='a')

            # Configuración para 80mm (aprox 48 caracteres en Font A)
            rect_width = 40 # Ancho interno del recuadro
            separator_len = 48
            giro_width = 54
            box_top = "┌" + ("─" * rect_width) + "┐\n"
            box_mid = "│" + (" " * rect_width) + "│\n"
            box_bot = "└" + ("─" * rect_width) + "┘\n"

            # Crear líneas centradas perfectamente
            rut_text = f"R.U.T.: {rut_cliente}"
            boleta_text = "BOLETA ELECTRONICA"
            numero_text = f"N° {numero_boleta}"
            
            # Centrar cada línea en el rectángulo
            linea1 = f"│{rut_text:^{rect_width}}│\n"
            linea2 = f"│{boleta_text:^{rect_width}}│\n"
            linea3 = f"│{numero_text:^{rect_width}}│\n"

            printer._raw(b'\x1B\x33\x10')
            printer.text(box_top)
            printer.text(box_mid)
            printer.text(linea1)
            printer.text(linea2)
            printer.text(linea3)
            printer.text(box_mid)
            printer.text(box_bot)
            printer._raw(b'\x1B\x32')

            printer.set(bold=False, width=2, height=1, font='b')
            printer.text("S.I.I. PROVIDENCIA\n")

            # Logo (optimizado para velocidad y seguridad)
            # Buscando logo.png en la raíz del proyecto (un nivel arriba de este archivo)
            base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            logo_path = os.path.join(base_dir, "logo.png")
            try:
                if os.path.exists(logo_path):
                    img = Image.open(logo_path)
                    # Redimensionar para 80mm
                    target_size = (150, 150)
                    img = img.resize(target_size, Image.Resampling.NEAREST)
                    
                    printer.text("\n")
                    # Intentar imprimir imagen
                    if hasattr(printer, 'image'):
                        try:
                            printer.image(img)
                        except Exception as img_err:
                            log(f"Error específico imprimiendo imagen: {img_err}", log_path)
                    printer.text("\n")
                else:
                    pass
            except Exception as e:
                # Error al cargar o imprimir el logo
                # IMPORTANTE: No imprimir error en papel, solo log
                log(f"Advertencia: No se pudo cargar el logo: {e}", log_path)

            printer.set(align='center', bold=True, width=1, height=1, font='a')
            razon_social = config.RAZON_SOCIAL if config.RAZON_SOCIAL else "EMPRESA"
            printer.text(f"{razon_social}\n\n")

            # Giro comercial con mejor alineación
            printer.set(align='left', bold=True, font='a')
            printer.text("Giro:  ")
            printer.set(bold=False, font='b')
            
            # Formatear el giro si es muy largo (máximo 2 líneas)
            giro = config.GIRO_CLIENTE if config.GIRO_CLIENTE else "GIRO COMERCIAL"
            lineas_giro = format_giro(giro, max_width=giro_width, max_lines=2)
            for i, linea in enumerate(lineas_giro):
                if i == 0:
                    printer.text(f"{linea}")
                else:
                    printer.text("         ")  # 9 espacios para alinear
                    printer.text(f"{linea}")
            
            printer.text("\n")
            
            # Dirección y comuna juntas con mejor alineación
            printer.set(align='left', bold=True, font='a')
            printer.text("Dir:   ")
            printer.set(bold=False, font='b')
            direccion = config.DIRECCION_CLIENTE if config.DIRECCION_CLIENTE else ""
            comuna = config.COMUNA_CLIENTE if config.COMUNA_CLIENTE else ""
            if direccion or comuna:
                printer.text(f"{direccion}, {comuna}\n")
            else:
                printer.text("DIRECCION\n")

            printer.set(align='left', bold=True, font='a')
            printer.text("─"*separator_len + "\n")
            
            fecha_label = "Fecha: "
            hora_label = "Hora: "
            espacios_intermedios = " " * 20

            printer.set(bold=True, font='a')
            printer.text(fecha_label)
            printer.set(bold=False, font='a')
            printer.text(fecha_valor)
            printer.text(espacios_intermedios)
            printer.set(bold=True, font='a')
            printer.text(hora_label)
            printer.set(bold=False, font='a')
            printer.text(hora_valor + "\n")

            printer.set(bold=True, font='a')
            printer.text("─"*separator_len + "\n")

            # Contenido del ticket - Formato personalizado
            try:
                sale_details = extract_sale_details(buf)
                
                # Generar TED y PDF417 ANTES de imprimir
                ted_content = None
                pdf417_image = None
                
                # Extraer el primer ítem de la venta para el TED
                primer_item = "VENTA DE PRODUCTOS"  # Valor por defecto
                if sale_details['productos']:
                    primer_producto = sale_details['productos'][0]
                    primer_item = primer_producto['descripcion'][:30]  # Limitar a 30 caracteres
                
                try:
                    # Generar el TED y PDF417
                    ted_content, pdf417_image = generate_ted_content(
                        folio=numero_boleta,
                        fecha_emision=fecha_valor,
                        hora_emision=hora_valor,
                        monto_total=sale_details['total'],
                        primer_item=primer_item
                    )
                    
                    if ted_content:
                        log(f"TED generado para folio {numero_boleta}", log_path)
                    else:
                        log(f"Error al generar TED para folio {numero_boleta}", log_path)
                        
                except Exception as e:
                    log(f"Error en generación de TED: {e}", log_path)
                
                # Imprimir productos con formato tabular
                printer.set(align='left', bold=False, font='a')
                if sale_details['productos']:
                    printer.set(align='left', bold=True, font='a')
                    printer.text(f"{'Producto':<24} {'Cant':>4} {'Precio':>8} {'Total':>9}\n")
                    printer.text("\n")

                    printer.set(align='left', bold=False, font='a')
                    
                    for producto in sale_details['productos']:
                        # Descripción del producto (limitada a 24 caracteres)
                        desc_line = producto['descripcion']
                        if len(desc_line) > 24:
                            desc_line = desc_line[:21] + "..."
                        
                        # Formatear cantidades y precios
                        cantidad_str = str(producto['cantidad'])
                        precio_str = format_currency(producto['precio'])
                        monto_base = int(producto.get('cantidad', 1)) * int(producto.get('precio', 0))
                        monto_str = format_currency(monto_base)
                        
                        # Imprimir línea del producto
                        printer.text(f"{desc_line:<24} {cantidad_str:>4} {precio_str:>8} {monto_str:>9}\n")

                        # Imprimir ajustes (descuentos/recargos) si existen
                        try:
                            ajustes = producto.get('ajustes', [])
                            for aj in ajustes:
                                porcentaje = aj.get('porcentaje')
                                valor = int(aj.get('valor', 0))
                                base_tag = f"%{porcentaje}" if porcentaje is not None else ("(+)" if valor > 0 else "(-)")
                                tipo_tag = "RECRG" if valor > 0 else "DESC"
                                etiqueta = f"{tipo_tag} {base_tag}"
                                signo = "+" if valor > 0 else "-"
                                valor_abs_str = format_currency(abs(valor))
                                total_col = f"{signo}{valor_abs_str}"
                                printer.text(f"{etiqueta:<24} {'':>4} {'':>8} {total_col:>9}\n")
                        except Exception as e:
                            log(f"DEBUG: Error imprimiendo ajustes: {e}")
                else:
                    printer.set(align='left', bold=False, font='a')
                    printer.text("No se pudieron extraer productos del ticket\n")
                
                printer.text("\n")
                
                # Línea separadora
                printer.set(align='left', bold=False, font='a')
                printer.text("─" * separator_len + "\n")
                
                # Totales con formato profesional
                printer.set(align='right', bold=False, font='a')
                
                # Subtotal (Total - IVA)
                total = sale_details.get('total', 0)
                iva = sale_details.get('iva', 0)
                subtotal = total - iva
                
                if subtotal > 0:
                    subtotal_formatted = format_currency(subtotal)
                    printer.text(f"Subtotal: ")
                    printer.text(f"{subtotal_formatted:>10}\n")
                
                # IVA (extraído directamente del ticket)
                if iva > 0:
                    iva_formatted = format_currency(iva)
                    printer.text(f"IVA (19%): ")
                    printer.text(f"{iva_formatted:>10}\n")
                
                # Total
                total_formatted = format_currency(total)
                printer.set(bold=True, font='a')
                printer.text(f"TOTAL: ")
                printer.text(f"{total_formatted:>10}\n")
                
                # Métodos de pago
                # Efectivo
                if sale_details['efectivo'] > 0:
                    efectivo_formatted = format_currency(sale_details['efectivo'])
                    printer.set(bold=False)
                    printer.text(f"Efectivo: ")
                    printer.text(f"{efectivo_formatted:>10}\n")
                    # Intentar abrir la gaveta si hay pago en efectivo
                    try:
                        if hasattr(printer, 'cashdraw'):
                            printer.cashdraw(2)
                        else:
                            printer._raw(b"\x1bp\x00\x32\xfa")
                        log(f"Gaveta abierta por pago en efectivo", log_path)
                    except Exception as e:
                        log(f"No se pudo abrir gaveta: {e}", log_path)
                
                # Débito
                if sale_details['debito'] > 0:
                    debito_formatted = format_currency(sale_details['debito'])
                    printer.text(f"Débito: ")
                    printer.text(f"{debito_formatted:>10}\n")
                
                # Crédito
                if sale_details['credito'] > 0:
                    credito_formatted = format_currency(sale_details['credito'])
                    printer.text(f"Crédito: ")
                    printer.text(f"{credito_formatted:>10}\n")
                
                # Vuelto (Change)
                if sale_details['cambio'] > 0:
                    cambio_formatted = format_currency(sale_details['cambio'])
                    printer.set(bold=True, font='a')
                    printer.text(f"Vuelto: ")
                    printer.text(f"{cambio_formatted:>10}\n")
                
                # Propina
                if sale_details['propina'] > 0:
                    propina_formatted = format_currency(sale_details['propina'])
                    printer.set(bold=True, font='a')
                    printer.text(f"Propina: ")
                    printer.text(f"{propina_formatted:>10}\n")
                
                printer.text("\n")
                
            except Exception as e:
                printer.set(align='left', bold=False, font='a')
                printer.text("[Error al formatear contenido]\n")
                printer.text(f"Error: {str(e)}\n")

            # PDF417 del TED al final (reemplaza el QR)
            if pdf417_image is not None:
                try:
                    printer.set(align='center')
                    printer.image(pdf417_image)
                    printer.text("\n")
                    log(f"PDF417 del TED impreso para folio {numero_boleta}", log_path)
                except Exception as e:
                    printer.set(align='center', bold=False, font='a')
                    printer.text("[No se pudo imprimir PDF417 del TED]\n")
                    log(f"Error imprimiendo PDF417: {e}", log_path)
            else:
                printer.set(align='center', bold=False, font='a')
                printer.text("[No se pudo generar PDF417 del TED]\n")
                log(f"No se pudo generar PDF417 para folio {numero_boleta}", log_path)

            printer.set(align='center', bold=False, width=2, height=1, font='b')
            printer.text("Timbre Electronico Sii\n")
            printer.text("Res. 80 del 2014-08-22\n")
            printer.text("Verifica en www.sii.cl\n")
            if printer_type != "serial":
                printer.cut()
            else:
                printer.text("\n\n\n")

            # Incrementar el contador de folios después de imprimir
            if kind == "VENTA":
                nuevo_folio = config.increment_and_save_folio()
                if nuevo_folio:
                    log(f"Folio incrementado a: {nuevo_folio}", log_path)
                else:
                    log(f"Error al incrementar folio - CAF agotado", log_path)
                    print("⚠ PROCESAMIENTO DETENIDO - CAF agotado")
                    print("⚠ Reinicie el script cuando se resuelva el problema de conexión")
                    return False
                    
        elif kind == "COPIA_VENTA":
            # Para copias de venta, imprimir exactamente como viene
            log(f"COPIA DE VENTA detectada - imprimiendo tal cual", log_path)
            try:
                printer._raw(buf)
            except Exception:
                try:
                    printer.text(buf.decode('latin-1', errors='ignore'))
                except Exception:
                    pass
            # No agregar .cut() aquí; el buffer del POS suele incluir el corte
                    
        else:
            # Formato original para reportes Z, X y otros
            # Limpiar comandos de corte del buffer original
            buf_clean = buf.replace(b"\x1dV", b"").replace(b"\x1d\x56", b"")
            printer.set(align='left', bold=False, font='a')
            printer.text(buf_clean.decode("latin-1"))
            if printer_type != "serial":
                printer.cut()
            else:
                printer.text("\n\n\n")

        return True
        
        return True
        
    except Exception as e:
        log(f"ERROR printing ticket: {e}", log_path)
        return False


def print_sale_ticket_58mm(printer, buf, numero_boleta, fecha_valor, hora_valor, rut_cliente, log_path, printer_type):
    """
    Función optimizada para impresión en 58mm (aprox 32 columnas).
    Usa diseño de 2 líneas para productos.
    """
    try:
        # Configuración para 58mm (aprox 42 caracteres en Font B)
        # Font B es más pequeña, permitiendo más contenido por línea
        rect_width = 32 # Ancho interno del recuadro
        separator_len = 42
        
        # Encabezado (Recuadro)
        box_top = "┌" + ("─" * rect_width) + "┐\n"
        box_mid = "│" + (" " * rect_width) + "│\n"
        box_bot = "└" + ("─" * rect_width) + "┘\n"

        printer._raw(b'\x1B\x40')
        # Usar Font B globalmente, SIN negrita
        printer.set(align='center', bold=False, width=1, height=1, font='b')

        # Crear líneas centradas perfectamente
        rut_text = f"R.U.T.: {rut_cliente}"
        boleta_text = "BOLETA ELECTRONICA"
        numero_text = f"N° {numero_boleta}"
        
        # Centrar cada línea en el rectángulo
        linea1 = f"│{rut_text:^{rect_width}}│\n"
        linea2 = f"│{boleta_text:^{rect_width}}│\n"
        linea3 = f"│{numero_text:^{rect_width}}│\n"

        printer._raw(b'\x1B\x33\x10')
        printer.text(box_top)
        printer.text(box_mid)
        printer.text(linea1)
        printer.text(linea2)
        printer.text(linea3)
        printer.text(box_mid)
        printer.text(box_bot)
        printer._raw(b'\x1B\x32')

        printer.set(bold=False, width=2, height=1, font='b')
        printer.text("S.I.I. PROVIDENCIA\n")

        # Logo
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        logo_path = os.path.join(base_dir, "logo.png")
        try:
            if os.path.exists(logo_path):
                img = Image.open(logo_path)
                img = img.resize((75, 75), Image.Resampling.NEAREST)
                printer.text("\n")
                if hasattr(printer, 'image'):
                    try:
                        printer.set(align='center')
                        printer.image(img)
                    except Exception:
                        pass
                printer.text("\n")
        except Exception as e:
            log(f"Advertencia: No se pudo cargar el logo: {e}", log_path)

        # Datos Empresa - Sin negrita
        printer.set(align='center', bold=False, width=1, height=1, font='b')
        razon_social = config.RAZON_SOCIAL if config.RAZON_SOCIAL else "EMPRESA"
        printer.text(f"{razon_social}\n\n")

        # Giro (alineado a la izquierda)
        printer.set(align='left', bold=False, font='b')
        printer.text("Giro:\n")
        printer.set(bold=False, font='b')
        giro = config.GIRO_CLIENTE if config.GIRO_CLIENTE else "GIRO COMERCIAL"
        lineas_giro = format_giro(giro, max_width=42, max_lines=3)
        for linea in lineas_giro:
             printer.text(f"{linea}\n")
        
        # Dirección
        printer.set(align='left', bold=False, font='b')
        printer.text("Dir:\n")
        printer.set(bold=False, font='b')
        direccion = config.DIRECCION_CLIENTE if config.DIRECCION_CLIENTE else ""
        comuna = config.COMUNA_CLIENTE if config.COMUNA_CLIENTE else ""
        if direccion or comuna:
            printer.text(f"{direccion}, {comuna}\n")
        else:
            printer.text("DIRECCION\n")

        printer.set(align='left', bold=True, font='b')
        printer.text("─"*separator_len + "\n")
        
        # Fecha y Hora (una línea para cada uno en 58mm para legibilidad)
        printer.set(bold=False, font='b')
        printer.text(f"Fecha: {fecha_valor}\n")
        printer.text(f"Hora:  {hora_valor}\n")

        printer.set(bold=False, font='b')
        printer.text("─"*separator_len + "\n")

        # PRODUCTOS (2 lineas por producto)
        try:
            sale_details = extract_sale_details(buf)
            
             # Generar TED y PDF417
            ted_content = None
            pdf417_image = None
            primer_item = "VENTA DE PRODUCTOS"
            if sale_details['productos']:
                primer_producto = sale_details['productos'][0]
                primer_item = primer_producto['descripcion'][:30]
            
            try:
                ted_content, pdf417_image = generate_ted_content(
                    folio=numero_boleta,
                    fecha_emision=fecha_valor,
                    hora_emision=hora_valor,
                    monto_total=sale_details['total'],
                    primer_item=primer_item
                )
            except Exception as e:
                log(f"Error en generación de TED: {e}", log_path)

            printer.set(align='left', bold=False, font='b')
            # Encabezados con Precio Unitario (42 chars)
            # Prod(20) Cnt(3) P.Uni(8) Total(8) + espacios
            printer.text(f"{'Prod.':<20} {'Cnt':>3} {'Precio':>8} {'Total':>8}\n")
            printer.text("─"*separator_len + "\n")

            if sale_details['productos']:
                printer.set(align='left', bold=False, font='b')
                
                for producto in sale_details['productos']:
                    # Calcular total del item
                    monto_base = int(producto.get('cantidad', 1)) * int(producto.get('precio', 0))
                    total_prod = format_currency(monto_base)
                    precio_unit = format_currency(producto['precio']) # Precio unitario
                    cant = str(producto['cantidad'])
                    
                    # Formato en 1 sola línea (42 chars max en Font B)
                    # Desc(20) + Cnt(3) + Space(1) + Precio(8) + Space(1) + Total(8)
                    
                    desc = producto['descripcion']
                    if len(desc) > 20:
                        desc = desc[:19] + "."
                    
                    # Layout: Desc(20) space Cnt(3) space P.Uni(8) space Total(8)
                    linea = f"{desc:<20} {cant:>3} {precio_unit:>8} {total_prod:>8}"
                    printer.text(f"{linea}\n")

                    # Ajustes (descuentos/recargos) en línea siguiente si existen
                    ajustes = producto.get('ajustes', [])
                    for aj in ajustes:
                        porcentaje = aj.get('porcentaje')
                        valor = int(aj.get('valor', 0))
                        signo = "+" if valor > 0 else "-"
                        valor_abs_str = format_currency(abs(valor))
                        detalle_ajuste = f" {signo}{valor_abs_str}"
                        printer.text(f"{detalle_ajuste:>42}\n")
                
                printer.text("\n")
            else:
                printer.text("Sin productos detectados\n")
            
            printer.set(align='left', bold=False, font='b')
            printer.text("─" * separator_len + "\n")
            
            # Totales
            printer.set(align='right', bold=False, font='b')
            
            total = sale_details.get('total', 0)
            iva = sale_details.get('iva', 0)
            subtotal = total - iva
            
            if subtotal > 0:
                printer.text(f"Subtotal: {format_currency(subtotal):>10}\n")
            
            if iva > 0:
                printer.text(f"IVA (19%): {format_currency(iva):>10}\n")
            
            printer.set(bold=False, font='b')
            printer.text(f"TOTAL: {format_currency(total):>10}\n")
            
            # Métodos de Pago
            printer.text("\n")
            printer.set(bold=False, font='b')
            if sale_details['efectivo'] > 0:
                printer.text(f"Efectivo: {format_currency(sale_details['efectivo']):>10}\n")
                try:
                    if hasattr(printer, 'cashdraw'): printer.cashdraw(2)
                    else: printer._raw(b"\x1bp\x00\x32\xfa")
                except: pass
            
            if sale_details['debito'] > 0:
                printer.text(f"Debito: {format_currency(sale_details['debito']):>10}\n")
            if sale_details['credito'] > 0:
                printer.text(f"Credito: {format_currency(sale_details['credito']):>10}\n")
            if sale_details['cambio'] > 0:
                printer.set(bold=False)
                printer.text(f"Vuelto: {format_currency(sale_details['cambio']):>10}\n")
            
            printer.text("\n")

        except Exception as e:
            printer.text(f"Error formato: {str(e)}\n")

        # PDF417
        if pdf417_image is not None:
            try:
                printer.set(align='center')
                # Redimensionar PDF417 para 58mm si es necesario (el generador ya lo hace para 80mm)
                # Ancho maximo en pixeles para 58mm es aprox 384
                if pdf417_image.width > 380:
                    ratio = 380 / pdf417_image.width
                    new_height = int(pdf417_image.height * ratio)
                    pdf417_image = pdf417_image.resize((380, new_height), Image.Resampling.NEAREST)
                
                printer.image(pdf417_image)
                printer.text("\n")
            except Exception:
                printer.text("[PDF417 Error]\n")
        
        printer.set(align='center', bold=False, width=2, height=1, font='b')
        printer.text("Timbre Electronico Sii\n")
        printer.text("Res. 80 del 2014-08-22\n")
        printer.text("Verifica en www.sii.cl\n")
        
        if printer_type != "serial":
            printer.cut()
        else:
            printer.text("\n\n\n\n")

        # Incrementar Folio
        if config.increment_and_save_folio():
            pass
        else:
            return False

        return True

    except Exception as e:
        log(f"ERROR printing 58mm ticket: {e}", log_path)
        return False
