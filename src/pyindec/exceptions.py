"""Excepciones de pyindec."""

from __future__ import annotations


class IndecError(Exception):
    """Excepción base de pyindec."""


class IndecAuthError(IndecError):
    """Token JWT faltante o inválido."""


class IndecAPIError(IndecError):
    """Error HTTP / PostgREST devuelto por la API del INDEC."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str | None = None,
        details: str | None = None,
        hint: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.hint = hint
        parts = [
            message,
            f"[code={code}]" if code else "",
            f"(HTTP {status_code})" if status_code else "",
            f"Detalles: {details}" if details else "",
            f"Sugerencia: {hint}" if hint else "",
        ]
        super().__init__(" ".join(p for p in parts if p))
