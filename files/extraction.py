#!/usr/bin/env python3
"""
Módulo de extracción: funciones para clasificar y extraer datos de tickets.
"""
import re
from datetime import datetime
from .utils import log


def classify(buf: bytes) -> str:
    t = buf.decode("latin-1", errors="ignore").upper()
    import re
    # Reconocer explícitamente cabecera de copia
    if "COPIAR RECIBO" in t:
        return "COPIA_VENTA"
    if ("Z DLY-READING" in t) or ("Z-READING" in t) or ("CIERRE Z" in t):
        return "REPORTE_Z"
    if ("X DLY-READING" in t) or ("X-READING" in t) or ("CIERRE X" in t) \
       or ("REPORTE PLU" in t) or ("REPORTE COMPLETO TERMINAL" in t):
        return "REPORTE_X"
    
    # Detectar COPIA DE VENTA primero (reimpresión) con reglas más robustas
    # Patrones comunes: "N  X000010", "X12345" cerca del final
    if re.search(r"\bN\s+X\d+\b", t) or re.search(r"\bX\d{3,}\b", t):
        return "COPIA_VENTA"
    
    # Detectar venta original con número de boleta
    if re.search(r"\bN\s*[°\.]?\s*BOLETA", t) or ("RECEIPT NO." in t) or ("YOUR RECEIPT" in t):
        return "VENTA"
    
    # Detectar venta por patrón de "Receipt No." (venta original)
    if ("RECEIPT NO." in t) and ("DESCRIPTION" in t) and ("QTY" in t):
        return "VENTA"
    
    # Detectar venta por estructura de productos y totales (incluso sin número de boleta)
    # Esto captura ventas que no tienen la línea "N boleta" pero tienen estructura completa
    if (("DESCRIPCI" in t or "DESCRIPTION" in t) and ("CANT" in t or "QTY" in t) and ("TOTAL" in t) and 
        ("EFECTIVO" in t or "CASH" in t or "CREDITO" in t or "DEBITO" in t)):
        return "VENTA"
    
    # Detectar copia de venta por ausencia de "Receipt No." pero presencia de productos y totales (versión EN)
    # Solo para tickets en inglés que no tienen Receipt No.
    if ("DESCRIPTION" in t) and ("QTY" in t) and ("TOTAL" in t) and ("EFECTIVO" in t or "CASH" in t) and ("RECEIPT NO." not in t):
        return "COPIA_VENTA"
    
    return "OTRO"


def extract_boleta_number(buf: bytes) -> str:
    """
    Extrae el número de boleta del contenido del ticket.
    Busca patrones como "N boleta 000076", "Boleta N° 123", etc.
    """
    try:
        content = buf.decode("latin-1", errors="ignore").upper()
        
        # Buscar patrones comunes de número de boleta
        
        # Patrón 1: "N BOLETA 000076" o "N° BOLETA 000076"
        pattern1 = r'N[°\s]*BOLETA[:\s]*(\d+)'
        match1 = re.search(pattern1, content)
        if match1:
            return match1.group(1)
        
        # Patrón 2: "BOLETA N° 123" o "BOLETA N 123"
        pattern2 = r'BOLETA[:\s]*N[°\s]*(\d+)'
        match2 = re.search(pattern2, content)
        if match2:
            return match2.group(1)
        
        # Patrón 3: "N° 123" seguido de "BOLETA" en las cercanías
        pattern3 = r'N[°\s]*(\d+).*?BOLETA'
        match3 = re.search(pattern3, content)
        if match3:
            return match3.group(1)
        
        # Patrón 4: Buscar cualquier número de 4-8 dígitos cerca de la palabra "BOLETA"
        pattern4 = r'BOLETA.*?(\d{4,8})'
        match4 = re.search(pattern4, content)
        if match4:
            return match4.group(1)
        
        # Si no se encuentra ningún patrón, devolver un valor por defecto
        return "000000"
        
    except Exception:
        return "000000"


def extract_date_time(buf: bytes) -> tuple[str, str]:
    """
    Extrae la fecha y hora del contenido del ticket.
    Busca patrones como "#01 Owner 27/08/2025 13:32"
    Retorna una tupla (fecha, hora) en formato ISO
    """
    try:
        content = buf.decode("latin-1", errors="ignore")
        
        import re
        from datetime import datetime
        
        # Patrón 1: "#01 Owner 27/08/2025 13:32" o similar
        pattern1 = r'#\d+\s+\w+\s+(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2})'
        match1 = re.search(pattern1, content)
        if match1:
            day, month, year, hour, minute = match1.groups()
            # Convertir a formato ISO
            fecha = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            hora = f"{hour.zfill(2)}:{minute}"
            return fecha, hora
        
        # Patrón 2: Buscar cualquier fecha en formato DD/MM/YYYY HH:MM
        pattern2 = r'(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2})'
        match2 = re.search(pattern2, content)
        if match2:
            day, month, year, hour, minute = match2.groups()
            fecha = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            hora = f"{hour.zfill(2)}:{minute}"
            return fecha, hora
        
        # Patrón 3: Buscar fecha en formato MM/DD/YYYY HH:MM (formato americano)
        pattern3 = r'(\d{1,2})/(\d{1,2})/(\d{4})\s+(\d{1,2}):(\d{2})'
        match3 = re.search(pattern3, content)
        if match3:
            month, day, year, hour, minute = match3.groups()
            fecha = f"{year}-{month.zfill(2)}-{day.zfill(2)}"
            hora = f"{hour.zfill(2)}:{minute}"
            return fecha, hora
        
        # Si no se encuentra ningún patrón, usar fecha y hora actual
        now = datetime.now()
        fecha = now.strftime("%Y-%m-%d")
        hora = now.strftime("%H:%M")
        return fecha, hora
        
    except Exception:
        # En caso de error, usar fecha y hora actual
        from datetime import datetime
        now = datetime.now()
        fecha = now.strftime("%Y-%m-%d")
        hora = now.strftime("%H:%M")
        return fecha, hora


def extract_sale_details(buf: bytes) -> dict:
    """
    Extrae los detalles de la venta del buffer del ticket.
    Retorna un diccionario con productos, totales y otros datos.
    Adaptado para el nuevo formato de ticket.
    """
    try:
        content = buf.decode("latin-1", errors="ignore")
        lines = content.split('\n')
        
        sale_data = {
            'productos': [],
            'subtotal': 0,
            'total': 0,
            'efectivo': 0,
            'debito': 0,
            'credito': 0,
            'cambio': 0,  # Nuevo campo para el vuelto
            'cantidad_productos': 0,
            'monto_neto': 0,  # Nuevo campo para monto neto
            'iva': 0,  # Nuevo campo para IVA
            'propina': 0,  # Nuevo campo para propinas
            'cliente': {  # Nuevo campo para datos del cliente
                'nombre': '',
                'direccion': '',
                'email': '',
                'rut': '',
                'comuna': ''
            }
        }
        
        in_products = False
        in_totals = False
        in_client_data = False  # Nuevo flag para datos del cliente
        client_data_lines = []  # Lista para almacenar líneas de datos del cliente en orden
        pending_product = None  # Para manejar productos en múltiples líneas
        
        for i, line in enumerate(lines):
            line = line.strip()
            
            # Detectar inicio de datos del cliente
            if "Datos del cliente" in line:
                in_client_data = True
                client_data_lines = []  # Limpiar lista de datos del cliente
                log(f"DEBUG: Inicio de datos del cliente detectado en línea {i}: '{line}'")
                continue
                
            # Detectar fin de datos del cliente
            if in_client_data and line.startswith("-") and len(line) > 10:
                in_client_data = False
                log(f"DEBUG: Fin de datos del cliente detectado en línea {i}: '{line}'")
                
                # Procesar los datos del cliente en el orden correcto
                if len(client_data_lines) >= 5:
                    # Orden: Nombre, Dirección, Email, RUT, Comuna
                    sale_data['cliente']['nombre'] = client_data_lines[0]
                    sale_data['cliente']['direccion'] = client_data_lines[1]
                    sale_data['cliente']['email'] = client_data_lines[2]
                    sale_data['cliente']['rut'] = client_data_lines[3]
                    sale_data['cliente']['comuna'] = client_data_lines[4]
                    
                    log(f"DEBUG: Datos del cliente extraídos:")
                    log(f"  Nombre: {sale_data['cliente']['nombre']}")
                    log(f"  Dirección: {sale_data['cliente']['direccion']}")
                    log(f"  Email: {sale_data['cliente']['email']}")
                    log(f"  RUT: {sale_data['cliente']['rut']}")
                    log(f"  Comuna: {sale_data['cliente']['comuna']}")
                else:
                    log(f"DEBUG: Datos del cliente incompletos, solo {len(client_data_lines)} líneas encontradas")
                continue
                
            # Recopilar líneas de datos del cliente
            if in_client_data and line and not line.startswith("-"):
                client_data_lines.append(line)
                log(f"DEBUG: Línea de datos del cliente agregada: '{line}' (total: {len(client_data_lines)})")
            
            # Detectar inicio de productos - nuevo formato (con caracteres especiales)
            if ("Description" in line or "Descripci" in line) and ("Qty" in line or "Cant" in line) and ("Price" in line or "Precio" in line):
                in_products = True
                continue
                
            # Detectar fin de productos - buscar líneas de separación o totales
            # Solo terminar si encontramos Subtotal, TOTAL, EFECTIVO o CASH, no por líneas de separación
            line_upper = line.upper()
            if in_products and (
                "SUBTOTAL" in line_upper or
                "TOTAL" in line_upper or
                "EFECTIVO" in line_upper or
                "CASH" in line_upper or
                "VUELTO" in line_upper or
                "CHANGE" in line_upper or
                "DEBITO" in line_upper or
                "CREDITO" in line_upper or
                "TIMBRE" in line_upper or
                "RES." in line_upper or
                "VERIFICA" in line_upper
            ):
                in_products = False
                in_totals = True
                continue
                
            # Manejar líneas de ajustes por producto: descuentos/recargos/porcentaje
            if in_products and sale_data['productos'] and line and (
                line.startswith("(-)") or line.startswith("(+)") or re.match(r'^%\d+', line)
            ):
                try:
                    ultimo = sale_data['productos'][-1]
                    if 'ajustes' not in ultimo:
                        ultimo['ajustes'] = []

                    tipo = 'descuento'
                    porcentaje = None
                    signo = -1
                    if line.startswith("(+)"):
                        tipo = 'recargo'
                        signo = 1
                    elif re.match(r'^%\d+', line):
                        tipo = 'descuento_pct'
                        m_pct = re.match(r'^%(\d+)', line)
                        if m_pct:
                            porcentaje = int(m_pct.group(1))
                        signo = -1

                    # Buscar monto al final de la línea (puede venir con signo y separador de miles)
                    m_monto = re.search(r'(-?\d{1,3}(?:,\d{3})*)\s*$', line)
                    if m_monto:
                        valor = int(m_monto.group(1).replace(',', ''))
                    else:
                        # Si no hay monto explícito y es porcentaje, calcular desde precio*cantidad
                        if porcentaje is not None:
                            base = ultimo.get('precio', 0) * max(1, ultimo.get('cantidad', 1))
                            valor = - round(base * (porcentaje / 100.0))
                        else:
                            valor = 0

                    # Aplicar signo si corresponde
                    if tipo in ('descuento', 'descuento_pct') and valor > 0:
                        valor = -abs(valor)
                    if tipo == 'recargo' and valor < 0:
                        valor = abs(valor)

                    # Acumular el ajuste sin modificar el monto base del producto
                    ultimo['total_ajustes'] = ultimo.get('total_ajustes', 0) + valor

                    # Registrar ajuste
                    ultimo['ajustes'].append({
                        'tipo': tipo,
                        'valor': valor,
                        'porcentaje': porcentaje
                    })
                except Exception as e:
                    log(f"DEBUG: Error procesando ajuste de línea: {e}")
                continue

            # Extraer productos - manejar formato con productos en múltiples líneas
            if in_products and line and not line.startswith("-") and not line.startswith("Description") and not line.startswith("Descripci"):
                # Verificar si es una línea de continuación con "ex" (exento de IVA)
                if line.strip().lower() == "ex":
                    if sale_data['productos']:
                        # Marcar el último producto como exento de IVA
                        sale_data['productos'][-1]['exento_iva'] = True
                    continue
                
                # Buscar números en la línea (solo enteros con comas, no decimales)
                import re
                # Buscar números enteros con comas o puntos como separadores de miles (ej: 1,800 o 1.800)
                # Excluir decimales como .5L, 1.5, etc.
                numbers = re.findall(r'\b\d{1,3}(?:[\.,]\d{3})*\b', line)
                
                # Verificar si la línea tiene números (cantidad, precio, monto)
                if len(numbers) >= 2:  # Al menos precio y monto
                    try:
                        if len(numbers) >= 3:
                            # Los últimos 3 números son: cantidad, precio, monto
                            cantidad = int(numbers[-3].replace(',', '').replace('.', ''))
                            precio = int(numbers[-2].replace(',', '').replace('.', ''))
                            monto = int(numbers[-1].replace(',', '').replace('.', ''))
                        elif len(numbers) == 2:
                            # Solo precio y monto, cantidad = 1
                            cantidad = 1
                            precio = int(numbers[-2].replace(',', '').replace('.', ''))
                            monto = int(numbers[-1].replace(',', '').replace('.', ''))
                        else:
                            # Solo monto, cantidad = 1, precio = monto
                            cantidad = 1
                            precio = int(numbers[-1].replace(',', '').replace('.', ''))
                            monto = int(numbers[-1].replace(',', '').replace('.', ''))
                        
                        # La descripción es todo lo anterior, eliminando los números al final
                        desc_pattern = r'^(.+?)\s+(\d{1,3}(?:,\d{3})*(?:\s+\d{1,3}(?:,\d{3})*)*)$'
                        match = re.match(desc_pattern, line.strip())
                        
                        if match:
                            descripcion = match.group(1).strip().upper()
                        else:
                            # Fallback: eliminar números manualmente
                            desc_line = line
                            for num in numbers:
                                desc_line = desc_line.replace(num, '', 1)
                            descripcion = desc_line.strip().upper()
                        
                        # Verificar que la descripción no esté vacía
                        if descripcion and not descripcion.replace(' ', '').isdigit():
                            sale_data['productos'].append({
                                'descripcion': descripcion,
                                'cantidad': cantidad,
                                'precio': precio,
                                'monto': monto,
                                'exento_iva': False,  # Por defecto no exento
                                'ajustes': [],
                                'total_ajustes': 0
                            })
                            pending_product = None  # Limpiar producto pendiente
                    except (ValueError, IndexError) as e:
                        log(f"DEBUG: Error procesando línea de producto: {e}")
                        continue
                        
                # Si la línea no tiene números, podría ser una descripción de producto
                elif len(numbers) == 0 and line.strip():
                    # Verificar si hay un producto pendiente
                    if pending_product:
                        # Agregar esta línea a la descripción del producto pendiente
                        pending_product['descripcion'] += " " + line.strip().upper()
                        log(f"DEBUG: Descripción extendida: '{pending_product['descripcion']}'")
                    else:
                        # Crear un nuevo producto pendiente
                        pending_product = {
                            'descripcion': line.strip().upper(),
                            'cantidad': 0,
                            'precio': 0,
                            'monto': 0,
                            'exento_iva': False,
                            'ajustes': [],
                            'total_ajustes': 0
                        }
                        log(f"DEBUG: Producto pendiente creado: '{pending_product['descripcion']}'")
                        
                # Si la línea tiene números, podría ser la continuación con cantidad/precio/monto
                elif len(numbers) >= 1:
                    if pending_product:
                        try:
                            if len(numbers) >= 3:
                                # Línea completa con cantidad, precio, monto
                                cantidad = int(numbers[-3].replace(',', '').replace('.', ''))
                                precio = int(numbers[-2].replace(',', '').replace('.', ''))
                                monto = int(numbers[-1].replace(',', '').replace('.', ''))
                            elif len(numbers) == 2:
                                # Solo precio y monto, cantidad = 1
                                cantidad = 1
                                precio = int(numbers[-2].replace(',', '').replace('.', ''))
                                monto = int(numbers[-1].replace(',', '').replace('.', ''))
                            else:
                                # Solo monto, cantidad = 1, precio = monto
                                cantidad = 1
                                precio = int(numbers[-1].replace(',', '').replace('.', ''))
                                monto = int(numbers[-1].replace(',', '').replace('.', ''))
                            
                            pending_product['cantidad'] = cantidad
                            pending_product['precio'] = precio
                            pending_product['monto'] = monto
                            
                            log(f"DEBUG: Producto completado - Desc: '{pending_product['descripcion']}', Cant: {cantidad}, Precio: {precio}, Monto: {monto}")
                            
                            sale_data['productos'].append(pending_product.copy())
                            log(f"DEBUG: Producto agregado exitosamente")
                            pending_product = None
                            
                        except (ValueError, IndexError) as e:
                            log(f"DEBUG: Error completando producto pendiente: {e}")
                            pending_product = None
            
            # Extraer totales y otros datos
            line_upper = line.upper()
            if in_totals or "SUBTOTAL" in line_upper or "TOTAL" in line_upper or "EFECTIVO" in line_upper or "CASH" in line_upper or "DEBITO" in line_upper or "CREDITO" in line_upper or "TIPS" in line_upper or "PROPINA" in line_upper or "CHANGE" in line_upper or "VUELTO" in line_upper:
                if "SUBTOTAL" in line_upper:
                    try:
                        # Buscar el número al final de la línea
                        subtotal_str = line.split()[-1].replace(',', '').replace('.', '')
                        sale_data['subtotal'] = int(subtotal_str)
                        log(f"DEBUG: Subtotal extraído: {sale_data['subtotal']}")
                    except (ValueError, IndexError):
                        log(f"DEBUG: Error extrayendo subtotal de línea: '{line}'")
                        
                elif "TOTAL" in line:
                    try:
                        total_str = line.split()[-1].replace(',', '').replace('.', '')
                        sale_data['total'] = int(total_str)
                        log(f"DEBUG: Total extraído: {sale_data['total']}")
                    except (ValueError, IndexError):
                        log(f"DEBUG: Error extrayendo total de línea: '{line}'")
                        
                elif "EFECTIVO" in line:
                    try:
                        efectivo_str = line.split()[-1].replace(',', '').replace('.', '')
                        sale_data['efectivo'] = int(efectivo_str)
                        log(f"DEBUG: Efectivo extraído: {sale_data['efectivo']}")
                    except (ValueError, IndexError):
                        log(f"DEBUG: Error extrayendo efectivo de línea: '{line}'")
                
                elif "CASH" in line:
                    try:
                        cash_str = line.split()[-1].replace(',', '').replace('.', '')
                        sale_data['efectivo'] = int(cash_str)
                        log(f"DEBUG: Efectivo (CASH) extraído: {sale_data['efectivo']}")
                    except (ValueError, IndexError):
                        log(f"DEBUG: Error extrayendo CASH de línea: '{line}'")
                        
                elif "DEBITO" in line:
                    # Verificar si es una propina en débito
                    if "TIPS" in line or "PROPINA" in line:
                        try:
                            propina_str = line.split()[-1].replace(',', '').replace('.', '')
                            sale_data['propina'] = int(propina_str)
                            log(f"DEBUG: Propina extraída: {sale_data['propina']}")
                        except (ValueError, IndexError):
                            log(f"DEBUG: Error extrayendo propina de línea: '{line}'")
                    else:
                        # Es un pago normal en débito
                        try:
                            debito_str = line.split()[-1].replace(',', '').replace('.', '')
                            sale_data['debito'] = int(debito_str)
                            log(f"DEBUG: Débito extraído: {sale_data['debito']}")
                        except (ValueError, IndexError):
                            log(f"DEBUG: Error extrayendo débito de línea: '{line}'")
                        
                elif "CREDITO" in line:
                    # Verificar si es una propina en crédito
                    if "TIPS" in line or "PROPINA" in line:
                        try:
                            propina_str = line.split()[-1].replace(',', '').replace('.', '')
                            sale_data['propina'] = int(propina_str)
                            log(f"DEBUG: Propina extraída: {sale_data['propina']}")
                        except (ValueError, IndexError):
                            log(f"DEBUG: Error extrayendo propina de línea: '{line}'")
                    else:
                        # Es un pago normal en crédito
                        try:
                            credito_str = line.split()[-1].replace(',', '').replace('.', '')
                            sale_data['credito'] = int(credito_str)
                            log(f"DEBUG: Crédito extraído: {sale_data['credito']}")
                        except (ValueError, IndexError):
                            log(f"DEBUG: Error extrayendo crédito de línea: '{line}'")
                        
                elif "CHANGE" in line:
                    try:
                        cambio_str = line.split()[-1].replace(',', '').replace('.', '')
                        sale_data['cambio'] = int(cambio_str)
                        log(f"DEBUG: Cambio (vuelto) extraído: {sale_data['cambio']}")
                    except (ValueError, IndexError):
                        log(f"DEBUG: Error extrayendo cambio de línea: '{line}'")
                        
                elif "Items" in line:
                    try:
                        items_str = line.split()[-1]
                        sale_data['cantidad_productos'] = int(items_str)
                        log(f"DEBUG: Cantidad productos extraída: {sale_data['cantidad_productos']}")
                    except (ValueError, IndexError):
                        log(f"DEBUG: Error extrayendo cantidad productos de línea: '{line}'")
                
                # Extraer monto neto e IVA (soporta EN: "VAT net sales" y ES: "Ventas netas IVA")
                elif ("VAT net sales" in line) or ("Ventas netas IVA" in line):
                    try:
                        # Buscar números en la línea: "VAT net sales     4,118       IVA    782"
                        import re
                        numbers = re.findall(r'[\d\.,]+', line)
                        if len(numbers) >= 2:
                            # El primer número es el monto neto, el segundo es el IVA
                            monto_neto = int(numbers[0].replace(',', '').replace('.', ''))
                            iva = int(numbers[1].replace(',', '').replace('.', ''))
                            sale_data['monto_neto'] = monto_neto
                            sale_data['iva'] = iva
                            log(f"DEBUG: Monto neto extraído: {monto_neto}, IVA extraído: {iva}")
                        else:
                            log(f"DEBUG: No se encontraron suficientes números en línea VAT: {numbers}")
                    except (ValueError, IndexError) as e:
                        log(f"DEBUG: Error extrayendo monto neto e IVA: {e}")
        
        # Procesar cualquier producto pendiente que quede
        if pending_product and pending_product['cantidad'] > 0:
            log(f"DEBUG: Procesando producto pendiente final: '{pending_product['descripcion']}'")
            sale_data['productos'].append(pending_product)
        
        log(f"DEBUG: Total de productos extraídos: {len(sale_data['productos'])}")
        return sale_data
        
    except Exception as e:
        log(f"Error extrayendo detalles de venta: {e}")
        return {
            'productos': [],
            'subtotal': 0,
            'total': 0,
            'efectivo': 0,
            'debito': 0,
            'credito': 0,
            'cambio': 0,
            'cantidad_productos': 0,
            'monto_neto': 0,
            'iva': 0,
            'propina': 0,
            'cliente': {
                'nombre': '',
                'direccion': '',
                'email': '',
                'rut': '',
                'comuna': ''
            }
        }
