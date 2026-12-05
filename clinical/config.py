from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class ClinicalSettings:
    index_dir: Path = ROOT / "data/clinical-index"
    dataset_dir: Path = ROOT / "veterinary-dataset/dataset"
    auth_mode: str = "local"
    backend_url: str = ""
    min_similarity: float = 0.35
    top_k: int = 6

    @classmethod
    def from_env(cls) -> "ClinicalSettings":
        settings = cls(
            index_dir=Path(os.getenv("CLINICAL_INDEX_DIR", str(cls.index_dir))),
            dataset_dir=Path(os.getenv("CLINICAL_DATASET_DIR", str(cls.dataset_dir))),
            auth_mode=os.getenv("CLINICAL_AUTH_MODE", "local"),
            backend_url=os.getenv("SUPERKANES_API_URL", "").rstrip("/"),
            min_similarity=float(os.getenv("CLINICAL_MIN_SIMILARITY", "0.35")),
            top_k=int(os.getenv("CLINICAL_TOP_K", "6")),
        )
        if settings.auth_mode not in {"local", "superkanes"}:
            raise ValueError("CLINICAL_AUTH_MODE debe ser local o superkanes")
        if not 0 <= settings.min_similarity <= 1 or not 1 <= settings.top_k <= 8:
            raise ValueError("Parámetros de recuperación fuera de rango")
        if settings.auth_mode == "superkanes":
            url = urlsplit(settings.backend_url)
            local = url.hostname in {"localhost", "127.0.0.1", "::1"}
            if (not url.hostname or url.username or url.password or url.query or url.fragment
                    or url.scheme not in {"https", "http"} or (url.scheme == "http" and not local)):
                raise ValueError("SUPERKANES_API_URL debe ser HTTPS (HTTP solo loopback)")
            if not url.path.endswith("/api/v1"):
                raise ValueError("SUPERKANES_API_URL debe terminar en /api/v1")
        return settings
