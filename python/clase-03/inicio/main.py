"""Clase 03 - inicio: Estrategias de gestión de contexto y tokens.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.
"""

# Permite escribir tipos como "str | None" y "list[dict[str, str]]" sin
# problemas en cualquier versión de Python 3.
from __future__ import annotations

import os

from anthropic import Anthropic
from dotenv import load_dotenv

MODEL = "claude-sonnet-4-6"

# Cuántos mensajes recientes se envían tal cual. Debe ser par para que el
# recorte empiece en un mensaje "user" y los roles sigan alternando.
MAX_RECENT_MESSAGES = 4


# "list[dict[str, str]]" se lee: una lista de diccionarios cuyas claves y
# valores son textos, por ejemplo [{"role": "user", "content": "Hola"}].
# El "-> list[...]" del final indica qué devuelve la función.
def keep_recent_messages(messages: list[dict[str, str]], max_messages: int = MAX_RECENT_MESSAGES) -> list[dict[str, str]]:
    """Estrategia 1 (truncar): conserva solo los últimos mensajes."""
    # Un índice negativo cuenta desde el final de la lista:
    # messages[-4:] significa "desde el cuarto contando desde el final, hasta el final".
    # Si la lista tiene 8 mensajes, devuelve los mensajes 5, 6, 7 y 8.
    return messages[-max_messages:]


def summarize_history(client: Anthropic, messages: list[dict[str, str]]) -> str:
    """Estrategia 2 (resumir): condensa la parte vieja de la conversación."""
    # Convierte la lista de mensajes en un solo texto, una línea por mensaje:
    #   user: Estoy creando un chatbot...
    #   assistant: Perfecto...
    # La parte "f'{m['role']}: {m['content']}' for m in messages" recorre cada
    # mensaje y arma su línea; "\n".join(...) las une con saltos de línea.
    transcript = "\n".join(f"{m['role']}: {m['content']}" for m in messages)

    # Llamada aparte solo para resumir: Claude recibe la conversación vieja
    # como si fuera un documento y devuelve un resumen corto.
    response = client.messages.create(
        model=MODEL,
        max_tokens=300,  # Estrategia 3: un tope para que el resumen sea corto.
        system="Resume la conversación en máximo 5 viñetas. Conserva decisiones, datos y requisitos.",
        messages=[{"role": "user", "content": transcript}],
    )

    # La respuesta llega como una lista de bloques. Esta línea se queda solo con
    # los bloques de texto y los une en un único string.
    # Es la versión corta de: recorrer response.content, y si block.type == "text",
    # ir sumando block.text.
    return "".join(block.text for block in response.content if block.type == "text")


def count_input_tokens(client: Anthropic, messages: list[dict[str, str]], system: str | None = None) -> int:
    """Cuenta los tokens de entrada sin generar respuesta (no llama al modelo)."""
    # "str | None = None" significa: system puede ser un texto o no venir.
    # Solo agregamos "system" a los argumentos si viene, porque la API no
    # acepta un system vacío.
    kwargs = {"system": system} if system else {}

    # count_tokens mide cuántos tokens ocuparía la petición, sin que Claude
    # genere ninguna respuesta. "**kwargs" desempaca el diccionario como
    # argumentos: si kwargs = {"system": "..."}, equivale a escribir system="...".
    return client.messages.count_tokens(model=MODEL, messages=messages, **kwargs).input_tokens


def main() -> None:
    """Responder con un historial controlado: resumen de lo viejo + mensajes recientes."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    # TODO 3: enviar el mensaje con el contexto bajo control.
    history = [
        {"role": "user", "content": "Estoy creando un chatbot de soporte técnico para una tienda de pisos."},
        {"role": "assistant", "content": "Perfecto. Lo enfocaremos en respuestas claras y cortas."},
        {"role": "user", "content": "El bot debe escalar a un asesor humano los casos urgentes."},
        {"role": "assistant", "content": "Entendido: definiremos qué cuenta como urgente y cómo escalar."},
        {"role": "user", "content": "Urgente es cualquier reclamo por instalación defectuosa."},
        {"role": "assistant", "content": "Bien. Esos casos irán directo a un asesor con prioridad alta."},
        {"role": "user", "content": "Además debe responder solo en horario de 8am a 6pm."},
        {"role": "assistant", "content": "Anotado: fuera de ese horario dejará un mensaje de espera."},
    ]
    question = {"role": "user", "content": "¿Qué decisiones importantes debo recordar?"}

    # Partimos el historial en dos:
    # history[:-4] = todo MENOS los últimos 4 -> mensajes 1 a 4 (los viejos).
    # keep_recent_messages(history) = los últimos 4 -> mensajes 5 a 8 (los recientes).
    old_messages = history[:-MAX_RECENT_MESSAGES]
    recent_messages = keep_recent_messages(history)

    # Primera llamada a la API: resumir lo viejo.
    summary = summarize_history(client, old_messages)

    # El resumen va en el system prompt: así no se repiten mensajes ni se rompe
    # la alternancia user/assistant. El "\n" es un salto de línea.
    system = f"Contexto resumido de la conversación anterior:\n{summary}"

    # Sumar dos listas con "+" las une: los 4 mensajes recientes y, al final,
    # la pregunta nueva. Queda: user, assistant, user, assistant, user.
    controlled = recent_messages + [question]

    # Segunda llamada a la API: responder con el contexto controlado.
    response = client.messages.create(
        model=MODEL,
        max_tokens=500,  # Estrategia 3: la salida es la parte más cara.
        system=system,
        messages=controlled,
    )

    # TODO 4: imprimir la respuesta de Claude en la terminal.
    print("Respuesta:")
    print("".join(block.text for block in response.content if block.type == "text"))

    # Comparación: cuántos tokens habría costado enviar todo el historial.
    # history + [question] = los 8 mensajes completos más la pregunta.
    full_tokens = count_input_tokens(client, history + [question])

    # response.usage trae lo que realmente se cobró en la segunda llamada.
    # Ojo: no incluye la primera llamada (la del resumen), que se cobra aparte.
    print("\n--- Consumo ---")
    print(f"Historial completo (sin control): {full_tokens} tokens de entrada")
    print(f"Historial controlado (enviado):   {response.usage.input_tokens} tokens de entrada")
    print(f"Tokens de salida:                 {response.usage.output_tokens}")


if __name__ == "__main__":
    main()
