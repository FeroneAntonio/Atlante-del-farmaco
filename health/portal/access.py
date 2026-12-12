"""Perimetro delle analisi, ricavato dalla sessione sul server."""
import os
from typing import Annotated

from fastapi import Depends, HTTPException, Request

from .router import current_account, require_role


def analytics_scope(request: Request) -> str | None:
    if os.getenv('APP_ENV') != 'production' and os.getenv('HEALTH_COURSE_LOCAL_ANALYTICS') == '1':
        return None
    account = current_account(request)
    if account['role'] == 'director' and account.get('demo_mode') and account.get('director_structure'):
        return account['director_structure']
    return reporting_scope(account)


def reporting_scope(account: dict) -> str | None:
    require_role(account, 'director', 'admin')
    if account['role'] == 'admin':
        return None
    structure = account.get('director_structure')
    if not structure or account.get('factor_level', 1) < 2:
        raise HTTPException(403, 'Per accedere servono una struttura verificata e l’autenticazione a due fattori')
    return structure


AnalyticsScope = Annotated[str | None, Depends(analytics_scope)]


def scoped_structure(scope: str | None, requested: str | None) -> str | None:
    if scope and requested and requested != scope:
        raise HTTPException(403, 'La struttura richiesta è fuori dal tuo perimetro')
    return scope or requested
