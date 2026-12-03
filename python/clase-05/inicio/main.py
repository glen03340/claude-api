"""Clase 05 - inicio: Construye el chatbot con interfaz de terminal.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.
"""

# Permite escribir tipos como "list[dict[str, str]]" en cualquier Python 3.
from __future__ import annotations

# --- Imports: herramientas que vamos a usar ---
# json: convierte listas/diccionarios de Python a texto JSON y viceversa (para guardar el historial).
import json
# os: lee variables de entorno, como la API key.
import os
# Path: representa rutas de archivos y permite leerlos/escribirlos fácilmente.
from pathlib import Path

# anthropic: el SDK completo; lo importamos entero para usar sus tipos de error
# (anthropic.RateLimitError, anthropic.APIConnectionError, etc.).
import anthropic
from anthropic import Anthropic
from dotenv import load_dotenv

# --- Constantes ---
# Haiku 5.5: $0.10 / $0.50 por millón de tokens (entrada / salida).
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000

# Path(__file__) es la ruta de ESTE archivo; .parent es su carpeta.
# Así history.json se guarda junto a este script, sin importar desde dónde lo ejecutes.
# (history.json está en .gitignore: tus conversaciones no se suben a GitHub.)
HISTORY_PATH = Path(__file__).parent / "history.json"

# Cuántos mensajes recientes se envían a Claude como máximo (clase 3: controlar contexto).
MAX_CONTEXT_MESSAGES = 12

# Nombre que aparece en la terminal antes de cada respuesta (antes decía "Claude: ").
ASSISTANT_NAME = "Laura"

# Saludo con el que Laura se presenta al empezar una conversación nueva.
# Es texto fijo escrito por nosotros, no una respuesta de Claude: por eso no
# gasta tokens ni llama a la API.
GREETING = (
    f"{ASSISTANT_NAME}: ¡Hola! Soy {ASSISTANT_NAME}, asesora comercial de Inmobiliaria Andes en Bogotá. "
    "Te ayudo a encontrar apartamento o casa para comprar o arrendar. ¿Qué estás buscando?"
)

# Texto que se muestra al iniciar. Las comillas triples permiten escribir varias líneas.
WELCOME = """Chatbot listo. Escribe tu mensaje y presiona Enter.
Comandos:  /salir (o salir)  -> terminar
           /reset (o reset)  -> borrar el historial"""


def load_history() -> list[dict[str, str]]:
    """Lee el historial guardado en history.json (si existe)."""
    # Si el archivo no existe (primera vez), empezamos con una lista vacía.
    if not HISTORY_PATH.exists():
        return []
    try:
        # read_text lee todo el archivo como texto; json.loads lo convierte en lista de Python.
        return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        # Si el archivo está dañado (por ejemplo, lo editaste a mano y quedó mal),
        # no dejamos que el programa se caiga: avisamos y empezamos de cero.
        print("Aviso: history.json estaba dañado; se empieza una conversación nueva.")
        return []


def save_history(messages: list[dict[str, str]]) -> None:
    """Guarda el historial completo en history.json."""
    # json.dumps convierte la lista en texto JSON:
    #   indent=2 lo deja ordenado y legible si abres el archivo.
    #   ensure_ascii=False guarda tildes y ñ tal cual (si no, quedarían como ñ).
    HISTORY_PATH.write_text(json.dumps(messages, indent=2, ensure_ascii=False), encoding="utf-8")


def keep_recent_messages(messages: list[dict[str, str]], max_messages: int = MAX_CONTEXT_MESSAGES) -> list[dict[str, str]]:
    """Recorta el historial a los últimos mensajes, empezando SIEMPRE por uno del usuario.

    La API exige que el primer mensaje sea del rol "user". Si el recorte
    quedara empezando con "assistant", la API respondería con un error.
    """
    # messages[-12:] = los últimos 12 mensajes (índice negativo = contar desde el final).
    recent = messages[-max_messages:]
    # Mientras la lista tenga mensajes y el primero sea de "assistant", lo quitamos.
    # recent[1:] significa "todos menos el primero".
    while recent and recent[0]["role"] != "user":
        recent = recent[1:]
    return recent


def stream_claude_response(client: Anthropic, messages: list[dict[str, str]]) -> tuple[str, int, int]:
    """Envía la conversación a Claude, imprime la respuesta en streaming y la devuelve.

    Devuelve una "tupla" (varios valores juntos): (texto, tokens_entrada, tokens_salida).
    """
    with client.messages.stream(
        model=MODEL,
        max_tokens=700,
        # Sin "pensamiento": no pagamos tokens extra que no necesitamos aquí.
        thinking={"type": "disabled"},
        # El "system" define el ROL del chatbot: quién es, cómo habla y qué límites tiene.
        # Claude lo lee en cada turno (y se cobra como tokens de entrada cada vez).
        # Los paréntesis permiten escribir un texto largo en varias líneas:
        # Python une automáticamente las frases en un solo string.
        system=(
            # Identidad: nombre y empresa.
            "Eres Laura, asesora comercial de Inmobiliaria Andes en Bogotá. "
            # Qué hace: delimita su trabajo.
            "Ayudas a clientes a encontrar apartamentos y casas para comprar o arrendar. "
            # Tono y largo: respuestas cortas = menos tokens de salida.
            "Habla en español, con tono cercano y profesional, y respuestas cortas. "
            # Primera persona: sin esto, el modelo decía "Laura tomó nota" o
            # "como Laura, asesora de...", y sonaba impersonal.
            "Habla siempre en primera persona, como en una conversación real "
            "(\"anoté tu presupuesto\", \"te ayudo con eso\"). "
            "No hables de ti misma en tercera persona (nada de \"Laura tomó nota\"), "
            "y no repitas tu cargo ni el nombre de la empresa en cada respuesta. "
            # Presentación: el nombre solo se usa cuando el cliente pregunta quién es.
            "Si el cliente te pregunta quién eres o con quién habla, preséntate en primera "
            "persona con tu nombre y la empresa (\"Soy Laura, asesora de Inmobiliaria Andes\"). "
            # El saludo inicial lo imprime el programa, así que no hace falta repetirlo.
            "Ya te presentaste al inicio del chat: no vuelvas a presentarte si no te lo piden. "
            # Qué preguntar: guía la conversación para calificar al cliente.
            "Pregunta siempre: presupuesto, zona y número de habitaciones. "
            # Límites: qué hacer si se sale del tema.
            "Si te preguntan algo que no tiene que ver con inmuebles, responde amablemente "
            "que solo puedes ayudar con temas inmobiliarios. "
            # Seguridad: evita que invente datos.
            "Nunca inventes precios exactos: da rangos y ofrece agendar una visita."
        ),
        # Solo enviamos los mensajes recientes, no todo el historial.
        messages=keep_recent_messages(messages),
    ) as stream:
        # Imprime cada pedacito apenas llega (clase 4).
        for text in stream.text_stream:
            print(text, end="", flush=True)
        # Al terminar, pedimos el mensaje completo para tener el texto y el consumo.
        final_message = stream.get_final_message()

    print()  # Salto de línea al final de la respuesta.

    # Une los bloques de texto de la respuesta en un solo string.
    assistant_text = "".join(block.text for block in final_message.content if block.type == "text")
    return assistant_text, final_message.usage.input_tokens, final_message.usage.output_tokens


def main() -> None:
    """Bucle principal del chatbot: preguntar, responder, guardar, repetir."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    # Recuperamos la conversación anterior (si la hay) para que Claude la "recuerde".
    messages = load_history()
    print(WELCOME)
    if messages:
        # len() cuenta cuántos elementos tiene la lista.
        print(f"(Se cargaron {len(messages)} mensajes de la conversación anterior.)")
    # Laura se presenta SIEMPRE al abrir el chat, haya historial o no.
    # (Antes solo lo hacía sin historial, y al reabrir el chat no se presentaba.)
    print(f"\n{GREETING}")

    # Acumulamos el costo de toda la sesión para mostrarlo al salir.
    session_cost = 0.0

    # TODO 3: conversación en bucle.
    # "while True" repite para siempre; salimos con "break" cuando el usuario escribe /salir.
    while True:
        try:
            # input() espera a que escribas algo y presiones Enter.
            # .strip() quita espacios y saltos de línea al inicio y al final.
            user_input = input("\nTú: ").strip()
        except (KeyboardInterrupt, EOFError):
            # Ctrl+C o cerrar la entrada: salimos de forma ordenada en vez de mostrar un error.
            print()
            break

        # --- Comandos especiales ---
        # .lower() pasa el texto a minúsculas, así "Salir", "SALIR" y "/salir" funcionan igual.
        # "in (...)" comprueba si el texto es alguna de las opciones de la lista.
        if user_input.lower() in ("/salir", "salir"):
            break
        if user_input.lower() in ("/reset", "reset"):
            messages = []
            save_history(messages)
            print("Historial reiniciado.")
            # Después de borrar el historial empieza una conversación nueva: se presenta otra vez.
            print(f"\n{GREETING}")
            # "continue" salta al inicio del bucle: vuelve a preguntar.
            continue
        # Si solo presionaste Enter sin escribir nada, volvemos a preguntar.
        if not user_input:
            continue

        # Agregamos tu mensaje al historial.
        messages.append({"role": "user", "content": user_input})
        # Muestra "Laura: " antes de la respuesta, sin salto de línea.
        print(f"{ASSISTANT_NAME}: ", end="", flush=True)

        # TODO 4: pedir la respuesta e imprimirla, manejando los errores.
        # "try/except" intenta algo y, si falla, ejecuta el bloque "except" en vez de cerrarse.
        # Los errores se revisan del más específico al más general.
        try:
            assistant_text, tokens_in, tokens_out = stream_claude_response(client, messages)
        except anthropic.AuthenticationError:
            print("\nError: la API key no es válida. Revisa tu archivo .env.")
            messages.pop()  # .pop() quita el último elemento: tu mensaje, que no tuvo respuesta.
            continue
        except anthropic.RateLimitError:
            print("\nError: demasiadas solicitudes seguidas. Espera unos segundos e intenta de nuevo.")
            messages.pop()
            continue
        except anthropic.APIConnectionError:
            print("\nError: no hay conexión con la API. Revisa tu internet.")
            messages.pop()
            continue
        except anthropic.APIStatusError as error:
            # Cualquier otro error de la API (por ejemplo, sin créditos).
            # error.status_code es el código HTTP; error.message el detalle.
            print(f"\nError de la API ({error.status_code}): {error.message}")
            messages.pop()
            continue

        # Si todo salió bien: guardamos la respuesta y el historial en el archivo.
        messages.append({"role": "assistant", "content": assistant_text})
        save_history(messages)

        # Consumo de este turno. Fíjate cómo los tokens de entrada crecen con cada
        # turno: el historial se reenvía entero (hasta el límite de 12 mensajes).
        turn_cost = tokens_in * PRICE_INPUT + tokens_out * PRICE_OUTPUT
        session_cost += turn_cost  # "+=" suma y guarda: session_cost = session_cost + turn_cost
        print(f"[tokens: {tokens_in} entrada / {tokens_out} salida · ${turn_cost:.6f}]")

    print(f"\nHasta luego. Costo de esta sesión: ${session_cost:.6f} USD")


# Solo se ejecuta cuando corres este archivo directamente (python main.py).
if __name__ == "__main__":
    main()
