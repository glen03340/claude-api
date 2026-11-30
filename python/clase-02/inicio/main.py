"""Clase 02 - inicio: Conversaciones multi-turn: el array de messages.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.
"""

import os

from anthropic import Anthropic
from dotenv import load_dotenv

MODEL = "claude-sonnet-4-6"


def main() -> None:
    """Conversación multi-turn: el cliente guarda y reenvía el historial."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    # TODO 3: enviar la conversación completa.
    # La API no guarda memoria entre llamadas: el historial vive en esta lista
    # y se reenvía entero cada vez. Los roles alternan user -> assistant -> user.
    messages = [
        {"role": "user", "content": "Mi proyecto será un chatbot para recetas."},
        {"role": "assistant", "content": "Perfecto. Puedo ayudarte con ingredientes y pasos."},
        {"role": "user", "content": "Recuérdame cuál era mi proyecto y sugiere el primer feature."},
    ]

    response = client.messages.create(model=MODEL, max_tokens=400, messages=messages)

    # TODO 4: imprimir la respuesta de Claude en la terminal.
    for block in response.content:
        if block.type == "text":
            print(block.text)

    # Extra: el historial completo cuenta como tokens de entrada en cada llamada.
    entrada = response.usage.input_tokens
    salida = response.usage.output_tokens
    costo = entrada * 3 / 1_000_000 + salida * 15 / 1_000_000
    print("\n--- Consumo ---")
    print(f"Tokens de entrada: {entrada}")
    print(f"Tokens de salida:  {salida}")
    print(f"Costo aproximado:  ${costo:.6f} USD")


if __name__ == "__main__":
    main()
