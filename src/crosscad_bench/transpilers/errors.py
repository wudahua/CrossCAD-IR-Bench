"""Structured transpiler error types mapped directly to the 4-bucket triage taxonomy."""

from __future__ import annotations


class TranspilerError(RuntimeError):
    """Base error for source-to-IR translation failures."""

    category: str = "B_transpiler_or_exporter"

    def __init__(
        self,
        subcode: str,
        message: str,
        *,
        unsupported_types: list[str] | None = None,
    ) -> None:
        super().__init__(message)
        self.subcode = subcode
        self.message = message
        self.unsupported_types = list(unsupported_types) if unsupported_types else []


class ProtocolSemanticGapError(TranspilerError):
    """Valid engineering feature that CrossCAD-IR 1.4 cannot represent losslessly."""

    category = "A_protocol_semantic"


class TranspilerGapError(TranspilerError):
    """Feature representable in CrossCAD-IR 1.4 but not yet mapped by this transpiler/exporter."""

    category = "B_transpiler_or_exporter"


class DirtySourceDataError(TranspilerError):
    """Invalid, degenerate, empty, or dead B-Rep source data excluded from protocol defects."""

    category = "D_dirty_source_data"
