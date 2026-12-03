# Aula Matemática

Buscador de actividades publicadas para preparar clases de 7° básico. Escribe qué quieres trabajar, revisa por qué encaja la actividad y abre una ficha A4 con su fuente. El piloto cubre proporcionalidad directa y está pensado para profes en Chile.

Prueba con «Busco dos tablas de tiempos por vuelta para distinguir una relación proporcional». La actividad *Vueltas a la pista* permite comparar los tiempos de dos corredores.

![Ficha imprimible de Vueltas a la pista](docs/ficha.png)

## Ejecutar

Requisitos: Python 3.12, Node.js 24 y, para consultas libres, una clave de Groq. La descarga inicial del tokenizador y del modelo ONNX se realiza al generar el índice.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Configura GROQ_API_KEY en .env para habilitar la búsqueda.
.\.venv\Scripts\python.exe -m app.index
npm --prefix frontend ci
npm --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

Abre [http://127.0.0.1:8000](http://127.0.0.1:8000). El catálogo y la impresión funcionan con una clave vacía. Para editar el frontend con recarga, ejecuta `npm --prefix frontend run dev` mientras corre la API. En Unix, usa `.venv/bin/python`.

## Flujo de búsqueda

1. **Ingesta.** `python tools/import_catalog.py` genera el catálogo a partir de la selección revisada. `python -m app.index` calcula embeddings E5 cuantizados y actualiza la colección de Chroma cuando cambia el corpus. El índice guarda la revisión del corpus y del modelo.
2. **Recuperación.** FastAPI recibe `POST /buscar`. LangChain interpreta la petición con Groq. LangGraph deriva a una aclaración, al cierre por alcance o a una búsqueda filtrada en Chroma. Las tablas exigidas se comprueban en la ficha antes de seleccionar.
3. **Selección.** Groq propone un identificador y una cita literal. El backend comprueba que pertenecen a una actividad recuperada. Si falla, se permite una segunda recuperación. Título, enunciado, tablas, OA y fuente se leen del catálogo canónico.
4. **Presentación.** React y TypeScript muestran el resultado y su evidencia. `GET /actividades` y `GET /actividades/{id}` permiten explorar e imprimir cuando se agota la cuota. Los registros del servidor incluyen ruta, duración y número de llamadas sin almacenar la consulta.

### Ejemplo de `POST /buscar`

```sh
curl -X POST http://127.0.0.1:8000/buscar -H "Content-Type: application/json"   -d '{"query": "Busco dos tablas de tiempos por vuelta para distinguir una relación proporcional"}'
```

```json
{
  "status": "found",
  "message": "Encontramos una actividad para tu búsqueda.",
  "activity_id": "im7-u2-l7-a3",
  "evidence": "El entrenador registró sus tiempos al final de las vueltas 2, 4, 6 y 8.",
  "candidate_ids": ["im7-u2-l7-a3"],
  "model_calls": 2
}
```

`representation` es opcional (`tablas`, `graficos`, `ecuaciones`, `otra`). `status` puede ser `found`, `clarify`, `no_evidence` o `degraded`. Salvo en `found`, `activity_id` y `evidence` llegan en `null`.

## Pruebas y evaluación

```powershell
python -m pip install pytest httpx
python -m pytest -q
npm --prefix frontend exec -- playwright install chromium --only-shell
npm --prefix frontend test
```

Las pruebas de integración usan respuestas controladas. La evaluación con Groq se ejecuta contra la API con `EVALUATION_ENABLED=1`, tal como indica [la guía de evaluación](eval/README.md). Genera métricas y ejemplos fallidos para comparar la recuperación directa con el grafo. Los resultados dependen del corpus y el modelo ejecutados.

**Referencia local de recuperación.** Chroma devolvió una actividad aceptada entre las tres primeras en 23 de 24 consultas con respuesta esperada, incluidas 12 de 12 del conjunto reservado. Esta medición cubre solo la recuperación directa. La comparación con Groq requiere una corrida con una clave habilitada.

## Desplegar el piloto

El `Dockerfile` compila React y empaqueta el catálogo, el modelo y el índice. `render.yaml` configura un servicio web gratuito de Render. Conecta este repositorio a Render mediante Blueprint y configura `GROQ_API_KEY` en los secretos del servicio. El servicio puede tardar en responder tras un período sin tráfico. Verifica `/salud` y una búsqueda real antes de compartir el enlace. [Render Free](https://render.com/docs/free)

| Proveedor | Acceso para quien clona |
| --- | --- |
| Groq | Integración del proyecto. La consola permite crear una clave y consultar las cuotas de su plan gratuito. [Claves](https://console.groq.com/keys) · [Cuotas](https://console.groq.com/docs/rate-limits) |
| Gemini | Opción para una integración futura. Los modelos con cuota gratuita y las condiciones de uso figuran en la documentación. [Planes de Gemini](https://ai.google.dev/gemini-api/docs/pricing) |

Referencia de planes consultada el 22 de noviembre de 2026.

## Datos y autoría

Las fichas adaptan *IM 6–8 Math* de Open Up Resources e Illustrative Mathematics, con sus traducciones atribuidas por actividad bajo CC BY 4.0. La relación con MA07 OA 08 es una revisión del proyecto. Cada ficha enlaza al material y a su licencia. [Unidad original](https://im.kendallhunt.com/MS_ES/students/2/2/index.html) · [OA de Mineduc](https://www.curriculumnacional.cl/curriculum/7o-basico-2o-medio/matematica/7-basico/ma07-oa-08) · [Cobertura revisada](data/revision.md)

## Licencia

El código está bajo licencia [MIT](LICENSE). Las fichas de `data/` conservan la licencia CC BY 4.0 de su fuente original, indicada en cada actividad.
