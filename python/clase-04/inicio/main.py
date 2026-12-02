"""Clase 04 - inicio: Streaming de respuestas en tiempo real.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.
"""

# --- Imports: traer herramientas que el programa va a usar ---
# os: permite leer variables de entorno del sistema (como la API key).
import os
# time: permite medir cuántos segundos pasan entre dos momentos.
import time

# Anthropic: la clase del SDK oficial que sabe hablar con la API de Claude.
from anthropic import Anthropic
# load_dotenv: lee el archivo .env y carga sus variables (tu API key) en el entorno.
from dotenv import load_dotenv

# --- Constantes: valores fijos que usamos en todo el archivo ---
# Por convención se escriben en MAYÚSCULAS para indicar que no cambian.
# Usamos Haiku 5.5 en lugar del claude-sonnet-4-6 del material original:
# cuesta $0.10 / $0.50 por millón de tokens (entrada / salida), 30 veces menos.
MODEL = "claude-haiku-5-5"
# Precio de UN token. 1_000_000 es un millón; los "_" solo hacen el número
# más fácil de leer, Python los ignora.
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000


# "def main() -> None:" define una función llamada main.
# "-> None" indica que no devuelve ningún valor: solo hace cosas (imprimir).
def main() -> None:
    """Imprime la respuesta de Claude a medida que llega (streaming)."""
    # Carga las variables del archivo .env en el entorno.
    load_dotenv()
    # Lee la variable ANTHROPIC_API_KEY. Si no existe, devuelve None (vacío).
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    # "if not api_key" es verdadero si la clave está vacía o no existe.
    # raise SystemExit detiene el programa y muestra el mensaje.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente de Anthropic.
    # El cliente es el objeto que usamos para hacer todas las llamadas a Claude.
    client = Anthropic(api_key=api_key)

    # TODO 3: enviar el mensaje en modo streaming.
    # time.perf_counter() devuelve un reloj en segundos de alta precisión.
    # Guardamos el momento de inicio para medir cuánto tarda en aparecer el
    # primer pedazo de texto y cuánto tarda la respuesta completa.
    start = time.perf_counter()
    # Empieza vacío (None); se llena cuando llegue el primer pedazo de texto.
    first_chunk_at = None

    # "with ... as stream:" abre la conexión con la API y la cierra sola al
    # terminar el bloque, aunque ocurra un error en medio.
    # A diferencia de messages.create(), messages.stream() no espera la
    # respuesta completa: la va entregando por partes.
    with client.messages.stream(
        model=MODEL,
        # Tope de tokens que puede escribir Claude en la respuesta.
        max_tokens=500,
        # Haiku 5.5 "piensa" antes de responder por defecto y esos tokens se
        # cobran como salida. Para este ejercicio no hace falta: lo apagamos.
        thinking={"type": "disabled"},
        # La conversación: un solo mensaje del usuario.
        messages=[{"role": "user", "content": "Explícame streaming en Claude API con una analogía."}],
    ) as stream:
        # TODO 4: imprimir la respuesta en la terminal a medida que llega.
        # stream.text_stream entrega el texto en pedacitos (pocas palabras cada vez).
        # El "for" se repite una vez por cada pedacito que llega.
        for text in stream.text_stream:
            # Solo la primera vez (cuando todavía está vacío) guardamos cuántos
            # segundos pasaron desde el inicio: ese es el "tiempo al primer texto".
            if first_chunk_at is None:
                first_chunk_at = time.perf_counter() - start
            # end="" evita el salto de línea, para que los pedazos se peguen.
            # flush=True obliga a mostrar el pedazo YA; sin esto, Python lo
            # guardaría en memoria y lo mostraría todo junto al final.
            print(text, end="", flush=True)

        # Cuando termina el streaming, get_final_message() devuelve el mensaje
        # completo, igual que messages.create(), incluyendo usage (los tokens).
        final_message = stream.get_final_message()

    # Restamos el momento de inicio al momento actual = segundos totales.
    total_time = time.perf_counter() - start
    print()  # Salto de línea final, porque el texto se imprimió sin saltos.

    # usage trae cuántos tokens se usaron: los que enviamos (entrada)
    # y los que escribió Claude (salida).
    entrada = final_message.usage.input_tokens
    salida = final_message.usage.output_tokens
    # Costo = tokens de entrada × precio de entrada + tokens de salida × precio de salida.
    costo = entrada * PRICE_INPUT + salida * PRICE_OUTPUT

    # Las f-strings (f"...") permiten meter variables dentro del texto con {}.
    # "\n" al inicio agrega una línea en blanco para separar secciones.
    print("\n--- Tiempos ---")
    # ":.2f" formatea el número con 2 decimales (ej: 0.8734 -> 0.87).
    # "is not None" comprueba que sí llegó al menos un pedazo de texto.
    if first_chunk_at is not None:
        print(f"Primer texto visible en: {first_chunk_at:.2f} s")
    print(f"Respuesta completa en:   {total_time:.2f} s")

    print("\n--- Consumo ---")
    print(f"Tokens de entrada: {entrada}")
    print(f"Tokens de salida:  {salida}")
    # ":.6f" muestra 6 decimales, porque el costo es una fracción muy pequeña.
    print(f"Costo aproximado:  ${costo:.6f} USD")


# Esta condición es verdadera solo cuando ejecutas este archivo directamente
# (python main.py). Si otro archivo lo importa, main() no se ejecuta solo.
if __name__ == "__main__":
    main()
