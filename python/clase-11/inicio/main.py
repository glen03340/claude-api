"""Clase 11 - inicio: Loop agentico: razonar → actuar → observar.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.

Caso práctico: el asistente de "Pisos Modulares Andes" (empresa ficticia)
recibe una tarea que necesita VARIOS pasos: cotizar dos espacios, sumar,
buscar una fecha libre y agendar. En la clase 10 hacíamos una sola ronda;
ahora repetimos el ciclo hasta que Claude termine (o hasta un límite).

Uso:
    python python/clase-11/inicio/main.py
"""

from __future__ import annotations

# --- Imports ---
import json
import os
import uuid
from collections.abc import Callable
# timedelta: una cantidad de días, para sumar o restar a una fecha.
from datetime import date, timedelta
from pathlib import Path

from anthropic import Anthropic
from dotenv import load_dotenv

# --- Constantes ---
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000

# LÍMITES DEL AGENTE (lo que preguntaste sobre max_uses: con herramientas
# propias, el límite lo pone nuestro bucle).
MAX_STEPS = 6                          # Máximo de rondas del bucle.
TOOL_LIMITS = {"agendar_visita": 1}    # Máximo de veces por herramienta en una tarea.

AGENDA_FILE = Path(__file__).parent / "salida" / "agenda.json"

# Tabla de precios FICTICIA (la misma de la clase 10).
PRECIO_M2 = {
    "garaje": 85_000, "cancha": 95_000, "piscina": 120_000, "gimnasio": 90_000,
    "terraza": 80_000, "bodega": 75_000, "taller": 85_000,
}
INSTALACION_M2 = 15_000


# --- Funciones reales (herramientas) ---

def load_agenda() -> list[dict[str, str]]:
    """Lee las visitas ya agendadas (o una lista vacía si no hay archivo)."""
    return json.loads(AGENDA_FILE.read_text(encoding="utf-8")) if AGENDA_FILE.exists() else []


def cotizar_piso(tipo_espacio: str, area_m2: float) -> dict[str, object]:
    """Calcula un precio aproximado (igual que en la clase 10)."""
    if tipo_espacio not in PRECIO_M2:
        raise ValueError(f"No vendemos piso para '{tipo_espacio}'.")
    if area_m2 <= 0:
        raise ValueError("El área debe ser mayor que cero.")
    material = PRECIO_M2[tipo_espacio] * area_m2
    instalacion = INSTALACION_M2 * area_m2
    return {
        "tipo_espacio": tipo_espacio,
        "area_m2": area_m2,
        "total_aproximado": round(material + instalacion),
        "moneda": "COP",
    }


def consultar_disponibilidad(desde: str) -> dict[str, object]:
    """Devuelve las próximas 5 fechas libres para visitas, a partir de 'desde'.

    Reglas FICTICIAS para que haya fechas ocupadas:
      - Sábados y domingos no hay visitas.
      - Los lunes los asesores están en capacitación.
      - Las fechas que ya están en agenda.json están ocupadas.
    """
    try:
        start = date.fromisoformat(desde)
    except ValueError:
        raise ValueError(f"La fecha '{desde}' no tiene el formato AAAA-MM-DD.")
    # max() elige la fecha más tardía: nunca ofrecemos hoy ni días pasados.
    start = max(start, date.today() + timedelta(days=1))

    # Un "set" es como una lista sin repetidos, y buscar en él es muy rápido.
    ocupadas = {visita["fecha"] for visita in load_agenda()}
    libres = []
    day = start
    # Revisamos día por día hasta tener 5 fechas libres (o 30 días revisados).
    while len(libres) < 5 and (day - start).days < 30:
        # .weekday(): lunes = 0 ... domingo = 6.
        es_fin_de_semana = day.weekday() >= 5
        es_lunes = day.weekday() == 0
        if not es_fin_de_semana and not es_lunes and day.isoformat() not in ocupadas:
            libres.append(day.isoformat())
        day += timedelta(days=1)  # Pasamos al día siguiente.

    return {"desde": start.isoformat(), "fechas_libres": libres, "nota": "Lunes y fines de semana no hay visitas."}


def agendar_visita(nombre: str, telefono: str, fecha: str) -> dict[str, object]:
    """Guarda la visita si la fecha está libre (validaciones de la clase 10 + disponibilidad)."""
    try:
        visit_date = date.fromisoformat(fecha)
    except ValueError:
        raise ValueError(f"La fecha '{fecha}' no tiene el formato AAAA-MM-DD.")
    if visit_date <= date.today():
        raise ValueError(f"La fecha {fecha} ya pasó o es hoy.")
    if not telefono.isdigit() or len(telefono) != 10:
        raise ValueError(f"El teléfono '{telefono}' no es válido: debe tener 10 dígitos.")
    # Revisamos que la fecha esté libre usando la otra herramienta.
    if fecha not in consultar_disponibilidad(fecha)["fechas_libres"]:
        raise ValueError(f"La fecha {fecha} no está disponible. Consulta la disponibilidad primero.")

    codigo = uuid.uuid4().hex[:6].upper()
    agenda = load_agenda()
    agenda.append({"codigo": codigo, "nombre": nombre, "telefono": telefono, "fecha": fecha})
    AGENDA_FILE.parent.mkdir(parents=True, exist_ok=True)
    AGENDA_FILE.write_text(json.dumps(agenda, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"estado": "agendada", "codigo_confirmacion": codigo, "fecha": fecha}


# Lista blanca: nombre que usa Claude -> función de Python.
AVAILABLE_TOOLS: dict[str, Callable[..., dict[str, object]]] = {
    "cotizar_piso": cotizar_piso,
    "consultar_disponibilidad": consultar_disponibilidad,
    "agendar_visita": agendar_visita,
}

TOOLS = [
    {
        "name": "cotizar_piso",
        "description": "Calcula el precio aproximado de piso para UN espacio. Si hay varios espacios, úsala una vez por cada uno.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tipo_espacio": {"type": "string", "enum": list(PRECIO_M2)},
                "area_m2": {"type": "number", "description": "Área en m². Si da medidas (5x8), multiplícalas."},
            },
            "required": ["tipo_espacio", "area_m2"],
        },
    },
    {
        "name": "consultar_disponibilidad",
        "description": "Devuelve las próximas fechas libres para visitas a partir de una fecha. Úsala ANTES de agendar.",
        "input_schema": {
            "type": "object",
            "properties": {"desde": {"type": "string", "description": "Fecha inicial, formato AAAA-MM-DD."}},
            "required": ["desde"],
        },
    },
    {
        "name": "agendar_visita",
        "description": "Agenda una visita en una fecha LIBRE. Requiere nombre, teléfono y fecha AAAA-MM-DD.",
        "input_schema": {
            "type": "object",
            "properties": {
                "nombre": {"type": "string"},
                "telefono": {"type": "string", "description": "Solo números, 10 dígitos."},
                "fecha": {"type": "string", "description": "Formato AAAA-MM-DD."},
            },
            "required": ["nombre", "telefono", "fecha"],
        },
    },
]

TASK = (
    "Tengo un garaje de 5x8 y una terraza de 4x6. Cotízame los dos, dime el total "
    "y agéndame la primera fecha libre de la próxima semana. Soy Marta, 3000000001."
)


def execute_tool(block, tool_counts: dict[str, int]) -> dict[str, object]:
    """Ejecuta un tool_use respetando los límites por herramienta. Devuelve el tool_result."""
    name = block.name
    try:
        tool = AVAILABLE_TOOLS.get(name)
        if tool is None:
            raise ValueError(f"La herramienta '{name}' no existe.")
        # Límite por herramienta: .get(name, 0) devuelve 0 si aún no se ha usado.
        limit = TOOL_LIMITS.get(name)
        if limit is not None and tool_counts.get(name, 0) >= limit:
            raise ValueError(f"Límite alcanzado: '{name}' solo se puede usar {limit} vez por tarea.")
        tool_counts[name] = tool_counts.get(name, 0) + 1

        result = tool(**block.input)
        print(f"     actuar   -> {name}({block.input})")
        print(f"     observar <- {result}")
        return {"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(result, ensure_ascii=False)}
    except (ValueError, TypeError) as error:
        print(f"     actuar   -> {name}({block.input})")
        print(f"     observar <- ERROR: {error}")
        return {"type": "tool_result", "tool_use_id": block.id, "content": str(error), "is_error": True}


def main() -> None:
    """Ejecuta el loop agéntico sobre la tarea de ejemplo."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar la API key.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente.
    client = Anthropic(api_key=api_key)

    today = date.today()
    system = (
        "Eres el asistente de Pisos Modulares Andes, empresa ficticia de pisos modulares en Colombia. "
        "Responde en español, trata siempre de tú, en primera persona y de forma breve. "
        "Resuelve la tarea completa usando las herramientas; consulta la disponibilidad antes de agendar. "
        "Nunca inventes precios ni fechas: usa solo los resultados de las herramientas. "
        f"Hoy es {today.isoformat()} ({today.strftime('%A')})."
    )

    print(f"Tarea: {TASK}")
    messages = [{"role": "user", "content": TASK}]
    tool_counts: dict[str, int] = {}  # Cuántas veces se usó cada herramienta.
    total_in = total_out = 0

    # TODO 3: el loop agéntico.
    # range(1, MAX_STEPS + 1) da 1, 2, ..., MAX_STEPS. El "for ... else" ejecuta
    # el bloque "else" solo si el bucle terminó SIN un "break" (se acabaron los pasos).
    for step in range(1, MAX_STEPS + 1):
        # RAZONAR: Claude mira todo el historial y decide qué hacer.
        response = client.messages.create(
            model=MODEL, max_tokens=1000, thinking={"type": "disabled"},
            system=system, tools=TOOLS, messages=messages,
        )
        total_in += response.usage.input_tokens
        total_out += response.usage.output_tokens
        messages.append({"role": "assistant", "content": response.content})

        tool_uses = [block for block in response.content if block.type == "tool_use"]
        print(f"\n--- Paso {step} (stop_reason: {response.stop_reason}, herramientas pedidas: {len(tool_uses)}) ---")

        # Si no pidió herramientas, terminó: salimos del bucle con "break".
        if response.stop_reason != "tool_use":
            final_text = "".join(block.text for block in response.content if block.type == "text")
            print(f"\nRespuesta final:\n{final_text}")
            break

        # ACTUAR + OBSERVAR: ejecutamos todo lo que pidió y devolvemos los resultados juntos.
        tool_results = [execute_tool(block, tool_counts) for block in tool_uses]
        messages.append({"role": "user", "content": tool_results})
    else:
        # TODO 4: el agente no terminó dentro del límite de pasos.
        print(f"\nEl agente alcanzó el límite de {MAX_STEPS} pasos sin terminar la tarea.")

    costo = total_in * PRICE_INPUT + total_out * PRICE_OUTPUT
    print("\n--- Resumen ---")
    print(f"Uso de herramientas: {tool_counts}")
    # Fíjate: la entrada crece en cada paso, porque el historial (con todos los
    # resultados) se reenvía completo en cada ronda.
    print(f"Tokens de entrada: {total_in}")
    print(f"Tokens de salida:  {total_out}")
    print(f"Costo aproximado:  ${costo:.6f} USD")


if __name__ == "__main__":
    main()
