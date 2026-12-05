# Glosario del bootcamp

- Token: pedazo de texto que procesa el modelo. Se cobra por tokens de entrada y de salida. Cada turno reenvía el system prompt y todo el historial.
- System prompt: instrucciones fijas del agente: rol, alcance, formato y qué hacer cuando no sabe.
- Embedding: vector de números que representa el significado de un texto. Textos parecidos tienen vectores cercanos.
- Similitud coseno: mide el ángulo entre dos vectores. 1 significa misma dirección; 0, sin relación.
- Chunk: pedazo de un documento. Se indexa por separado para poder recuperarlo y citarlo.
- Solapamiento (overlap): caracteres que comparten dos chunks seguidos, para no cortar una idea por la mitad.
- Top-k: los k chunks más parecidos a la pregunta.
- RAG (Retrieval-Augmented Generation): recuperar chunks relevantes y dárselos al modelo para que responda con ellos y los cite.
- Abstención: cuando las fuentes no tienen la respuesta, el agente dice que no la encuentra en lugar de inventarla.
- Búsqueda híbrida: combina búsqueda vectorial y búsqueda por palabras clave.
