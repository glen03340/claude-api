# Clase 16: Frontend + hub de proyectos con FastAPI

**Objetivo:** convertir los proyectos clave del curso en una sola aplicación web: un frontend servido por FastAPI y tres endpoints para chatbot, extracción JSON y agente con herramientas.

## Estructura

- `inicio/`: punto de partida que conserva la solución de la clase 14 (Batch API) como referencia y suma una app FastAPI mínima con `/health`, `/` y TODOs para completar los endpoints.
- `final/`: solución con frontend HTML/CSS/JS embebido y endpoints `/api/chat`, `/api/extract` y `/api/agent`.

## Ejecución local

```bash
export ANTHROPIC_API_KEY="tu_api_key"
uvicorn --app-dir python/clase-16/final main:app --reload
```

Abre `http://127.0.0.1:8000` para probar los tres proyectos desde el navegador.

## Guion sugerido

1. Mostrar el frontend estático servido por FastAPI.
2. Conectar el formulario del chatbot con `fetch('/api/chat')`.
3. Reutilizar el extractor de facturas de la clase 07 en `/api/extract`.
4. Reutilizar el agente con calculadora de la clase 11 en `/api/agent`.
5. Explicar por qué el frontend nunca debe llamar a Claude API directamente con la API key.

## Mi versión (`inicio/`): hub de Pisos Modulares Andes

La carpeta `inicio/` tiene la versión propia del hub, con la empresa ficticia Pisos Modulares Andes:

- `/api/chat`: Laura, con rol, primera persona y memoria (el navegador guarda el historial).
- `/api/extract`: mensaje de WhatsApp → lead en JSON con salida estructurada.
- `/api/agent`: agente que cotiza, consulta disponibilidad y agenda, con validación Pydantic, lista blanca y límites.
- Catálogo con prompt caching y `claude-haiku-5-5` sin thinking. Cada respuesta muestra su costo.

### Correrla en tu computador

```powershell
.\.venv\Scripts\python.exe -m uvicorn --app-dir python/clase-16/inicio main:app --reload
```

Abre `http://127.0.0.1:8000`.

### Publicarla en Vercel

1. Sube la rama a GitHub.
2. En vercel.com → **Add New → Project**, importa el repositorio y elige la rama.
3. En **Root Directory** pon `python/clase-16/inicio`. Vercel detecta FastAPI en `main.py` e instala `requirements.txt`.
4. En **Settings → Environment Variables** agrega:
   - `ANTHROPIC_API_KEY`: tu API key (nunca va en el código ni en GitHub).
   - `ACCESS_CODE`: un código cualquiera. Con él, solo quien lo conozca puede usar la app y gastar tus créditos.
5. Haz **Deploy**. Abre la URL, escribe el código de acceso en la página y prueba las tres pestañas.

**Limitaciones de Vercel para esta demo:** no hay disco permanente, así que la agenda del agente vive en memoria y se borra cuando la función se reinicia. En producción iría en una base de datos (por ejemplo, Postgres o Redis del Marketplace de Vercel). El plan gratuito (Hobby) es para uso personal; un uso comercial corresponde al plan Pro.
