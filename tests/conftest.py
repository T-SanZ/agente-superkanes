"""S8 EXTRA · Las pruebas nunca envían trazas a LangSmith, aunque tu .env tenga LANGSMITH_TRACING=true.

agent/config.py carga el .env con load_dotenv, que NO pisa variables ya definidas: fijarla aquí, antes de
importar el código, basta para que las respuestas falsas de las pruebas no ensucien tu proyecto.
"""
import os

os.environ["LANGSMITH_TRACING"] = "false"
