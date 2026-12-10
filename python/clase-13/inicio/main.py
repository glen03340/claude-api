"""Clase 13 - inicio: Prompt caching: reduce costos hasta un 90%.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.

Caso práctico: el asistente de "Pisos Modulares Andes" (empresa ficticia)
tiene un catálogo largo en el system prompt. Ese texto se envía en CADA
llamada. Con prompt caching, se cobra completo solo la primera vez.

Corremos la MISMA conversación tres veces y comparamos el costo:
  A. sin caché
  B. con caché
  C. con caché "roto" a propósito (la hora exacta al inicio del system)

Uso:
    python python/clase-13/inicio/main.py
"""

from __future__ import annotations

# --- Imports ---
import json 
import os
from datetime import date, datetime

from anthropic import Anthropic
from dotenv import load_dotenv

# --- Constantes ---
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000
# Precios del caché, relativos al precio de entrada:
CACHE_WRITE_MULT = 1.25  # Escribir en caché (TTL de 5 minutos) cuesta 1,25 veces.
CACHE_READ_MULT = 0.10   # Leer del caché cuesta 0,1 veces (90% menos).

PRECIO_M2 = {
    "garaje": 85_000, "cancha": 95_000, "piscina": 120_000, "gimnasio": 90_000,
    "terraza": 80_000, "bodega": 75_000, "taller": 85_000,
}
INSTALACION_M2 = 15_000

# --- Catálogo FICTICIO (el texto largo y estable que vale la pena cachear) ---
# Para Haiku 5.5, el caché solo funciona si el prefijo marcado tiene al menos
# 512 tokens. Este catálogo tiene bastante más, como un caso real.
CATALOGO = """
Eres el asistente de Pisos Modulares Andes, empresa FICTICIA que vende e instala pisos modulares
en Colombia. Responde en español, trata siempre de tú, en primera persona, de forma breve y amable.
Usa la herramienta cotizar_piso para cualquier precio; nunca calcules precios de memoria.

== LÍNEAS DE PRODUCTO ==
1. Línea Garaje Pro: losetas de polipropileno de alta resistencia, 40 x 40 cm, 18 mm de espesor.
   Soportan vehículos de hasta 3,5 toneladas. Resistentes a aceite, gasolina, líquido de frenos y
   sal. Superficie texturizada antideslizante. Colores: gris grafito, negro, rojo, azul y amarillo.
   Ideal para garajes residenciales, talleres, concesionarios, autolavados y zonas de detailing.
   Permiten el drenaje del agua por debajo, por lo que el piso se seca rápido.
2. Línea Cancha Multiuso: losetas de 25 x 25 cm con suspensión que reduce el impacto en las
   articulaciones. Certificadas para baloncesto, microfútbol, voleibol y patinaje recreativo.
   Se pueden demarcar con líneas de juego del color que el cliente elija. Uso interior y exterior,
   con protección UV para que no se decoloren al sol. Garantía de 8 años en uso exterior.
3. Línea Acuática: losetas perforadas de 30 x 30 cm para bordes de piscina, duchas, vestieres,
   spas y zonas húmedas. Antideslizantes en mojado, antibacterianas y resistentes al cloro.
   El agua drena por las perforaciones, por lo que no se forman charcos. Colores: arena, azul
   claro, gris y blanco.
4. Línea Gimnasio: losetas de caucho reciclado de 50 x 50 cm y 20 mm de espesor. Absorben el
   impacto de pesas de hasta 50 kg y reducen el ruido. Se pueden combinar con zonas de césped
   sintético para entrenamiento funcional.
5. Línea Terraza: losetas tipo deck con acabado de madera (sin ser madera), resistentes a la
   lluvia y al sol. No necesitan barniz ni mantenimiento especial. Se instalan sobre cualquier
   superficie plana sin pegantes, por lo que sirven para apartamentos arrendados.
6. Línea Bodega: losetas de alto tráfico para estibadores manuales y montacargas eléctricos
   livianos. Disponibles en colores de demarcación (amarillo y negro) para señalizar pasillos.

== INSTALACIÓN ==
- La instalación se hace por encaje (clic), sin pegantes ni obra. Un garaje de 40 m² se instala
  en medio día.
- Requisito: la superficie debe estar nivelada. Si hay desniveles mayores a 5 mm por metro,
  se cotiza aparte una nivelación previa.
- El precio de instalación es por metro cuadrado e incluye mano de obra, transporte dentro del
  perímetro urbano y retiro de los residuos del empaque.
- Fuera del perímetro urbano se cobra transporte adicional según la distancia.

== VISITAS DE MEDICIÓN ==
- La visita de medición no tiene costo en Bogotá, Medellín, Cali y sus áreas metropolitanas.
- En otras ciudades la visita tiene un costo que se descuenta si el cliente compra.
- Los asesores no hacen visitas los lunes (capacitación) ni los fines de semana.
- El precio final se confirma después de la visita, porque depende de los desniveles, los cortes
  y los remates en esquinas, columnas y rejillas.

== GARANTÍA Y DEVOLUCIONES ==
- Garantía de 10 años en las líneas Garaje Pro, Gimnasio y Bodega por defectos de fabricación.
- Garantía de 8 años en Cancha Multiuso y de 5 años en Acuática y Terraza.
- La garantía no cubre daños por objetos cortantes, quemaduras o químicos no listados.
- Las losetas sobrantes sin abrir se pueden devolver dentro de los 30 días siguientes a la entrega.

== PAGOS ==
- Se paga un anticipo del 50% para programar la instalación y el saldo al terminar.
- Medios de pago: transferencia bancaria, tarjeta de crédito y débito. No se reciben pagos en
  efectivo en obra.
- No hay descuentos automáticos. Los proyectos de más de 300 m² los revisa un asesor comercial,
  que puede ofrecer condiciones especiales.

== PREGUNTAS FRECUENTES ==
- ¿Se pueden mover las losetas? Sí. Se desmontan y se vuelven a instalar en otro lugar.
- ¿Se pueden lavar con hidrolavadora? Sí, en todas las líneas, a una distancia mínima de 30 cm.
- ¿Hacen ruido al caminar? Las líneas Gimnasio y Cancha casi no hacen ruido; la Garaje Pro hace
  un poco de ruido con tacones.
- ¿Sirven en clima frío o caliente? Sí, de -10 °C a 60 °C.
- ¿Tienen muestras? Sí. Se envían hasta 3 losetas de muestra gratis en las ciudades principales.
- ¿Cuánto tarda la entrega? Entre 5 y 10 días hábiles después del anticipo, según el inventario.

== REGLAS ==
- No inventes precios, colores ni plazos que no estén en este catálogo o en la herramienta.
- No prometas descuentos. Si piden uno, explica que un asesor revisa proyectos grandes.
- Si te preguntan algo que no está aquí, dilo con honestidad y ofrece que un asesor lo contacte.
"""

TOOLS = [
    {
        "name": "cotizar_piso",
        "description": "Calcula el precio aproximado de piso para UN espacio. Úsala para cualquier precio.",
        "input_schema": {
            "type": "object",
            "properties": {
                "tipo_espacio": {"type": "string", "enum": list(PRECIO_M2)},
                "area_m2": {"type": "number", "description": "Área en m². Si da medidas (5x8), multiplícalas."},
            },
            "required": ["tipo_espacio", "area_m2"],
        },
    },
]

# La conversación de prueba: 4 turnos del cliente (inventados).
CONVERSATION = [
    "Hola, ¿qué piso me recomiendan para un garaje donde también lavo el carro?",
    "¿Cuánto me sale para 5x8 metros?",
    "¿Y qué garantía tiene? ¿La visita de medición la cobran en Bogotá?",
    "Si me sobran losetas, ¿las puedo devolver?",
]


def cotizar_piso(tipo_espacio: str, area_m2: float) -> dict[str, object]:
    total = (PRECIO_M2[tipo_espacio] + INSTALACION_M2) * area_m2
    return {"tipo_espacio": tipo_espacio, "area_m2": area_m2, "total_aproximado": round(total), "moneda": "COP"}


def build_system(mode: str) -> list[dict[str, object]]:
    """Arma el system según el modo del experimento.

    El system puede ser una LISTA de bloques de texto. Eso permite marcar con
    cache_control solo el bloque estable (el catálogo) y dejar aparte lo que cambia.
    """
    today = f"Hoy es {date.today().isoformat()}."
    if mode == "sin_cache":
        # Sin cache_control: todo se cobra completo en cada llamada.
        return [{"type": "text", "text": CATALOGO}, {"type": "text", "text": today}]
    if mode == "con_cache":
        return [
            # cache_control marca un "punto de corte": todo lo que va ANTES
            # (las tools y este bloque) se guarda en caché.
            {"type": "text", "text": CATALOGO, "cache_control": {"type": "ephemeral"}},
            # Lo variable va DESPUÉS del punto de corte, para no romper el caché.
            {"type": "text", "text": today},
        ]
    # mode == "cache_roto": el ERROR típico. La hora exacta (con segundos) va al
    # INICIO del bloque cacheado, así que el prefijo cambia en cada llamada.
    # strftime("%H:%M:%S") da la hora como "14:05:33".
    now = datetime.now().strftime("%H:%M:%S.%f")
    return [{"type": "text", "text": f"Hora exacta: {now}.\n{CATALOGO}", "cache_control": {"type": "ephemeral"}}]


def call_cost(usage) -> float:
    """Costo de UNA llamada, separando entrada normal, escritura y lectura de caché."""
    # "or 0" porque estos campos pueden venir como None si no hubo caché.
    written = usage.cache_creation_input_tokens or 0
    read = usage.cache_read_input_tokens or 0
    return (
        usage.input_tokens * PRICE_INPUT              # entrada sin caché (precio completo)
        + written * PRICE_INPUT * CACHE_WRITE_MULT     # se guardó en caché (un poco más caro)
        + read * PRICE_INPUT * CACHE_READ_MULT         # se leyó del caché (90% más barato)
        + usage.output_tokens * PRICE_OUTPUT
    )


def run_conversation(client: Anthropic, mode: str) -> dict[str, float]:
    """Corre la conversación completa en un modo y devuelve los totales."""
    print(f"\n{'=' * 70}\nModo: {mode}")
    # Encabezados alineados: ">8" alinea a la derecha en 8 espacios.
    print(f"{'turno':<7}{'entrada':>9}{'escritos':>10}{'leídos':>9}{'salida':>8}{'costo USD':>12}")
    messages: list[dict[str, object]] = []
    totals = {"input": 0, "written": 0, "read": 0, "output": 0, "cost": 0.0}

    for turn, user_text in enumerate(CONVERSATION, start=1):
        messages.append({"role": "user", "content": user_text})
        # Un turno puede tener varias llamadas si Claude usa la herramienta.
        for _ in range(3):
            response = client.messages.create(
                model=MODEL,
                max_tokens=600,
                thinking={"type": "disabled"},
                system=build_system(mode),
                tools=TOOLS,
                messages=messages,
            )
            u = response.usage
            totals["input"] += u.input_tokens
            totals["written"] += u.cache_creation_input_tokens or 0
            totals["read"] += u.cache_read_input_tokens or 0
            totals["output"] += u.output_tokens
            cost = call_cost(u)
            totals["cost"] += cost
            print(f"{turn:<7}{u.input_tokens:>9}{u.cache_creation_input_tokens or 0:>10}"
                  f"{u.cache_read_input_tokens or 0:>9}{u.output_tokens:>8}{cost:>12.6f}")

            messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason != "tool_use":
                break
            # Ejecutamos la herramienta (clase 10) y devolvemos el resultado.
            results = []
            for block in response.content:
                if block.type == "tool_use":
                    result = cotizar_piso(**block.input)
                    results.append({"type": "tool_result", "tool_use_id": block.id,
                                    "content": json.dumps(result, ensure_ascii=False)})
            messages.append({"role": "user", "content": results})

    # Mostramos la última respuesta, para comprobar que el asistente funciona igual.
    last = "".join(b.text for b in response.content if b.type == "text")
    print(f"Última respuesta: {last[:160]}{'…' if len(last) > 160 else ''}")
    return totals


def main() -> None:
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar la API key.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente.
    client = Anthropic(api_key=api_key)

    # Antes de gastar: count_tokens dice cuánto mide el catálogo (no llama al modelo).
    catalog_tokens = client.messages.count_tokens(
        model=MODEL, system=CATALOGO, tools=TOOLS, messages=[{"role": "user", "content": "hola"}],
    ).input_tokens
    print(f"Tamaño de tools + catálogo + 'hola': {catalog_tokens} tokens (mínimo para cachear en Haiku 5.5: 512)")

    # TODO 3: correr la misma conversación en los tres modos.
    results = {mode: run_conversation(client, mode) for mode in ("sin_cache", "con_cache", "cache_roto")}

    # TODO 4: comparar.
    print(f"\n{'=' * 70}\nCOMPARACIÓN")
    base = results["sin_cache"]["cost"]
    for mode, t in results.items():
        # Ahorro en porcentaje frente al modo sin caché.
        saving = (1 - t["cost"] / base) * 100 if base else 0
        print(f"{mode:<11} costo ${t['cost']:.6f}  ·  leídos del caché: {t['read']:>6}  ·  ahorro: {saving:5.1f}%")


if __name__ == "__main__":
    main()
