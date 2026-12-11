"""Error codes from the Electra domain model spec (S4.1):
NOT_FOUND, VALIDATION_ERROR, STRUCTURAL_CONFLICT, DRC_BLOCKING,
APPROVAL_REQUIRED, CONCURRENT_MODIFICATION.
"""

from __future__ import annotations


class ApiError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


NOT_FOUND = "NOT_FOUND"
VALIDATION_ERROR = "VALIDATION_ERROR"
STRUCTURAL_CONFLICT = "STRUCTURAL_CONFLICT"
DRC_BLOCKING = "DRC_BLOCKING"
APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
CONCURRENT_MODIFICATION = "CONCURRENT_MODIFICATION"
INTERNAL = "INTERNAL"
