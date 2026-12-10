"""Clase 10 - inicio: Definir herramientas y manejar tool_result.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.

Caso práctico: el asistente de "Pisos Modulares Andes" (empresa ficticia).
Ahora SÍ ejecutamos las herramientas y le devolvemos el resultado a Claude:
  1. Claude pide una herramienta (tool_use)       <- clase 9
  2. Nuestro programa la ejecuta
  3. Le devolvemos el resultado (tool_result)     <- esta clase
  4. Claude le responde al cliente con ese dato

Uso:
    python python/clase-10/inicio/main.py
"""

# Permite escribir tipos como "dict[str, object]" en cualquier Python 3.
from __future__ import annotations

# --- Imports ---
# json: para convertir resultados a texto y para guardar la agenda en un archivo.
import json
import os
# Callable = "algo que se puede llamar", es decir, una función.
from collections.abc import Callable
from datetime import date
from pathlib import Path
# uuid: genera identificadores únicos; lo usamos para el código de confirmación.
import uuid

from anthropic import Anthropic
from dotenv import load_dotenv

# --- Constantes ---
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000

# Archivo donde se guardan las visitas agendadas (queda fuera de git).
AGENDA_FILE = Path(__file__).parent / "salida" / "agenda.json"

# Tabla de precios FICTICIA por metro cuadrado, en pesos colombianos.
# Es un diccionario: tipo de espacio -> precio por m².
PRECIO_M2 = {
    "garaje": 85_000,
    "cancha": 95_000,
    "piscina": 120_000,
    "gimnasio": 90_000,
    "terraza": 80_000,
    "bodega": 75_000,
    "taller": 85_000,
}
INSTALACION_M2 = 15_000  # Costo de instalación por m², igual para todos los espacios.


# --- Las funciones REALES que hacen el trabajo ---
# Claude no las ejecuta: solo pide usarlas. Las ejecuta nuestro programa.

def cotizar_piso(tipo_espacio: str, area_m2: float) -> dict[str, object]:
    """Calcula un precio aproximado con la tabla de precios."""
    # Validaciones: si algo está mal, lanzamos un error (raise) con un mensaje claro.
    # Más abajo ese error se convierte en un tool_result con is_error.
    if tipo_espacio not in PRECIO_M2:
        raise ValueError(f"No vendemos piso para '{tipo_espacio}'.")
    if area_m2 <= 0:
        raise ValueError("El área debe ser mayor que cero.")

    material = PRECIO_M2[tipo_espacio] * area_m2
    instalacion = INSTALACION_M2 * area_m2
    return {
        "tipo_espacio": tipo_espacio,
        "area_m2": area_m2,
        "precio_material": round(material),     # round() quita los decimales.
        "precio_instalacion": round(instalacion),
        "total_aproximado": round(material + instalacion),
        "moneda": "COP",
        "nota": "Precio aproximado; el valor final se confirma después de la visita de medición.",
    }


def agendar_visita(nombre: str, telefono: str, fecha: str) -> dict[str, object]:
    """Guarda la visita en agenda.json y devuelve un código de confirmación."""
    # Validamos la fecha: date.fromisoformat convierte "2026-12-10" en una fecha.
    # Si el texto no tiene ese formato, lanza un error.
    try:
        visit_date = date.fromisoformat(fecha)
    except ValueError:
        raise ValueError(f"La fecha '{fecha}' no tiene el formato AAAA-MM-DD.")
    if visit_date <= date.today():
        raise ValueError(f"La fecha {fecha} ya pasó o es hoy; las visitas se agendan desde mañana.")

    # .isdigit() devuelve True si el texto tiene solo números.
    if not telefono.isdigit() or len(telefono) != 10:
        raise ValueError(f"El teléfono '{telefono}' no es válido: debe tener 10 dígitos.")

    # uuid4().hex da un texto aleatorio largo; tomamos 6 caracteres en mayúsculas.
    codigo = uuid.uuid4().hex[:6].upper()
    visita = {"codigo": codigo, "nombre": nombre, "telefono": telefono, "fecha": fecha}

    # Leemos la agenda existente (o empezamos una vacía), agregamos la visita y guardamos.
    agenda = json.loads(AGENDA_FILE.read_text(encoding="utf-8")) if AGENDA_FILE.exists() else []
    agenda.append(visita)
    # parents=True crea también las carpetas intermedias si no existen.
    AGENDA_FILE.parent.mkdir(parents=True, exist_ok=True)
    AGENDA_FILE.write_text(json.dumps(agenda, indent=2, ensure_ascii=False), encoding="utf-8")

    return {"estado": "agendada", "codigo_confirmacion": codigo, "fecha": fecha, "nombre": nombre}


# Diccionario que conecta el NOMBRE que usa Claude con la FUNCIÓN de Python.
# Claude dice "cotizar_piso" y aquí buscamos qué función ejecutar.
# Solo lo que esté en este diccionario se puede ejecutar (es una lista blanca).
AVAILABLE_TOOLS: dict[str, Callable[..., dict[str, object]]] = {
    "cotizar_piso": cotizar_piso,
    "agendar_visita": agendar_visita,
}

# --- Definiciones que ve Claude (las mismas de la clase 9) ---
TOOLS = [
    {
        "name": "cotizar_piso",
        "description": (
            "Calcula un precio aproximado de piso modular para un espacio. "
            "Úsala solo cuando el cliente ya dijo el tipo de espacio y el área en m². "
            "Si falta alguno de los dos, pregúntaselo al cliente en vez de usarla."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "tipo_espacio": {"type": "string", "enum": list(PRECIO_M2), "description": "Tipo de espacio."},
                "area_m2": {"type": "number", "description": "Área en m². Si da medidas (5x8), multiplícalas."},
            },
            "required": ["tipo_espacio", "area_m2"],
        },
    },
    {
        "name": "agendar_visita",
        "description": (
            "Agenda una visita de un asesor para medir el espacio. "
            "Úsala solo cuando tengas nombre, teléfono y una fecha concreta. "
            "Si falta algún dato, pídeselo al cliente."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "nombre": {"type": "string", "description": "Nombre del cliente."},
                "telefono": {"type": "string", "description": "Teléfono o WhatsApp, solo números."},
                "fecha": {"type": "string", "description": "Fecha de la visita en formato AAAA-MM-DD."},
            },
            "required": ["nombre", "telefono", "fecha"],
        },
    },
]

# Casos de prueba (inventados).
TEST_MESSAGES = [
    "¿Cuánto me cuesta piso para un garaje de 40 m²?",
    "Cotízame un gimnasio de 6x10 y agéndame visita el próximo jueves. Soy Marta, 3000000001.",
    "Agéndame una visita para pasado mañana, soy Pedro y mi número es 12345.",  # teléfono inválido
]


def execute_tool(block) -> dict[str, object]:
    """Ejecuta UN bloque tool_use y devuelve el bloque tool_result correspondiente."""
    # .get() devuelve None si el nombre no existe en el diccionario (en vez de fallar).
    tool = AVAILABLE_TOOLS.get(block.name)
    try:
        if tool is None:
            raise ValueError(f"La herramienta '{block.name}' no existe.")
        # "**block.input" desempaca el diccionario como argumentos:
        # {"tipo_espacio": "garaje", "area_m2": 40} -> cotizar_piso(tipo_espacio="garaje", area_m2=40)
        result = tool(**block.input)
        print(f"   OK   {block.name}({block.input}) -> {result}")
        return {
            "type": "tool_result",
            "tool_use_id": block.id,  # El id une este resultado con el pedido de Claude.
            "content": json.dumps(result, ensure_ascii=False),
        }
    except (ValueError, TypeError) as error:
        # Si la herramienta falla NO cerramos el programa: le contamos el error a
        # Claude con is_error=True, y él se lo explica al cliente.
        print(f"   ERROR {block.name}({block.input}) -> {error}")
        return {
            "type": "tool_result",
            "tool_use_id": block.id,
            "content": str(error),
            "is_error": True,
        }


def main() -> None:
    """Ejecuta cada caso: pregunta, herramientas, tool_result y respuesta final."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    today = date.today()
    system = (
        "Eres el asistente de Pisos Modulares Andes, empresa ficticia de pisos modulares en Colombia. "
        "Responde en español, trata siempre de tú, en primera persona y de forma breve. "
        "Usa las herramientas solo cuando tengas todos los datos que piden; si falta uno, pregúntalo. "
        "Nunca inventes precios ni datos del cliente: usa los resultados de las herramientas. "
        "Si una herramienta devuelve un error, explícaselo al cliente y pídele el dato correcto. "
        f"Hoy es {today.isoformat()} ({today.strftime('%A')})."
    )

    total_in = total_out = 0

    for number, message in enumerate(TEST_MESSAGES, start=1):
        print(f"\n=== Caso {number} ===")
        print(f"Cliente: {message}")
        messages = [{"role": "user", "content": message}]

        # TODO 3a: primera llamada. Claude decide si necesita herramientas.
        response = client.messages.create(
            model=MODEL, max_tokens=800, thinking={"type": "disabled"},
            system=system, tools=TOOLS, messages=messages,
        )
        total_in += response.usage.input_tokens
        total_out += response.usage.output_tokens

        if response.stop_reason == "tool_use":
            # Guardamos la respuesta de Claude COMPLETA (con sus bloques tool_use)
            # en el historial. La API necesita ver qué pidió para entender los resultados.
            messages.append({"role": "assistant", "content": response.content})

            # TODO 3b: ejecutar TODAS las herramientas pedidas.
            # Es una "comprensión de lista": ejecuta execute_tool por cada bloque tool_use.
            tool_results = [execute_tool(block) for block in response.content if block.type == "tool_use"]

            # Todos los resultados van JUNTOS en un solo mensaje de "user".
            # (Si se mandan en mensajes separados, Claude deja de pedir herramientas en paralelo.)
            messages.append({"role": "user", "content": tool_results})

            # TODO 3c: segunda llamada, con los resultados. Volvemos a enviar "tools"
            # porque el historial contiene bloques tool_use.
            response = client.messages.create(
                model=MODEL, max_tokens=800, thinking={"type": "disabled"},
                system=system, tools=TOOLS, messages=messages,
            )
            total_in += response.usage.input_tokens
            total_out += response.usage.output_tokens

        # TODO 4: imprimir la respuesta final para el cliente.
        text = "".join(block.text for block in response.content if block.type == "text")
        print(f"Asistente: {text}")
        if response.stop_reason == "tool_use":
            # Si después de los resultados pide MÁS herramientas, aquí no las ejecutamos:
            # repetir el ciclo hasta que termine es el "loop agéntico" de la clase 11.
            print("   (Pidió más herramientas: eso lo resolvemos en la clase 11.)")

    if AGENDA_FILE.exists():
        print(f"\nAgenda guardada en: {AGENDA_FILE}")

    costo = total_in * PRICE_INPUT + total_out * PRICE_OUTPUT
    print("\n--- Consumo total ---")
    print(f"Tokens de entrada: {total_in}")
    print(f"Tokens de salida:  {total_out}")
    print(f"Costo aproximado:  ${costo:.6f} USD")


if __name__ == "__main__":
    main()
