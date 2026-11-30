"""Clase 01 - inicio: Quickstart: tu primera llamada a Claude API.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.
"""

import os

from anthropic import Anthropic
from dotenv import load_dotenv

MODEL = "claude-sonnet-4-6"


def main() -> None:
    """Primera llamada a Claude API."""
    # Carga las variables del archivo .env (si existe) en el entorno.
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    # TODO 3: enviar el mensaje principal de esta clase.
    message = client.messages.create(
        model=MODEL,
        max_tokens=300,
        system="Responde como un mentor breve y práctico de Python.",
        messages=[{"role": "user", "content": "Dame 3 ideas para practicar Claude API."}],
    )

    # TODO 4: imprimir la respuesta de Claude en la terminal.
    # message.content es una lista de bloques; solo imprimimos los de texto.
    for block in message.content:
        if block.type == "text":
            print(block.text)

    # Extra: cuántos tokens consumió esta llamada y cuánto costó.
    # Precios de claude-sonnet-4-6: $3 por millón de tokens de entrada, $15 por millón de salida.
    entrada = message.usage.input_tokens
    salida = message.usage.output_tokens
    costo = entrada * 3 / 1_000_000 + salida * 15 / 1_000_000
    print("\n--- Consumo ---")
    print(f"Tokens de entrada: {entrada}")
    print(f"Tokens de salida:  {salida}")
    print(f"Costo aproximado:  ${costo:.6f} USD")


if __name__ == "__main__":
    main()
