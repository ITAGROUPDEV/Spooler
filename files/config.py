#!/usr/bin/env python3
"""
Módulo de configuración: maneja la carga de configuración del cliente,
CAF y contadores de folios.
"""
import os
import xml.etree.ElementTree as ET
import requests
import json
from .utils import log


# Variables globales para almacenar la configuración del cliente
RUT_CLIENTE = None
RAZON_SOCIAL = None
GIRO_CLIENTE = None
DIRECCION_CLIENTE = None
COMUNA_CLIENTE = None
TPV_MOVIL = None
ID_CAJA = None
COD_SUCURSAL = None
BOOLEAN_MODO = None
APIKEY = None
URL_INTERCAMBIO = None
URL_VERIFICACION = None
URL_DATETIME = None
URL_OBTENER_CAF = None

# Variables globales para el CAF y contador de folios
CAF_DATA = None
FOLIO_ACTUAL = None
PAPER_WIDTH = 80  # Default to 80mm


def load_config_cliente():
    """
    Lee los archivos de configuración BOPLUS.txt y CONFIG.txt para extraer toda la información del cliente.
    Se ejecuta una sola vez al inicio del script.
    """
    global RUT_CLIENTE, GIRO_CLIENTE, DIRECCION_CLIENTE, COMUNA_CLIENTE, RAZON_SOCIAL, TPV_MOVIL, ID_CAJA, COD_SUCURSAL, BOOLEAN_MODO, PAPER_WIDTH
    global APIKEY, URL_INTERCAMBIO, URL_VERIFICACION, URL_DATETIME, URL_OBTENER_CAF
    
    try:
        # Cargar archivo BOPLUS.txt
        boplus_path = "/storage/emulated/0/BOPLUS/BOPLUS.txt"
        with open(boplus_path, "r", encoding="utf-8") as f:
            boplus_content = f.read().strip()
            
        # Dividir por punto y coma para obtener los campos de BOPLUS.txt
        boplus_campos = boplus_content.split(';')
        
        # Extraer los campos según el nuevo formato:
        # 0: RUT, 1: Razón Social, 2: ID Caja, 3: TPV Móvil, 4: Giro, 5: Código Sucursal, 6: Dirección, 7: Comuna, 8: Boolean Modo
        if len(boplus_campos) >= 9:
            RUT_CLIENTE = boplus_campos[0]       # RUT Empresa
            RAZON_SOCIAL = boplus_campos[1]      # Razón Social
            ID_CAJA = boplus_campos[2]           # ID Caja
            TPV_MOVIL = boplus_campos[3]         # TPV Móvil
            GIRO_CLIENTE = boplus_campos[4]      # Giro
            COD_SUCURSAL = boplus_campos[5]      # Código Sucursal
            DIRECCION_CLIENTE = boplus_campos[6] # Dirección
            COMUNA_CLIENTE = boplus_campos[7]    # Comuna
            BOOLEAN_MODO = boplus_campos[8]      # Boolean Modo
            
            # Intentar leer el ancho del papel si existe (índice 9)
            if len(boplus_campos) >= 10:
                try:
                    width_val = int(boplus_campos[9])
                    if width_val in [58, 80]:
                        PAPER_WIDTH = width_val
                    else:
                        PAPER_WIDTH = 80 # Fallback si el valor no es válido
                except ValueError:
                    PAPER_WIDTH = 80
            else:
                PAPER_WIDTH = 80 # Default si no está configurado
            
            log(f"✓ Configuración BOPLUS.txt cargada exitosamente:")
            log(f"  RUT: {RUT_CLIENTE}")
            log(f"  Razón Social: {RAZON_SOCIAL}")
            log(f"  ID Caja: {ID_CAJA}")
            log(f"  TPV Móvil: {TPV_MOVIL}")
            log(f"  Giro: {GIRO_CLIENTE}")
            log(f"  Código Sucursal: {COD_SUCURSAL}")
            log(f"  Dirección: {DIRECCION_CLIENTE}")
            log(f"  Comuna: {COMUNA_CLIENTE}")
            modo_descriptivo = "SimbaPRO" if BOOLEAN_MODO == "1" else "SRX10K"
            log(f"  Modo: {modo_descriptivo}")
            log(f"  Ancho Papel: {PAPER_WIDTH}mm")
        else:
            log(f"⚠ Formato de BOPLUS.txt incorrecto, campos insuficientes: {len(boplus_campos)}")
            log(f"  Contenido leído: {boplus_content}")
            set_default_config_values()
            return False
        
        # Cargar archivo CONFIG.txt
        config_path = "/storage/emulated/0/BOPLUS/CONFIG.txt"
        with open(config_path, "r", encoding="utf-8") as f:
            config_content = f.read().strip()
            
        # Dividir por punto y coma para obtener los campos de CONFIG.txt
        config_campos = config_content.split(';')
        
        # Extraer los campos según el formato:
        # 0: APIKEY, 1: URL Intercambio, 2: URL Verificación, 3: URL DateTime, 4: URL Obtener CAF
        if len(config_campos) >= 5:
            APIKEY = config_campos[0]             # APIKEY
            URL_INTERCAMBIO = config_campos[1]    # URL Intercambio
            URL_VERIFICACION = config_campos[2]   # URL Verificación
            URL_DATETIME = config_campos[3]       # URL DateTime
            URL_OBTENER_CAF = config_campos[4]    # URL Obtener CAF
            
            log(f"✓ Configuración CONFIG.txt cargada exitosamente:")
            log(f"  APIKEY: {APIKEY[:10]}..." if APIKEY and len(APIKEY) > 10 else f"  APIKEY: {APIKEY}")
            log(f"  URL Intercambio: {URL_INTERCAMBIO}")
            log(f"  URL Verificación: {URL_VERIFICACION}")
            log(f"  URL DateTime: {URL_DATETIME}")
            log(f"  URL Obtener CAF: {URL_OBTENER_CAF}")
        else:
            log(f"⚠ Formato de CONFIG.txt incorrecto, campos insuficientes: {len(config_campos)}")
            set_default_config_values()
            return False
        
        return True
        
    except Exception as e:
        log(f"Error al cargar configuración del cliente: {e}")
        set_default_config_values()
        return False

def set_default_config_values():
    """Establece valores por defecto para la configuración del cliente."""
    global RUT_CLIENTE, RAZON_SOCIAL, TPV_MOVIL, GIRO_CLIENTE, DIRECCION_CLIENTE
    global COMUNA_CLIENTE, ID_CAJA, COD_SUCURSAL, BOOLEAN_MODO, PAPER_WIDTH
    global APIKEY, URL_INTERCAMBIO, URL_VERIFICACION, URL_DATETIME, URL_OBTENER_CAF
    
    RUT_CLIENTE = "8.888.888-K"
    RAZON_SOCIAL = "BO+ ITASPA"
    TPV_MOVIL = "Prueba12"
    GIRO_CLIENTE = "ACTIVIDADES DE CONSULTORIA DE GESTION Y PROCESOS INFORMATICOS"
    DIRECCION_CLIENTE = "FRANCISCO MENESES 1980"
    COMUNA_CLIENTE = "NUNOA"
    ID_CAJA = "452"
    COD_SUCURSAL = "81228911"
    BOOLEAN_MODO = "1"
    PAPER_WIDTH = 80
    APIKEY = "default_api_key"
    URL_INTERCAMBIO = "https://api.balino.cl/prod/integrador/offline/api/v1/IntercambioJson/Guardar"
    URL_VERIFICACION = "http://itagroup.ddns.net:3000/info_pagos/:rut/:id_caja"
    URL_DATETIME = "http://itagroup.ddns.net:3000/fecha_hora"
    URL_OBTENER_CAF = "https://api.balino.cl/prod/integrador/offline/api/v1/TPVMovil/RecuperarCaf"
    
    log("⚠ Usando valores de configuración por defecto (Modo DEBUG o Fallo de Carga)")


def load_caf_data():
    """
    Lee el archivo CAF_EN_USO.XML y extrae toda la información del CAF.
    Si el archivo no existe, solicita un nuevo CAF.
    Se ejecuta una sola vez al inicio del script.
    """
    global CAF_DATA
    try:
        caf_path = "/storage/emulated/0/BOPLUS/CAF_EN_USO.XML"
        
        # Verificar si el archivo existe
        if not os.path.exists(caf_path):
            log(f"⚠ Archivo CAF no encontrado: {caf_path}")
            
            # Solicitar nuevo CAF (primera vez)
            if request_new_caf(is_first_time=True):
                log("🔄 Intentando cargar el CAF recién solicitado...")
            else:
                log("❌ No se pudo solicitar nuevo CAF")
                CAF_DATA = None
                return False
        
        # Leer el archivo CAF
        with open(caf_path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        
        # Guardar todo el contenido XML en la variable global
        CAF_DATA = content
        
        # Extraer información específica para logging
        try:
            root = ET.fromstring(content)
            da_element = root.find('.//DA')
            if da_element is not None:
                re_element = da_element.find('RE')
                rs_element = da_element.find('RS')
                td_element = da_element.find('TD')
                rng_element = da_element.find('RNG')
                
                if rng_element is not None:
                    d_element = rng_element.find('D')
                    h_element = rng_element.find('H')
                    
                    print(f"✓ CAF cargado exitosamente:")
                    print(f"  RUT Emisor: {re_element.text if re_element is not None else 'N/A'}")
                    print(f"  Razón Social: {rs_element.text if rs_element is not None else 'N/A'}")
                    print(f"  Tipo Documento: {td_element.text if td_element is not None else 'N/A'}")
                    print(f"  Rango Folios: {d_element.text if d_element is not None else 'N/A'} - {h_element.text if h_element is not None else 'N/A'}")
                    print(f"  Contenido XML: {len(content)} caracteres")
                else:
                    print(f"⚠ Estructura XML del CAF incompleta")
            else:
                print(f"⚠ No se encontró la sección DA en el XML del CAF")
                
        except ET.ParseError as e:
            print(f"⚠ Error parseando XML del CAF: {e}")
            print(f"✓ Contenido XML guardado como texto: {len(content)} caracteres")
        
        return True
        
    except Exception as e:
        print(f"Error al cargar CAF: {e}")
        CAF_DATA = None
        return False


def load_or_create_folio_counter():
    """
    Lee el archivo contador.txt o lo crea con el primer número del CAF.
    Se ejecuta una sola vez al inicio del script.
    """
    global FOLIO_ACTUAL
    try:
        counter_path = "/storage/emulated/0/BOPLUS/contador.txt"
        
        # Si el archivo existe, leer el contador actual
        if os.path.exists(counter_path):
            with open(counter_path, "r", encoding="utf-8") as f:
                FOLIO_ACTUAL = int(f.read().strip())
            print(f"✓ Contador de folios cargado: {FOLIO_ACTUAL}")
            return True
        
        # Si no existe, crear con el primer número del CAF
        if CAF_DATA is not None:
            try:
                root = ET.fromstring(CAF_DATA)
                rng_element = root.find('.//RNG/D')
                if rng_element is not None:
                    primer_folio = int(rng_element.text)
                    FOLIO_ACTUAL = primer_folio
                    
                    # Crear el archivo contador
                    os.makedirs(os.path.dirname(counter_path), exist_ok=True)
                    with open(counter_path, "w", encoding="utf-8") as f:
                        f.write(str(FOLIO_ACTUAL))
                    
                    print(f"✓ Contador de folios creado con primer folio del CAF: {FOLIO_ACTUAL}")
                    return True
                else:
                    print(f"⚠ No se pudo encontrar el primer folio en el CAF")
                    FOLIO_ACTUAL = 1
                    return False
            except ET.ParseError as e:
                print(f"⚠ Error parseando XML del CAF para crear contador: {e}")
                FOLIO_ACTUAL = 1
                return False
        else:
            print(f"⚠ No hay datos del CAF disponibles para crear contador")
            FOLIO_ACTUAL = 1
            return False
            
    except Exception as e:
        print(f"Error al cargar/crear contador de folios: {e}")
        FOLIO_ACTUAL = 1
        return False


def increment_and_save_folio():
    """
    Incrementa el contador de folios y lo guarda en el archivo.
    Si se acaba de usar el último folio disponible, solicita un nuevo CAF después.
    Se ejecuta cada vez que se imprime un recibo.
    """
    global FOLIO_ACTUAL
    try:
        if FOLIO_ACTUAL is not None:
            # Incrementar el folio primero
            FOLIO_ACTUAL += 1
            
            # Guardar el nuevo valor en el archivo
            counter_path = "/storage/emulated/0/BOPLUS/contador.txt"
            with open(counter_path, "w", encoding="utf-8") as f:
                f.write(str(FOLIO_ACTUAL))
            
            print(f"✓ Folio incrementado y guardado: {FOLIO_ACTUAL}")
            
            # Verificar si se acaba de usar el último folio disponible
            try:
                counter_final_path = "/storage/emulated/0/BOPLUS/contador_final.txt"
                if os.path.exists(counter_final_path):
                    with open(counter_final_path, "r", encoding="utf-8") as f:
                        folio_final = int(f.read().strip())
                    
                    print(f"🔍 Folio actual: {FOLIO_ACTUAL}, Folio final: {folio_final}")
                    
                    # Si el folio actual es mayor al final, se acaba de usar el último
                    if FOLIO_ACTUAL > folio_final:
                        print("⚠ Se acaba de usar el último folio disponible")
                        print("🔄 Solicitando nuevo CAF...")
                        
                        # Solicitar nuevo CAF (renovación)
                        if request_new_caf(is_first_time=False):
                            print("✅ Nuevo CAF solicitado exitosamente")
                            # El nuevo CAF ya actualiza FOLIO_ACTUAL con el nuevo subInicial
                            return FOLIO_ACTUAL
                        else:
                            print("❌ Error al solicitar nuevo CAF")
                            print("⚠ NO SE PUEDE CONTINUAR - CAF agotado y no se pudo descargar nuevo")
                            print("⚠ El script debe detenerse hasta que se resuelva el problema")
                            # Revertir el incremento para evitar usar folios sin CAF
                            FOLIO_ACTUAL -= 1
                            # Guardar el valor revertido
                            counter_path = "/storage/emulated/0/BOPLUS/contador.txt"
                            with open(counter_path, "w", encoding="utf-8") as f:
                                f.write(str(FOLIO_ACTUAL))
                            print(f"⚠ Contador revertido a: {FOLIO_ACTUAL}")
                            return None
                    
            except Exception as e:
                print(f"⚠ Error verificando folio final: {e}")
            
            return FOLIO_ACTUAL
        else:
            print(f"⚠ No hay contador de folios disponible")
            return None
            
    except Exception as e:
        print(f"Error al incrementar y guardar folio: {e}")
        return None


def request_new_caf(is_first_time=True):
    """
    Solicita un nuevo CAF cuando el archivo CAF_EN_USO.xml no existe.
    
    Args:
        is_first_time (bool): True si es la primera vez (folioActivo=0), 
                            False si es renovación (folioActivo=contador_final)
    """
    try:
        context = "primera vez" if is_first_time else "renovación"
        print(f"🔄 Solicitando nuevo CAF ({context})...")
        
        # Usar la variable global TPV_MOVIL que ya fue cargada al inicio
        tpv_movil = TPV_MOVIL if TPV_MOVIL else "Prueba12"
        print(f"✓ Usando TPV Móvil: {tpv_movil}")
        
        # Determinar el folioActivo según el contexto
        folio_activo = 0  # Valor por defecto para primera vez
        
        if not is_first_time:
            # Si es renovación, usar el contador_final
            try:
                counter_final_path = "/storage/emulated/0/BOPLUS/contador_final.txt"
                if os.path.exists(counter_final_path):
                    with open(counter_final_path, "r", encoding="utf-8") as f:
                        folio_activo = int(f.read().strip())
                    print(f"📊 Usando folioActivo de renovación: {folio_activo}")
                else:
                    print(f"⚠ No se encontró contador_final.txt, usando folioActivo=0")
            except Exception as e:
                print(f"⚠ Error leyendo contador_final.txt: {e}, usando folioActivo=0")
        else:
            print(f"📊 Usando folioActivo de primera vez: {folio_activo}")
        
        # Preparar los datos para la solicitud
        caf_request_data = {
            "identificador": "Sl46K1jcS+wRl7Yt5Np1yPlKoDGH3nTBllXzhADw57M=",
            "IdentificadorCliente": RUT_CLIENTE if RUT_CLIENTE else "8888888-K",
            "sistema": "ITA",
            "tpvMovil": tpv_movil,
            "tipoDte": 39,
            "folioActivo": folio_activo
        }
        
        print(f"📤 Enviando solicitud de CAF:")
        print(f"  RUT Cliente: {caf_request_data['IdentificadorCliente']}")
        print(f"  TPV Móvil: {caf_request_data['tpvMovil']}")
        print(f"  Sistema: {caf_request_data['sistema']}")
        print(f"  Tipo DTE: {caf_request_data['tipoDte']}")
        
        # URL del servicio desde CONFIG.txt
        caf_url = URL_OBTENER_CAF if URL_OBTENER_CAF else "https://api.balino.cl/prod/integrador/offline/api/v1/TPVMovil/RecuperarCaf"
        
        # Preparar headers con APIKEY si está disponible
        headers = {'Content-Type': 'application/json'}
        if APIKEY:
            headers['APIKEY'] = APIKEY
            print(f"✓ APIKEY incluida en headers")
        else:
            print(f"⚠ No hay APIKEY disponible")
        
        # Realizar la solicitud POST
        response = requests.post(
            caf_url,
            json=caf_request_data,
            headers=headers,
            timeout=60  # Aumentar timeout a 60 segundos
        )
        
        print(f"📥 Respuesta recibida: {response.status_code}")
        
        if response.status_code == 200:
            try:
                # Parsear la respuesta JSON
                response_data = response.json()
                print(f"📋 Respuesta JSON parseada correctamente")
                
                # Verificar si la respuesta es correcta
                if response_data.get("esCorrecto", False):
                    print(f"✅ Respuesta exitosa: {response_data.get('detalle', 'Sin detalle')}")
                    
                    # Extraer el XML del CAF del campo "caf"
                    caf_content = response_data.get("caf", "")
                    if caf_content:
                        # Crear directorio si no existe
                        caf_dir = "/storage/emulated/0/BOPLUS"
                        os.makedirs(caf_dir, exist_ok=True)
                        
                        # Guardar el CAF como CAF_EN_USO.xml
                        caf_path = os.path.join(caf_dir, "CAF_EN_USO.xml")
                        with open(caf_path, "w", encoding="utf-8") as f:
                            f.write(caf_content)
                        
                        # Mostrar información del CAF recibido
                        sub_inicial = response_data.get("subInicial", "N/A")
                        sub_final = response_data.get("subFinal", "N/A")
                        folio_activo = response_data.get("folioActivo", "N/A")
                        
                        print(f"✅ CAF guardado exitosamente en: {caf_path}")
                        print(f"  Tamaño: {len(caf_content)} caracteres")
                        print(f"  Sub Inicial: {sub_inicial}")
                        print(f"  Sub Final: {sub_final}")
                        print(f"  Folio Activo: {folio_activo}")
                        
                        # Actualizar contador con subInicial y guardar subFinal
                        try:
                            global FOLIO_ACTUAL
                            
                            # Actualizar contador con subInicial
                            if sub_inicial != "N/A":
                                FOLIO_ACTUAL = int(sub_inicial)
                                
                                # Guardar en contador.txt
                                counter_path = "/storage/emulated/0/BOPLUS/contador.txt"
                                with open(counter_path, "w", encoding="utf-8") as f:
                                    f.write(str(FOLIO_ACTUAL))
                                
                                print(f"✅ Contador actualizado con subInicial: {FOLIO_ACTUAL}")
                            
                            # Guardar subFinal en contador_final.txt
                            if sub_final != "N/A":
                                counter_final_path = "/storage/emulated/0/BOPLUS/contador_final.txt"
                                with open(counter_final_path, "w", encoding="utf-8") as f:
                                    f.write(str(sub_final))
                                
                                print(f"✅ SubFinal guardado en contador_final.txt: {sub_final}")
                            
                        except Exception as e:
                            print(f"⚠ Error actualizando contadores: {e}")
                        
                        return True
                    else:
                        print(f"❌ Campo 'caf' vacío en la respuesta")
                        return False
                else:
                    codigo_error = response_data.get("codigoError", "Sin código")
                    detalle = response_data.get("detalle", "Sin detalle")
                    print(f"❌ Error en la respuesta: {codigo_error}")
                    print(f"  Detalle: {detalle}")
                    return False
                    
            except json.JSONDecodeError as e:
                print(f"❌ Error parseando respuesta JSON: {e}")
                print(f"  Respuesta raw: {response.text}")
                return False
                
        else:
            print(f"❌ Error en la solicitud: {response.status_code}")
            print(f"  Respuesta: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Error solicitando CAF: {e}")
        import traceback
        traceback.print_exc()
        return False
