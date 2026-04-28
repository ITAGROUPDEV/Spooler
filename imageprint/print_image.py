from escpos.printer import Serial
from PIL import Image
from pdf417gen import encode, render_image
import os
import random
import string

# -------------------------------
# CONFIGURACIÓN
# -------------------------------
SERIAL_PORT = "/dev/ttyS3"
BAUDRATE = 115200
IMAGE_NAME = "logo.png"
PAPER_WIDTH_PX = 384   # 58mm ESC/POS


pdf_data = """<TED version="1.0"><DD><RE>17235033-K</RE><TD>39</TD><F>105212</F><FE>2025-07-29</FE><RR>66666666-6</RR><RSR>CONSTANZA DEL ROSARIO ARCE ARENAS</RSR><MNT>1400</MNT><IT1>D1</IT1><CAF version="1.0"><DA><RE>17235033-K</RE><RS>CONSTANZA DEL ROSARIO ARCE ARENAS</RS><TD>39</TD><RNG><D>105001</D><H>115000</H></RNG><FA>2025-07-02</FA><RSAPK><M>2j1tlNjmrQKooVWAEO2sdRM3YhozlhzLDSTZr8EfAUBup31/VuVMtK75z5SLxOKYah9W1VkVJsrrx4zKmfUXow==</M><E>Aw==</E></RSAPK><IDK>300</IDK></DA><FRMA algoritmo="SHA1withRSA">WZ7iHulLSooiCD4wB1V6gEwNm/DTDuiaaSnW1+ilZq3J2U/MQj5VJJE6zVgMoE2I5ClShANXaTF5k9+WppjCig==</FRMA></CAF><TSTED>2025-07-29T19:58:25</TSTED></DD><FRMT algoritmo="SHA1withRSA"></FRMT></TED>"""
print("PDF417 DATA:", pdf_data)

# -------------------------------
# Cargar LOGO
# -------------------------------
script_dir = os.path.dirname(os.path.abspath(__file__))
image_path = os.path.join(script_dir, IMAGE_NAME)

if not os.path.exists(image_path):
    print(f"ERROR: No se encontró la imagen {IMAGE_NAME}")
    exit(1)

logo = Image.open(image_path)

# Convertir a blanco y negro
logo = logo.convert("L")

w, h = logo.size
new_height = int((PAPER_WIDTH_PX / w) * h)
logo = logo.resize((PAPER_WIDTH_PX, new_height), Image.LANCZOS)
logo = logo.point(lambda x: 0 if x < 160 else 255, "1")

# -------------------------------
# Generar PDF417 como imagen
# -------------------------------
codes = encode(pdf_data, columns=10, security_level=2)
pdf_img = render_image(codes, scale=3)

pdf_img = pdf_img.convert("L")

# Escalar al ancho del papel
w, h = pdf_img.size
new_height = int((PAPER_WIDTH_PX / w) * h)
pdf_img = pdf_img.resize((PAPER_WIDTH_PX, new_height), Image.LANCZOS)

# Binarizar
pdf_img = pdf_img.point(lambda x: 0 if x < 160 else 255, "1")

# -------------------------------
# Unir LOGO + PDF417 en una sola imagen
# -------------------------------
total_height = logo.height + 30 + pdf_img.height

final_img = Image.new("1", (PAPER_WIDTH_PX, total_height), 255)
final_img.paste(logo, (0, 0))
final_img.paste(pdf_img, (0, logo.height + 30))

# -------------------------------
# Conectar impresora
# -------------------------------
printer = Serial(
    devfile=SERIAL_PORT,
    baudrate=BAUDRATE,
    bytesize=8,
    parity='N',
    stopbits=1,
    timeout=1
)

# -------------------------------
# Imprimir
# -------------------------------
printer.image(final_img)

printer.text("\n\n")
printer.cut()
printer.close()

print("Logo + PDF417 enviados a la impresora.")
