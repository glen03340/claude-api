"""Clase 07 - inicio: Outputs estructurados con JSON mode.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.

Uso:
    python python/clase-07/inicio/main.py                 -> usa la factura de la clase 6
    python python/clase-07/inicio/main.py ruta/otra.pdf   -> usa otra factura en PDF
"""

# Permite escribir tipos como "str | None" en cualquier Python 3.
from __future__ import annotations

# --- Imports ---
# base64: convierte el PDF (bytes) en texto para enviarlo (como en la clase 6).
import base64
import os
import sys
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv
# Pydantic: define la FORMA exacta que deben tener los datos.
#   BaseModel: la clase base de la que heredan nuestros modelos.
#   Field: permite agregar una descripción a cada campo (Claude la lee como guía).
from pydantic import BaseModel, Field

# --- Constantes ---
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000

# Reutilizamos la factura de la clase 6. Path(__file__).parent es la carpeta de
# este script; ".." sube un nivel. La ruta queda: python/clase-06/inicio/archivos/factura.pdf
DEFAULT_FILE = Path(__file__).parent / ".." / ".." / "clase-06" / "inicio" / "archivos" / "factura.pdf"


# --- Modelos de Pydantic: la "plantilla" de los datos que queremos ---
# Cada clase describe un objeto JSON. Cada línea "nombre: tipo" es un campo.
#   str = texto, float = número con decimales, list[...] = lista,
#   "str | None = None" = campo opcional (puede venir vacío).

class Empresa(BaseModel):
    """Una persona o empresa que aparece en la factura (emisor o cliente)."""
    nombre: str = Field(description="Razón social o nombre completo")
    documento: str | None = Field(default=None, description="NIT o cédula, solo números y dígito de verificación")


class Item(BaseModel):
    """Una línea de la factura: un producto o servicio cobrado."""
    descripcion: str
    valor: float = Field(description="Valor antes de impuestos, como número sin símbolos ni separadores")
    iva: float = Field(default=0, description="Valor del IVA de esta línea, 0 si no tiene")


class Factura(BaseModel):
    """La factura completa. Este es el formato que Claude DEBE devolver."""
    emisor: Empresa
    cliente: Empresa
    numero: str
    fecha_emision: str = Field(description="Formato AAAA-MM-DD")
    fecha_vencimiento: str | None = Field(default=None, description="Formato AAAA-MM-DD")
    moneda: str = Field(description="Código de moneda, por ejemplo COP o USD")
    # list[Item] = una lista de objetos Item (puede tener 1, 2 o más líneas).
    items: list[Item]
    subtotal: float
    iva: float
    total: float


def main() -> None:
    """Extrae los datos de una factura en PDF como JSON validado."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # Archivo: el que pases al ejecutar, o la factura de la clase 6.
    # .resolve() convierte la ruta con ".." en una ruta limpia y completa.
    file_path = (Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_FILE).resolve()
    if not file_path.exists():
        raise SystemExit(f"No encontré el archivo: {file_path}")
    if file_path.suffix.lower() != ".pdf":
        raise SystemExit("Este ejercicio espera una factura en PDF.")
    pdf_data = base64.b64encode(file_path.read_bytes()).decode("utf-8")

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    # TODO 3: pedir la respuesta en formato estructurado.
    # La gran diferencia con las clases anteriores:
    #   - usamos messages.parse() en lugar de messages.create()
    #   - le pasamos output_format=Factura (nuestro modelo de Pydantic)
    # La API GARANTIZA que la respuesta sea un JSON con exactamente esa forma.
    # (La forma "a mano" sería pedir en el prompt "responde solo JSON" y luego
    #  hacer json.loads(): funciona casi siempre, pero a veces Claude agrega texto
    #  o ```json alrededor y el programa falla. Con output_format eso no pasa.)
    response = client.messages.parse(
        model=MODEL,
        max_tokens=1500,
        thinking={"type": "disabled"},
        system="Extraes datos de facturas colombianas. Usa solo información que aparezca en el documento.",
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "document",
                        "source": {"type": "base64", "media_type": "application/pdf", "data": pdf_data},
                    },
                    {"type": "text", "text": "Extrae los datos de esta factura."},
                ],
            }
        ],
        output_format=Factura,
    )

    # response.parsed_output ya es un objeto Factura validado por Pydantic.
    # Si la respuesta se cortó (max_tokens) o Claude se negó, viene vacío (None).
    factura = response.parsed_output
    if factura is None:
        raise SystemExit(f"No se pudo obtener la factura (stop_reason: {response.stop_reason}).")

    # TODO 4: imprimir el resultado.
    # model_dump_json convierte el objeto en texto JSON. indent=2 lo deja legible.
    print("--- JSON extraído ---")
    print(factura.model_dump_json(indent=2))

    # La ventaja de tener datos estructurados: tu programa los usa directamente,
    # como atributos (factura.total, factura.items...), sin "buscar" en un texto.
    print("\n--- Usando los datos en el programa ---")
    # ":,.0f" = número con separador de miles y sin decimales (2957094 -> 2,957,094).
    print(f"Factura N.º {factura.numero} de {factura.emisor.nombre}")
    print(f"Total a pagar: {factura.moneda} {factura.total:,.0f}  ·  vence: {factura.fecha_vencimiento or 'sin fecha'}")

    # Verificación automática: ¿la suma de los ítems coincide con el subtotal?
    # sum(...) suma el valor de cada ítem de la lista.
    suma_items = sum(item.valor for item in factura.items)
    # abs() es el valor absoluto; toleramos 1 peso de diferencia por redondeos.
    cuadra = abs(suma_items - factura.subtotal) <= 1
    print(f"Suma de ítems: {suma_items:,.0f}  ->  {'cuadra con el subtotal' if cuadra else 'NO cuadra con el subtotal'}")

    # Consumo.
    entrada = response.usage.input_tokens
    salida = response.usage.output_tokens
    costo = entrada * PRICE_INPUT + salida * PRICE_OUTPUT
    print("\n--- Consumo ---")
    print(f"Tokens de entrada: {entrada}")
    print(f"Tokens de salida:  {salida}")
    print(f"Costo aproximado:  ${costo:.6f} USD")


if __name__ == "__main__":
    main()
