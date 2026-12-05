"""Clase 06 - inicio: Inputs multimedia: imágenes y documentos PDF.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.

Uso:
    python python/clase-06/inicio/main.py                      -> usa archivos/factura.pdf
    python python/clase-06/inicio/main.py ruta/a/foto.jpg       -> usa otro archivo
    python python/clase-06/inicio/main.py foto.jpg "¿Qué piso es?"  -> archivo + pregunta propia
"""

# Permite escribir tipos como "tuple[str, str]" en cualquier Python 3.
from __future__ import annotations

# --- Imports ---
# base64: convierte bytes (el contenido binario del archivo) en texto, para enviarlo en la petición.
import base64
# os: lee variables de entorno, como la API key.
import os
# sys: da acceso a los argumentos que escribes al ejecutar (sys.argv).
import sys
# Path: representa rutas de archivos y permite leerlos fácilmente.
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

# --- Constantes ---
# Haiku 5.5: $0.10 / $0.50 por millón de tokens (entrada / salida).
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000

# Archivo por defecto: la carpeta "archivos" junto a este script.
# Path(__file__).parent es la carpeta donde está este main.py.
DEFAULT_FILE = Path(__file__).parent / "archivos" / "factura.pdf"

# Pregunta por defecto. Para una factura, pedimos los datos clave en una lista.
DEFAULT_QUESTION = (
    "Si es una factura, extrae: emisor, cliente, número, fecha, productos o servicios "
    "con su valor, subtotal, impuestos y total. Si es otro tipo de archivo, "
    "resume su contenido principal en 5 viñetas."
)

# Formatos que acepta la API, según la extensión del archivo.
# Es un diccionario: a cada extensión (clave) le corresponde su "media type" (valor).
SUPPORTED_TYPES = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
}

# Límite de tamaño por precaución: la API rechaza peticiones de más de 32 MB.
MAX_BYTES = 30 * 1024 * 1024  # 30 MB (1024 bytes = 1 KB, 1024 KB = 1 MB)


def encode_file(path: Path) -> tuple[str, str]:
    """Lee el archivo y devuelve (media_type, datos_en_base64)."""
    # .suffix es la extensión del archivo (".pdf", ".jpg"...). .lower() la pasa a minúsculas.
    extension = path.suffix.lower()
    # .get() busca la extensión en el diccionario; si no existe, devuelve None.
    media_type = SUPPORTED_TYPES.get(extension)
    if media_type is None:
        # ", ".join(...) une las extensiones permitidas en un texto: ".pdf, .jpg, ..."
        raise SystemExit(f"Formato no soportado: '{extension}'. Usa uno de: {', '.join(SUPPORTED_TYPES)}")

    # read_bytes() lee el archivo tal cual, como bytes (no como texto).
    raw = path.read_bytes()
    # len() de bytes = tamaño en bytes. "//" es división entera (sin decimales).
    if len(raw) > MAX_BYTES:
        raise SystemExit(f"El archivo pesa {len(raw) // (1024 * 1024)} MB; el máximo es 30 MB.")

    # b64encode convierte los bytes a base64 (bytes); .decode("utf-8") los vuelve texto normal.
    data = base64.b64encode(raw).decode("utf-8")
    return media_type, data


def main() -> None:
    """Envía una imagen o un PDF a Claude junto con una pregunta."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # Argumentos al ejecutar: sys.argv es una lista con lo que escribiste en la terminal.
    #   sys.argv[0] = el nombre del script
    #   sys.argv[1] = el archivo (opcional)
    #   sys.argv[2] = la pregunta (opcional)
    # "len(sys.argv) > 1" comprueba si escribiste al menos un argumento después del script.
    file_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE
    question = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_QUESTION

    if not file_path.exists():
        raise SystemExit(f"No encontré el archivo: {file_path}")

    media_type, data = encode_file(file_path)
    # Los PDFs van como bloque "document"; las fotos, como bloque "image".
    # Esto es un "if" en una sola línea: valor_si_verdadero if condición else valor_si_falso.
    block_type = "document" if media_type == "application/pdf" else "image"

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    print(f"Archivo: {file_path.name} ({block_type}, {media_type})")
    print(f"Pregunta: {question}\n")

    # TODO 3: enviar el archivo + la pregunta.
    # La novedad de esta clase: "content" ya no es un texto, es una LISTA de bloques.
    # Primero va el archivo y después la pregunta (Claude responde mejor en ese orden).
    response = client.messages.create(
        model=MODEL,
        # 1.500 tokens: con 800 la extracción de la factura se cortaba al final.
        max_tokens=1500,
        thinking={"type": "disabled"},
        messages=[
            {
                "role": "user",
                "content": [
                    # Bloque 1: el archivo, codificado en base64.
                    {
                        "type": block_type,
                        "source": {"type": "base64", "media_type": media_type, "data": data},
                    },
                    # Bloque 2: la pregunta en texto.
                    {"type": "text", "text": question},
                ],
            }
        ],
    )

    # TODO 4: imprimir la respuesta de Claude.
    for block in response.content:
        if block.type == "text":
            print(block.text)

    # Consumo: el archivo se cobra como tokens de ENTRADA.
    # Un PDF usa varios miles de tokens por página (Claude lee el texto y ve la página como imagen).
    entrada = response.usage.input_tokens
    salida = response.usage.output_tokens
    costo = entrada * PRICE_INPUT + salida * PRICE_OUTPUT
    print("\n--- Consumo ---")
    print(f"Tokens de entrada: {entrada}  (casi todos son el archivo)")
    print(f"Tokens de salida:  {salida}")
    print(f"Costo aproximado:  ${costo:.6f} USD")


if __name__ == "__main__":
    main()
