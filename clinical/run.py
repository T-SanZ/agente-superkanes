"""Arranque seguro: python -m clinical.run."""
import logging
import os
import uvicorn
from agent.config import Settings
from clinical.config import ClinicalSettings

def main():
    Settings.from_env()
    cfg = ClinicalSettings.from_env()
    os.environ['LANGSMITH_TRACING'] = 'false'
    os.environ['LANGCHAIN_TRACING_V2'] = 'false'
    os.environ['LOG_PROMPTS'] = '0'
    logging.basicConfig(level=logging.INFO, format='%(message)s')
    host = '127.0.0.1' if cfg.auth_mode == 'local' else '0.0.0.0'
    uvicorn.run('clinical.app:app', host=host, port=int(os.getenv('PORT','8001')),
                proxy_headers=False, access_log=False)

if __name__ == '__main__':
    main()

