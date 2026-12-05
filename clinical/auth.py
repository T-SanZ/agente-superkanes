from __future__ import annotations
import ipaddress
from uuid import UUID
import httpx
from fastapi import HTTPException, Request
from clinical.config import ClinicalSettings

def upstream(settings: ClinicalSettings, method: str, path: str, *, headers=None, body=None):
    try:
        with httpx.Client(base_url=settings.backend_url + '/', timeout=10, follow_redirects=False) as client:
            r = client.request(method, path.lstrip('/'), headers=headers, json=body)
        if r.status_code in {401, 403}:
            raise HTTPException(r.status_code, 'Sesión o permisos no válidos')
        if r.status_code == 429:
            raise HTTPException(429, 'Demasiados intentos; vuelve a intentarlo más tarde')
        if not 200 <= r.status_code < 300:
            raise HTTPException(503, 'Autorización temporalmente no disponible')
        return r.json() if r.content else None
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, 'Autorización temporalmente no disponible') from exc

def credentials(request: Request) -> dict:
    bearer = request.headers.get('authorization', '')
    org = request.headers.get('x-organization-id', '')
    if not bearer.startswith('Bearer ') or not 1 <= len(bearer[7:]) <= 8192:
        raise HTTPException(401, 'Inicia sesión en Superkanes')
    try:
        UUID(org)
    except ValueError:
        raise HTTPException(401, 'Selecciona una organización válida')
    return {'Authorization': bearer, 'X-Organization-Id': org}

def authorize(request: Request):
    settings = ClinicalSettings.from_env()
    if settings.auth_mode == 'local':
        host = request.client.host if request.client else ''
        try:
            allowed = ipaddress.ip_address(host).is_loopback
        except ValueError:
            allowed = False
        if not allowed:
            raise HTTPException(403, 'El modo local solo admite loopback')
        return
    headers = credentials(request)
    upstream(settings, 'GET', '/auth/me', headers=headers)
    result = upstream(settings, 'GET', '/resources/atencion_clinica/autor', headers=headers)
    if not isinstance(result, dict) or not isinstance(result.get('data'), dict) or not result['data'].get('id'):
        raise HTTPException(403, 'Se requiere un perfil profesional habilitado en Superkanes')

