"""Muestra lo que el MODELO ve de tus herramientas:  python -m tools.show"""
from __future__ import annotations

import json

from tools.calendario import PROXIMA_SESION
from tools.festivos import FESTIVOS

if __name__ == "__main__":
    for tool in (PROXIMA_SESION, FESTIVOS):
        print(json.dumps(tool.schema(), ensure_ascii=False, indent=2))
