"""Clase 14 - inicio: Batch API para procesar miles de requests.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.

Caso práctico: "Pisos Modulares Andes" (empresa ficticia) tiene 20 mensajes
de leads acumulados. En lugar de procesarlos uno por uno (clase 8), los
enviamos en UN lote (batch): cuesta 50% menos, pero no es instantáneo.

Uso:
    python python/clase-14/inicio/main.py          -> crea el lote o retoma el que ya existe
    python python/clase-14/inicio/main.py --nuevo  -> ignora el lote guardado y crea otro
"""

from __future__ import annotations

# --- Imports ---
import csv
import sys
# time: para esperar entre consultas (time.sleep) y medir cuánto tardó el lote.
import time
from pathlib import Path
from typing import Literal

import anthropic
from anthropic import Anthropic
from dotenv import load_dotenv
# Tipos del SDK para armar cada solicitud del lote.
from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
from anthropic.types.messages.batch_create_params import Request
from pydantic import BaseModel, Field, ValidationError

# --- Constantes ---
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000
BATCH_DISCOUNT = 0.50   # El Batch API cobra la mitad.

POLL_SECONDS = 15       # Cada cuánto consultamos el estado del lote.
MAX_WAIT_MINUTES = 30   # Después de esto dejamos de esperar (el lote sigue en Anthropic).

OUTPUT_DIR = Path(__file__).parent / "salida"
BATCH_ID_FILE = OUTPUT_DIR / "batch_id.txt"   # Aquí guardamos el id para poder retomar.
OUTPUT_CSV = OUTPUT_DIR / "leads_batch.csv"


# --- Modelo de datos (el mismo de la clase 8) ---
class Lead(BaseModel):
    nombre_contacto: str | None = Field(default=None, description="Nombre de la persona si lo dice")
    tipo_espacio: Literal["garaje", "cancha", "piscina", "gimnasio", "terraza", "bodega", "taller", "otro"] | None = None
    area_m2: float | None = Field(default=None, description="Área en metros cuadrados, como número")
    ubicacion: str | None = Field(default=None, description="Ciudad o barrio, solo si es UNO claro")
    presupuesto_cop: float | None = Field(default=None, description="Presupuesto en pesos, como número")
    nivel_interes: Literal["alto", "medio", "bajo"]
    datos_faltantes: list[str] = Field(description="Datos que el asesor debe preguntar")


SYSTEM = """Registras leads de Pisos Modulares Andes (empresa ficticia de pisos modulares en Colombia).
Extrae los datos del mensaje de WhatsApp. REGLA PRINCIPAL: no inventes; si un dato no aparece, usa null.
- area_m2: si dan medidas ("5x8"), multiplícalas. "unos 40 metros" = 40.
- presupuesto_cop: número sin símbolos. "2,3 millones" = 2300000. Si es un rango, usa el mínimo.
- Si mencionan dos ciudades posibles, ubicacion = null.
- nivel_interes: alto si pide cotización, visita o fechas, o da medidas y presupuesto; medio si pregunta
  precios en general; bajo si solo curiosea o es para más adelante.
- datos_faltantes: lo que falte entre tipo de espacio, área, ubicación y presupuesto."""

# 20 mensajes FICTICIOS acumulados.
MESSAGES = [
    "Hola, soy Andrés. Cotízame piso para garaje de 5x8 en Bogotá, tengo 3 millones.",
    "info",
    "necesito piso pa un taller de motos de unos 60 metros en Medellín, cuanto vale?",
    "Buenas, administración del conjunto. Renovar borde de piscina, presupuesto entre 8 y 12 millones.",
    "Me interesa para el polideportivo del colegio, más adelante el otro año. Somos de Tunja.",
    "Hola soy Carolina, gimnasio en casa de 4x5, Cali. ¿Pueden venir el jueves?",
    "precio terraza",
    "Tengo una bodega de 300 m2 en Funza, necesito cotización urgente para esta semana.",
    "Quiero cambiar el piso del garaje, es en Chía o Cajicá todavía no sé.",
    "Buenas tardes, ¿hacen envíos a Pasto? Es para una cancha de microfútbol de 20x40.",
    "soy Pedro, tengo 1.5 palos para el piso de mi terraza de 3x6 en Bogotá",
    "¿Tienen muestras gratis?",
    "Escuela de patinaje en Bucaramanga, cancha de 15x30, ¿qué garantía tiene?",
    "Hola, quiero ver colores para un autolavado. Estamos en Barranquilla.",
    "Me pasaron su contacto. Luego les escribo con más calma.",
    "Necesito piso para spa y duchas, unos 25 metros, en Pereira. Presupuesto 2 millones aprox.",
    "Hola! soy Laura, gimnasio comercial de 120 m2 en Bogotá, quiero visita de medición.",
    "¿Cuánto cuesta el metro cuadrado de piso para garaje?",
    "Taller automotriz en Cali, 10x12, tenemos entre 5 y 7 millones.",
    "Buenos días, cotización para bodega con montacargas, 500 metros, Mosquera. Para enero.",
]


def build_requests() -> list[Request]:
    """Arma una solicitud por mensaje. custom_id es nuestra etiqueta para encontrar cada resultado."""
    # transform_schema convierte el modelo de Pydantic al formato de esquema que espera la API
    # (es lo mismo que hace messages.parse por dentro, pero aquí lo hacemos a mano).
    schema = anthropic.transform_schema(Lead)
    requests = []
    for number, text in enumerate(MESSAGES, start=1):
        requests.append(
            Request(
                # f"{number:03d}" rellena con ceros: 1 -> "001". Así se ordenan bien.
                custom_id=f"lead-{number:03d}",
                # Los parámetros son los mismos de messages.create.
                params=MessageCreateParamsNonStreaming(
                    model=MODEL,
                    max_tokens=500,
                    thinking={"type": "disabled"},
                    system=SYSTEM,
                    messages=[{"role": "user", "content": text}],
                    # Salida estructurada (clase 7) dentro del lote.
                    output_config={"format": {"type": "json_schema", "schema": schema}},
                ),
            )
        )
    return requests


def get_or_create_batch(client: Anthropic) -> str:
    """Retoma el lote guardado o crea uno nuevo. Devuelve el id del lote."""
    if BATCH_ID_FILE.exists() and "--nuevo" not in sys.argv:
        batch_id = BATCH_ID_FILE.read_text(encoding="utf-8").strip()
        print(f"Retomando el lote guardado: {batch_id} (usa --nuevo para crear otro)")
        return batch_id

    # TODO 3a: crear el lote. La API responde enseguida, ANTES de procesarlo.
    batch = client.messages.batches.create(requests=build_requests())
    OUTPUT_DIR.mkdir(exist_ok=True)
    BATCH_ID_FILE.write_text(batch.id, encoding="utf-8")
    print(f"Lote creado: {batch.id} con {len(MESSAGES)} solicitudes (estado: {batch.processing_status})")
    return batch.id


def wait_for_batch(client: Anthropic, batch_id: str) -> bool:
    """Consulta el estado cada POLL_SECONDS. Devuelve True si terminó."""
    start = time.time()
    while True:
        # TODO 3b: consultar el estado del lote.
        batch = client.messages.batches.retrieve(batch_id)
        counts = batch.request_counts  # Cuántas van: procesando, bien, con error, etc.
        elapsed = int(time.time() - start)
        print(f"[{elapsed:>4}s] estado: {batch.processing_status:<12} "
              f"procesando: {counts.processing}  ok: {counts.succeeded}  error: {counts.errored}")
        if batch.processing_status == "ended":
            return True
        if elapsed > MAX_WAIT_MINUTES * 60:
            print("Se acabó el tiempo de espera. El lote sigue en Anthropic: vuelve a ejecutar más tarde.")
            return False
        time.sleep(POLL_SECONDS)  # Espera antes de volver a preguntar.


def read_results(client: Anthropic, batch_id: str) -> None:
    """Lee los resultados, los valida con Pydantic y los guarda en un CSV."""
    rows = []
    total_in = total_out = 0

    # TODO 4: leer los resultados. Llegan en CUALQUIER orden: los identificamos por custom_id.
    for item in client.messages.batches.results(batch_id):
        # Cada resultado es "succeeded", "errored", "canceled" o "expired".
        if item.result.type != "succeeded":
            print(f"{item.custom_id}: {item.result.type}")
            continue

        message = item.result.message
        total_in += message.usage.input_tokens
        total_out += message.usage.output_tokens
        text = "".join(b.text for b in message.content if b.type == "text")
        try:
            # model_validate_json valida el JSON contra el modelo Lead.
            lead = Lead.model_validate_json(text)
        except ValidationError as error:
            print(f"{item.custom_id}: respuesta inválida ({error.errors()[0]['msg']})")
            continue

        # El número del mensaje sale del custom_id: "lead-007" -> 7.
        number = int(item.custom_id.split("-")[1])
        rows.append({"custom_id": item.custom_id, "mensaje": MESSAGES[number - 1],
                     **lead.model_dump(), "datos_faltantes": ", ".join(lead.datos_faltantes)})

    # sorted(..., key=...) ordena la lista usando el custom_id de cada fila.
    rows = sorted(rows, key=lambda row: row["custom_id"])
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n{'id':<10}{'tipo':<10}{'área':>7}  {'ubicación':<14}{'presupuesto':>13}  interés")
    for r in rows:
        area = f"{r['area_m2']:.0f}" if r["area_m2"] else "—"
        budget = f"{r['presupuesto_cop']:,.0f}" if r["presupuesto_cop"] else "—"
        print(f"{r['custom_id']:<10}{r['tipo_espacio'] or '—':<10}{area:>7}  "
              f"{(r['ubicacion'] or '—')[:13]:<14}{budget:>13}  {r['nivel_interes']}")
    print(f"\nResultados guardados en: {OUTPUT_CSV}")

    normal = total_in * PRICE_INPUT + total_out * PRICE_OUTPUT
    print("\n--- Costo ---")
    print(f"Tokens: {total_in} entrada / {total_out} salida")
    print(f"Precio normal:  ${normal:.6f} USD")
    print(f"Precio batch:   ${normal * BATCH_DISCOUNT:.6f} USD  (50% menos)")


def main() -> None:
    load_dotenv()
    # TODO 1 y 2: el cliente lee ANTHROPIC_API_KEY del entorno (cargado desde .env).
    client = Anthropic()

    batch_id = get_or_create_batch(client)
    if wait_for_batch(client, batch_id):
        read_results(client, batch_id)


if __name__ == "__main__":
    main()
