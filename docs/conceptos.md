# Conceptos de embeddings · valida cada idea con una prueba

Acompaña al deck «Embeddings en la práctica». Cada concepto es **una función** en `conceptos/embeddings.py`
y **una prueba** en `tests/conceptos/`. Ninguna prueba necesita Azure.

```bash
git switch s3-start          # las funciones vienen con TODO
pytest tests/conceptos -k c1  # rojo → completas → verde
python -m conceptos.demo      # opcional: los mismos conceptos con tu Azure real (< US$0,0001)
```

## Capítulo 1 · Qué son

| # | Función | Concepto | Prueba |
|---|---|---|---|
| C1.2 | `embed_batch(client, deployment, texts)` | Un request para N textos; ordenar por `.index` | `-k c1_batch` |
| C1.3 | `cosine_distance(a, b)` | Distancia = 1 − similitud (0 a 2, menor = más parecido) | `-k c1_distance` |

**Comprueba que entendiste:** ¿cuánto da `cosine_distance([3, 4], [4, 3])`? (en S2 calculaste la similitud: 0,96).

## Capítulo 2 · Aplicaciones

| # | Función | Concepto | Prueba |
|---|---|---|---|
| C2.1 | `top_n(query, vectors, n)` | Búsqueda semántica: medir y ordenar de mayor a menor | `-k c2_top_n` |
| C2.1 | `doc_text(doc)` | Embedding enriquecido: título + tema + palabras clave | `-k c2_doc_text` · `-k c2_enriched` |
| C2.2 | `mean_vector(vectors)` · `recommend(...)` | Perfil = promedio del historial; nunca recomendar lo ya visto | `-k c2_mean` · `-k c2_recommend` |
| C2.3 | `classify(text_vec, class_vecs, labels)` | Zero-shot: la etiqueta con la descripción más parecida | `-k c2_classify` |

**Comprueba que entendiste:** `test_c2_enriched_text_finds_by_keyword` busca «préstamo». ¿Por qué con solo el título la similitud es 0?

## Capítulo 3 · Bases vectoriales

| # | Función | Concepto | Prueba |
|---|---|---|---|
| C3.1 | `memory_mb(n_vectors)` | Por qué no todo en memoria: 1.536 × 8 bytes por vector | `-k c3_memory` |
| C3.3 | `matches(meta, where)` | Filtros de metadatos: `$eq $ne $gt $gte $lt $lte`, `$and`, `$or` | `-k c3_metadata` |
| C3.3 | `embedding_cost(tokens)` | Costo antes de indexar: tokens × US$0,02 / millón | `-k c3_cost` |

**Comprueba que entendiste:** ¿cuántos MB ocupan los 9 chunks del corpus del curso? ¿Y 100.000?

## Con tu Azure real

`python -m conceptos.demo` imprime: la similitud y la distancia entre «¿Dónde queda la biblioteca?» y «¿Cómo llego a la sala de lectura?»
(misma intención, cero palabras en común) contra «Resultados del torneo de fútbol»; una búsqueda semántica; una recomendación;
una clasificación; y una búsqueda con filtro. Compara sus números con lo que esperabas.
