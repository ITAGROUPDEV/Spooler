#!/usr/bin/env python3
"""
Módulo TED: funciones para generar TED (Timbre Electrónico de Documentos) y PDF417.
"""
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from PIL import Image
from pdf417gen import encode, render_image
from . import config
from .utils import log, format_currency


def generate_ted_content(folio: str, fecha_emision: str, hora_emision: str, monto_total: int, 
                        rut_receptor: str = "66666666-6", razon_social_receptor: str = "CONSUMIDOR FINAL",
                        primer_item: str = "VENTA DE PRODUCTOS"):
    """
    Genera el contenido del TED (Timbre Electrónico de Documentos) y retorna tanto el contenido formateado
    como el PDF417 generado.
    Se ejecuta después de cada impresión de ticket.
    """
    try:
        if config.CAF_DATA is None:
            print("⚠ No hay datos del CAF disponibles para generar TED")
            return None, None
        
        # Parsear el CAF para extraer información necesaria
        root = ET.fromstring(CAF_DATA)
        da_element = root.find('.//DA')
        
        if da_element is None:
            print("⚠ No se encontró la sección DA en el CAF")
            return None, None
        
        # Extraer datos del emisor del CAF
        re_emisor = da_element.find('RE')
        rs_emisor = da_element.find('RS')
        td_documento = da_element.find('TD')
        
        if re_emisor is None or rs_emisor is None or td_documento is None:
            print("⚠ Datos incompletos en el CAF para generar TED")
            return None, None
        
        # Extraer la sección CAF del XML original
        caf_section = ""
        try:
            # Buscar la sección CAF en el XML original
            caf_start = config.CAF_DATA.find('<CAF')
            caf_end = config.CAF_DATA.find('</CAF>') + 6  # +6 para incluir </CAF>
            
            if caf_start != -1 and caf_end != -1:
                caf_section = config.CAF_DATA[caf_start:caf_end]
                # Indentar la sección CAF para que quede bien formateada
                caf_lines = caf_section.split('\n')
                caf_section = '\n'.join(['    ' + line for line in caf_lines])
            else:
                print("⚠ No se pudo extraer la sección CAF del XML original")
                caf_section = "    <CAF version=\"1.0\">\n    </CAF>"
        except Exception as e:
            print(f"⚠ Error extrayendo sección CAF: {e}")
            caf_section = "    <CAF version=\"1.0\">\n    </CAF>"
        
        # Obtener fecha y hora actual para el TSTED
        now = datetime.now()
        ted_timestamp = now.strftime("%Y-%m-%dT%H:%M:%S")
        
        # Crear el contenido del TED
        ted_content = f"""<?xml version="1.0" encoding="ISO-8859-1"?>
<TED version="1.0">
  <DD>
    <RE>{re_emisor.text}</RE>
    <TD>{td_documento.text}</TD>
    <F>{folio}</F>
    <FE>{fecha_emision}</FE>
    <RR>{rut_receptor}</RR>
    <RSR>{razon_social_receptor}</RSR>
    <MNT>{monto_total}</MNT>
    <IT1>{primer_item}</IT1>
{caf_section}
    <TSTED>{ted_timestamp}</TSTED>
  </DD>
  <FRMT algoritmo="SHA1withRSA"> </FRMT>
</TED>"""
        
        print(f"Folio: {folio} | Monto: {monto_total} | TED generado: {ted_timestamp}")
        
        # Generar PDF417 del TED
        pdf417_image = generate_pdf417_from_ted(ted_content)
        
        if pdf417_image is not None:
            print(f"DEBUG TED: PDF417 generado exitosamente")
        else:
            print(f"DEBUG TED: Error al generar PDF417")
        
        return ted_content, pdf417_image
        
    except Exception as e:
        print(f"Error generando contenido TED: {e}")
        return None, None


def generate_pdf417_from_ted(ted_content: str) -> Image.Image:
    """
    Genera un código PDF417 a partir del contenido del TED.
    Optimizado para impresora térmica de 80mm.
    """
    try:
        # Limpiar el TED para una sola línea (eliminar espacios extra, saltos de línea, etc.)
        ted_single_line = re.sub(r'\s+', ' ', ted_content.strip())
        
        # Verificar que el contenido no esté vacío
        if not ted_single_line:
            print(f"ERROR PDF417: TED en una línea está vacío")
            return None
        
        # Usar el mismo enfoque que funciona en el otro script
        # Generar PDF417 con parámetros optimizados para velocidad
        codes = encode(ted_single_line, columns=12, security_level=3)  # Menos columnas y menor seguridad = más rápido
        
        # Renderizar imagen con escala menor para mayor velocidad
        image = render_image(codes, scale=8)  # Escala 8 en lugar de 10 = más rápido
        
        # Optimizar para impresora térmica de 80mm (576 píxeles de ancho)
        ancho_original, alto_original = image.size
        ancho_termica = 576
        ratio = ancho_termica / ancho_original
        alto_nuevo = int(alto_original * ratio)
        image = image.resize((ancho_termica, alto_nuevo), Image.Resampling.NEAREST)  # NEAREST es más rápido que LANCZOS
        
        # Convertir a escala de grises
        image = image.convert('L')
        
        # Mejorar contraste (reducido para mayor velocidad)
        from PIL import ImageEnhance
        enhancer = ImageEnhance.Contrast(image)
        image = enhancer.enhance(1.2)  # Contraste 1.2 en lugar de 1.5 = más rápido
        
        return image
        
    except Exception as e:
        print(f"ERROR PDF417: Error generando PDF417: {e}")
        print(f"ERROR PDF417: Tipo de excepción: {type(e).__name__}")
        import traceback
        print(f"ERROR PDF417: Traceback completo:")
        traceback.print_exc()
        return None


def generate_sale_txt_content(folio: str, fecha: str, hora: str, sale_details: dict) -> str:
    """
    Genera el contenido del archivo .txt con los datos importantes de la venta.
    Formato estructurado y legible sin comandos ESC/POS. 
    """
    try:
        content = []
        content.append("=" * 50)
        content.append("BOLETA ELECTRONICA - DATOS DE VENTA")
        content.append("=" * 50)
        content.append(f"Folio: {folio}")
        content.append(f"Fecha: {fecha}")
        content.append(f"Hora: {hora}")
        content.append(f"RUT Empresa: {config.RUT_CLIENTE}")
        content.append(f"Razón Social: {config.RAZON_SOCIAL}")
        content.append("")
        
        # Datos del cliente si están disponibles
        if sale_details['cliente']['nombre'] or sale_details['cliente']['direccion'] or sale_details['cliente']['email'] or sale_details['cliente']['rut'] or sale_details['cliente']['comuna']:
            content.append("DATOS DEL CLIENTE:")
            content.append("-" * 20)
            if sale_details['cliente']['nombre']:
                content.append(f"Nombre: {sale_details['cliente']['nombre']}")
            if sale_details['cliente']['direccion']:
                content.append(f"Dirección: {sale_details['cliente']['direccion']}")
            if sale_details['cliente']['email']:
                content.append(f"Email: {sale_details['cliente']['email']}")
            if sale_details['cliente']['rut']:
                content.append(f"RUT: {sale_details['cliente']['rut']}")
            if sale_details['cliente']['comuna']:
                content.append(f"Comuna: {sale_details['cliente']['comuna']}")
            content.append("")
        
        # Productos
        content.append("PRODUCTOS:")
        content.append("-" * 50)
        if sale_details['productos']:
            for producto in sale_details['productos']:
                desc = producto['descripcion']
                cant = producto['cantidad']
                precio = format_currency(producto['precio'])
                # Mostrar el total de línea como cantidad * precio (antes de descuentos/recargos)
                monto = format_currency(int(producto.get('cantidad', 1)) * int(producto.get('precio', 0)))
                exento = producto.get('exento_iva', False)
                
                # Mostrar si el producto es exento de IVA
                if exento:
                    content.append(f"{desc:<20} | {cant:>3} | {precio:>8} | {monto:>8} | EXENTO")
                else:
                    content.append(f"{desc:<20} | {cant:>3} | {precio:>8} | {monto:>8}")

                # Agregar ajustes debajo del producto si existen
                ajustes = producto.get('ajustes', [])
                for aj in ajustes:
                    porcentaje = aj.get('porcentaje')
                    valor = int(aj.get('valor', 0))
                    base_tag = f"%{porcentaje}" if porcentaje is not None else ("(+)" if valor > 0 else "(-)")
                    tipo_tag = "RECRG" if valor > 0 else "DESC"
                    etiqueta = f"{tipo_tag} {base_tag}"
                    signo = "+" if valor > 0 else "-"
                    valor_abs_str = format_currency(abs(valor))
                    content.append(f"  {etiqueta:<18} | {'':>3} | {'':>8} | {signo}{valor_abs_str:>8}")
        else:
            content.append("No se pudieron extraer productos")
        content.append("")
        
        # Totales
        content.append("TOTALES:")
        content.append("-" * 20)
        total = sale_details.get('total', 0)
        iva = sale_details.get('iva', 0)
        subtotal = total - iva
        
        if subtotal > 0:
            content.append(f"Subtotal: ${format_currency(subtotal)}")
        if iva > 0:
            content.append(f"IVA (19%): ${format_currency(iva)}")
        content.append(f"TOTAL: ${format_currency(total)}")
        content.append("")
        
        # Métodos de pago
        content.append("MÉTODOS DE PAGO:")
        content.append("-" * 20)
        if sale_details['efectivo'] > 0:
            content.append(f"Efectivo: ${format_currency(sale_details['efectivo'])}")
        if sale_details['debito'] > 0:
            content.append(f"Débito: ${format_currency(sale_details['debito'])}")
        if sale_details['credito'] > 0:
            content.append(f"Crédito: ${format_currency(sale_details['credito'])}")
        if sale_details['cambio'] > 0:
            content.append(f"Vuelto: ${format_currency(sale_details['cambio'])}")
        if sale_details['propina'] > 0:
            content.append(f"Propina: ${format_currency(sale_details['propina'])}")
        content.append("")
        
        # Información adicional
        content.append("INFORMACIÓN ADICIONAL:")
        content.append("-" * 25)
        content.append(f"Cantidad de productos: {len(sale_details['productos'])}")
        content.append(f"ID Caja: {config.ID_CAJA}")
        content.append(f"TPV Móvil: {config.TPV_MOVIL}")
        content.append(f"Código Sucursal: {config.COD_SUCURSAL}")
        # Mostrar modo descriptivo según el valor
        modo_descriptivo = "SimbaPRO" if config.BOOLEAN_MODO == "1" else "SRX10K"
        content.append(f"Modo: {modo_descriptivo}")
        content.append(f"Giro: {config.GIRO_CLIENTE}")
        content.append(f"Dirección: {config.DIRECCION_CLIENTE}, {config.COMUNA_CLIENTE}")
        content.append("")
        content.append("=" * 50)
        content.append(f"Archivo generado: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        content.append("=" * 50)
        
        return "\n".join(content)
        
    except Exception as e:
        log(f"Error generando contenido TXT: {e}")
        return f"Error generando archivo TXT: {e}"
