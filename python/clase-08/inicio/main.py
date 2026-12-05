"""Clase 08 - inicio: Prompt engineering para extracción de datos.

Este archivo es el punto de partida de la clase. Está lleno de pistas y
TODOs para que el estudiante escriba el código durante la explicación.

Caso práctico: "Pisos Modulares Andes" (empresa ficticia) recibe mensajes de
WhatsApp de clientes y queremos convertirlos en datos de un lead para el CRM.
Comparamos un prompt DÉBIL contra uno ROBUSTO con los mismos mensajes.
Todos los mensajes son inventados: no hay datos de clientes reales.

Uso:
    python python/clase-08/inicio/main.py
"""

# Permite escribir tipos como "str | None" en cualquier Python 3.
from __future__ import annotations

# --- Imports ---
# csv: escribe archivos .csv (tablas de texto que abre Excel o Google Sheets).
import csv
import os
from pathlib import Path
# Literal: permite decir "este campo solo puede tomar ESTOS valores".
from typing import Literal

from anthropic import Anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, Field

# gspread: librería para leer y escribir en Google Sheets desde Python.
import gspread

# --- Constantes ---
MODEL = "claude-haiku-5-5"
PRICE_INPUT = 0.10 / 1_000_000
PRICE_OUTPUT = 0.50 / 1_000_000

# Carpeta donde se guarda el CSV con los resultados (queda fuera de git).
OUTPUT_DIR = Path(__file__).parent / "salida"
OUTPUT_CSV = OUTPUT_DIR / "leads.csv"

# Encabezados de la hoja de Google, en el mismo orden que las columnas.
SHEET_HEADERS = [
    "Mensaje", "Contacto", "Tipo de espacio", "Área (m²)", "Área aproximada",
    "Ubicación", "Presupuesto (COP)", "Interés", "Datos faltantes", "Notas",
]


# --- Modelo de datos del lead (lo que queremos guardar en el CRM) ---
class Lead(BaseModel):
    """Datos de un cliente potencial, sacados de su mensaje de WhatsApp."""
    nombre_contacto: str | None = Field(default=None, description="Nombre de la persona si lo dice")
    # Literal[...] = solo se aceptan estas opciones. Así no aparecen variantes
    # como "Garage", "parqueadero", "garaje cubierto"... que ensucian el CRM.
    tipo_espacio: Literal[
        "garaje", "cancha", "piscina", "gimnasio", "terraza", "bodega", "taller", "otro"
    ] | None = None
    area_m2: float | None = Field(default=None, description="Área en metros cuadrados, como número")
    area_es_aproximada: bool = Field(default=False, description="True si el cliente dijo 'unos', 'más o menos', etc.")
    ubicacion: str | None = Field(default=None, description="Ciudad o barrio, solo si es UNO claro")
    presupuesto_cop: float | None = Field(default=None, description="Presupuesto en pesos colombianos, como número")
    nivel_interes: Literal["alto", "medio", "bajo"]
    # list[str] = lista de textos. Aquí anotamos qué falta preguntarle al cliente.
    datos_faltantes: list[str] = Field(description="Datos que el asesor debe preguntar")
    notas: str | None = Field(default=None, description="Ambigüedades o detalles útiles para el asesor")


# --- Prompt DÉBIL: lo que escribiría alguien con prisa ---
WEAK_PROMPT = "Extrae los datos del lead de este mensaje."

# --- Prompt ROBUSTO: las técnicas de la clase ---
# Las comillas triples (""") permiten escribir un texto de varias líneas.
ROBUST_PROMPT = """Eres un asistente que registra leads de Pisos Modulares Andes, empresa que vende
pisos modulares para garajes, canchas, piscinas, gimnasios, terrazas, bodegas y talleres en Colombia.
Lees mensajes de WhatsApp de clientes y extraes datos para el CRM.

REGLA PRINCIPAL: no inventes. Si un dato no aparece de forma explícita, déjalo en null.
Es mejor un campo vacío que un dato adivinado.

Normalización:
- area_m2: número en metros cuadrados. Si dan medidas ("5 por 8"), multiplica (40).
  Si dicen "unos", "más o menos", "aprox", marca area_es_aproximada = true.
- presupuesto_cop: número en pesos, sin símbolos ni puntos. "2,3 millones" o "2.3 palos" = 2300000.
  Si lo dan en otra moneda o no es claro, déjalo en null y explícalo en notas.
- tipo_espacio: usa solo las opciones permitidas. "Parqueadero" = garaje; "polideportivo" = cancha.
  Si no encaja en ninguna, usa "otro" y explica en notas.

Casos ambiguos:
- Si menciona dos ubicaciones posibles ("Chía o Cajicá"), ubicacion = null y anota ambas en notas.
- Si da un rango de presupuesto ("entre 2 y 3 millones"), usa el valor MÍNIMO y anota el rango en notas.

nivel_interes:
- alto: pide cotización, visita o fechas concretas, o da medidas y presupuesto.
- medio: pregunta por precios o productos de forma general.
- bajo: solo curiosea o dice que es para más adelante.

datos_faltantes: lista lo que falte entre tipo de espacio, área, ubicación y presupuesto.

Ejemplo:
Mensaje: "Buenas, soy Marta. Quiero cotizar piso para un gimnasio de 6x10 en Medellín, tengo como 5 millones"
Resultado: nombre_contacto="Marta", tipo_espacio="gimnasio", area_m2=60, area_es_aproximada=false,
ubicacion="Medellín", presupuesto_cop=5000000, nivel_interes="alto", datos_faltantes=[],
notas="Presupuesto aproximado ('como 5 millones')."
"""

# --- Mensajes de prueba (inventados), de claros a muy ambiguos ---
TEST_MESSAGES = [
    "Hola, soy Andrés Rojas. Necesito cotizar piso para un garaje de 5x8 en Bogotá, barrio Cedritos. "
    "Tengo un presupuesto de 3 millones. ¿Pueden venir a medir esta semana?",
    "hola necesito piso pa un garaje de unos 40 metros mas o menos, es en chia o cajica todavia no se, cuanto vale?",
    "Buenas tardes, administración del conjunto. Queremos renovar la zona de la piscina, "
    "tenemos entre 8 y 12 millones aprobados en asamblea.",
    "info",
    "Me interesa para el polideportivo del colegio, más adelante el otro año miramos. Somos de Tunja.",
]


def extract_lead(client: Anthropic, system_prompt: str, message: str) -> tuple[Lead, int, int]:
    """Envía un mensaje con un prompt y devuelve (lead, tokens_entrada, tokens_salida)."""
    response = client.messages.parse(
        model=MODEL,
        max_tokens=800,
        thinking={"type": "disabled"},
        system=system_prompt,
        messages=[{"role": "user", "content": message}],
        # Salida estructurada (clase 7): la respuesta siempre tiene la forma de Lead.
        output_format=Lead,
    )
    if response.parsed_output is None:
        raise RuntimeError(f"Sin resultado (stop_reason: {response.stop_reason})")
    return response.parsed_output, response.usage.input_tokens, response.usage.output_tokens


def format_value(value: object) -> str:
    """Convierte un valor en texto corto para la tabla de comparación."""
    # isinstance(x, tipo) pregunta "¿x es de este tipo?".
    if value is None:
        return "—"  # Guion largo: campo vacío.
    if isinstance(value, float):
        # ",.0f" = separador de miles y sin decimales.
        return f"{value:,.0f}"
    return str(value)


def save_csv(rows: list[dict[str, object]]) -> None:
    """Guarda los leads en un archivo CSV (una fila por lead)."""
    # mkdir crea la carpeta. exist_ok=True: no falla si ya existe.
    OUTPUT_DIR.mkdir(exist_ok=True)
    # newline="" evita líneas en blanco extra en Windows.
    # encoding="utf-8-sig" guarda tildes y ñ de forma que Excel las lea bien.
    with OUTPUT_CSV.open("w", newline="", encoding="utf-8-sig") as file:
        # DictWriter escribe diccionarios como filas; fieldnames son los encabezados.
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def lead_to_sheet_row(message: str, lead: Lead) -> list[object]:
    """Convierte un Lead en una fila (lista) con el orden de SHEET_HEADERS."""

    def whole_number(value: float | None) -> int | str:
        # Los números se envían sin decimales (40 en lugar de 40.0), y los vacíos como "".
        # Así Google Sheets los guarda como números aunque tu Drive esté en español.
        return int(value) if value is not None else ""

    return [
        message,
        lead.nombre_contacto or "",  # "or ''" -> si es None, deja la celda vacía.
        lead.tipo_espacio or "",
        whole_number(lead.area_m2),
        "Sí" if lead.area_es_aproximada else "No",
        lead.ubicacion or "",
        whole_number(lead.presupuesto_cop),
        lead.nivel_interes,
        ", ".join(lead.datos_faltantes),
        lead.notas or "",
    ]


def append_to_google_sheet(rows: list[list[object]]) -> None:
    """Agrega las filas al final de la hoja de Google Sheets configurada en el .env.

    Necesita dos variables en el .env:
      GOOGLE_SERVICE_ACCOUNT_FILE = ruta al archivo .json de la cuenta de servicio
      GOOGLE_SHEET_ID             = el ID de la hoja (la parte larga de su URL)
    Si faltan, no hace nada: el resto del programa funciona igual.
    """
    credentials_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE")
    sheet_id = os.getenv("GOOGLE_SHEET_ID")
    if not credentials_file or not sheet_id:
        print("Google Sheets no configurado (faltan variables en el .env): se omite.")
        return
    # Si el archivo de la cuenta de servicio todavía no existe, también lo omitimos
    # en vez de mostrar un error: el CSV ya quedó guardado.
    if not Path(credentials_file).exists():
        print(f"Google Sheets no configurado (no existe {credentials_file}): se omite.")
        return

    # Se conecta a Google con la "cuenta de servicio": un usuario robot que
    # solo puede abrir las hojas que compartiste con su correo.
    client = gspread.service_account(filename=credentials_file)
    # open_by_key abre la hoja por su ID; sheet1 es la primera pestaña.
    worksheet = client.open_by_key(sheet_id).sheet1

    # Si la hoja está vacía (sin encabezados), escribimos primero los encabezados.
    # row_values(1) devuelve la primera fila; una lista vacía significa hoja vacía.
    if not worksheet.row_values(1):
        worksheet.append_row(SHEET_HEADERS)

    # append_rows agrega todas las filas al final, en una sola llamada.
    # USER_ENTERED = Sheets interpreta cada valor como si lo escribieras a mano
    # (los números quedan como números, no como texto).
    worksheet.append_rows(rows, value_input_option="USER_ENTERED")
    print(f"{len(rows)} leads agregados a Google Sheets.")


def main() -> None:
    """Compara prompt débil vs robusto y guarda los leads del robusto en un CSV."""
    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")

    # TODO 1: validar que exista ANTHROPIC_API_KEY antes de llamar a la API.
    if not api_key:
        raise SystemExit("Falta ANTHROPIC_API_KEY. Ponla en tu archivo .env y vuelve a ejecutar.")

    # TODO 2: crear el cliente de Anthropic.
    client = Anthropic(api_key=api_key)

    # Campos que mostramos en la comparación (los más propensos a inventarse).
    compare_fields = ["tipo_espacio", "area_m2", "ubicacion", "presupuesto_cop", "nivel_interes"]

    rows = []
    sheet_rows = []  # Las mismas filas, en el formato de la hoja de Google.
    total_in = total_out = 0  # Asignación múltiple: ambas variables empiezan en 0.

    # TODO 3: procesar cada mensaje con los dos prompts.
    # enumerate(lista, start=1) entrega pares (número, elemento): (1, msg1), (2, msg2)...
    for number, message in enumerate(TEST_MESSAGES, start=1):
        weak, in_w, out_w = extract_lead(client, WEAK_PROMPT, message)
        robust, in_r, out_r = extract_lead(client, ROBUST_PROMPT, message)
        total_in += in_w + in_r
        total_out += out_w + out_r

        # TODO 4: mostrar la comparación.
        print(f"\n=== Mensaje {number} ===")
        print(f'"{message}"')
        # ":<18" = alinear a la izquierda en 18 espacios, para que la tabla quede en columnas.
        print(f"{'campo':<18}{'prompt débil':<22}prompt robusto")
        for field in compare_fields:
            # getattr(objeto, "nombre") lee el atributo cuyo nombre está en un texto.
            weak_value = format_value(getattr(weak, field))
            robust_value = format_value(getattr(robust, field))
            # Marcamos con "<-" las filas donde los dos prompts no coinciden.
            mark = "  <-" if weak_value != robust_value else ""
            print(f"{field:<18}{weak_value:<22}{robust_value}{mark}")
        print(f"faltantes (robusto): {', '.join(robust.datos_faltantes) or 'ninguno'}")
        if robust.notas:
            print(f"notas (robusto):     {robust.notas}")

        # Fila para el CSV: model_dump() convierte el Lead en diccionario.
        row = {"mensaje": message, **robust.model_dump()}
        # La lista de faltantes la unimos en un texto para que quepa en una celda.
        row["datos_faltantes"] = ", ".join(robust.datos_faltantes)
        rows.append(row)
        sheet_rows.append(lead_to_sheet_row(message, robust))

    save_csv(rows)
    print(f"\nLeads guardados en: {OUTPUT_CSV}")

    # Además del CSV, los enviamos a Google Sheets (si está configurado en el .env).
    append_to_google_sheet(sheet_rows)

    costo = total_in * PRICE_INPUT + total_out * PRICE_OUTPUT
    print("\n--- Consumo total (10 llamadas) ---")
    print(f"Tokens de entrada: {total_in}")
    print(f"Tokens de salida:  {total_out}")
    print(f"Costo aproximado:  ${costo:.6f} USD")


if __name__ == "__main__":
    main()
