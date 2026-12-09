"""Clase 09 - inicio: Tool use: cómo Claude llama funciones externas.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.

Caso práctico: el asistente de "Pisos Modulares Andes" (empresa ficticia)
tiene dos herramientas: cotizar un piso y agendar una visita.
En esta clase solo DETECTAMOS cuándo Claude quiere usarlas (bloques tool_use).
Ejecutarlas y devolverle el resultado es la clase 10.

Uso:
    python python/clase-09/inicio/main.py
"""

# --- Imports ---
import os
# date: para decirle a Claude qué día es hoy (y que entienda "el martes").
from datetime import date

from anthropic import Anthropic
from dotenv import load_dotenv

# --- Constantes ---
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000


# --- Definición de herramientas ---
# Cada herramienta es un diccionario con 3 partes:
#   name:         el nombre con el que Claude la pide.
#   description:  CUÁNDO y PARA QUÉ usarla. Claude decide leyendo esto, así que
#                 es tan importante como un prompt.
#   input_schema: qué datos necesita, en formato JSON Schema (parecido a Pydantic).
#                 "required" lista los datos obligatorios.
COTIZAR_PISO = {
    "name": "cotizar_piso",
    "description": (
        "Calcula un precio aproximado de piso modular para un espacio. "
        "Úsala solo cuando el cliente ya dijo el tipo de espacio y el área en m². "
        "Si falta alguno de los dos, pregúntaselo al cliente en vez de usarla."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            # "enum" = solo se aceptan estos valores (como Literal en Pydantic).
            "tipo_espacio": {
                "type": "string",
                "enum": ["garaje", "cancha", "piscina", "gimnasio", "terraza", "bodega", "taller"],
                "description": "Tipo de espacio donde va el piso.",
            },
            "area_m2": {
                "type": "number",
                "description": "Área en metros cuadrados. Si da medidas (5x8), multiplícalas.",
            },
        },
        "required": ["tipo_espacio", "area_m2"],
    },
}

AGENDAR_VISITA = {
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
}

# La lista de herramientas que le ofrecemos a Claude en cada llamada.
TOOLS = [COTIZAR_PISO, AGENDAR_VISITA]

# Mensajes de prueba (inventados). Cada uno pone a prueba una decisión distinta.
TEST_MESSAGES = [
    "¿Cuánto me cuesta piso para un garaje de 40 m²?",                      # debería cotizar
    "Quiero cotizar piso para una cancha.",                                  # falta el área: debería preguntar
    "Agéndame una visita, soy Andrés, mi cel es 3000000000, el martes.",     # debería agendar
    "¿Qué horario de atención tienen?",                                      # ninguna herramienta sirve
    "Cotízame un garaje de 5x8 y agéndame visita el jueves. Soy Marta, 3000000001.",  # las dos
]


def main() -> None:
    """Envía cada mensaje con las herramientas disponibles y muestra qué decide Claude."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    # El system le da el rol y las reglas. Le pasamos la fecha de hoy para que
    # pueda convertir "el martes" en una fecha AAAA-MM-DD.
    # .isoformat() da la fecha como "2026-12-08"; strftime("%A") da el día en inglés.
    today = date.today()
    system = (
        "Eres el asistente de Pisos Modulares Andes, empresa ficticia de pisos modulares en Colombia. "
        "Responde en español, en primera persona y de forma breve. "
        "Usa las herramientas solo cuando tengas todos los datos que piden; si falta uno, pregúntalo. "
        "Nunca inventes datos del cliente. "
        f"Hoy es {today.isoformat()} ({today.strftime('%A')})."
    )

    total_in = total_out = 0

    for number, message in enumerate(TEST_MESSAGES, start=1):
        # TODO 3: enviar el mensaje junto con las herramientas.
        # La única diferencia con clases anteriores es el parámetro "tools".
        response = client.messages.create(
            model=MODEL,
            max_tokens=600,
            thinking={"type": "disabled"},
            system=system,
            tools=TOOLS,
            messages=[{"role": "user", "content": message}],
        )
        total_in += response.usage.input_tokens
        total_out += response.usage.output_tokens

        # TODO 4: revisar la respuesta y detectar si Claude quiere usar herramientas.
        print(f"\n=== Mensaje {number} ===")
        print(f"Cliente: {message}")
        # stop_reason dice POR QUÉ terminó Claude:
        #   "tool_use" -> se detuvo porque quiere que ejecutemos una herramienta.
        #   "end_turn" -> terminó de responder normalmente (sin herramientas).
        print(f"stop_reason: {response.stop_reason}")

        # La respuesta puede traer varios bloques: texto, tool_use, o ambos.
        for block in response.content:
            if block.type == "text":
                print(f"Texto: {block.text}")
            elif block.type == "tool_use":
                # block.name  -> qué herramienta quiere usar.
                # block.input -> los datos que llenó, ya como diccionario de Python.
                # block.id    -> identificador; en la clase 10 lo usamos para devolver el resultado.
                print(f"-> Quiere usar: {block.name}")
                print(f"   con datos:   {block.input}")
                print(f"   id:          {block.id}")

        # Claude NO ejecuta nada: solo pide. Nuestro programa decide si lo hace.
        if response.stop_reason == "tool_use":
            print("   (Aún no la ejecutamos: eso es la clase 10.)")

    costo = total_in * PRICE_INPUT + total_out * PRICE_OUTPUT
    print("\n--- Consumo total ---")
    # Las definiciones de las herramientas se envían en CADA llamada y cuentan como
    # tokens de entrada: por eso la entrada es mayor que en clases anteriores.
    print(f"Tokens de entrada: {total_in}")
    print(f"Tokens de salida:  {total_out}")
    print(f"Costo aproximado:  ${costo:.6f} USD")


if __name__ == "__main__":
    main()
