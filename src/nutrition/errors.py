"""User-facing errors shared by the CLI and diary."""

EXIT_STATUS = {
    "storage_error": 1,
    "database_busy": 1,
    "internal_error": 1,
    "invalid_input": 2,
    "not_found": 3,
    "conflict": 4,
    "interrupted": 130,
}


class DiaryError(Exception):
    def __init__(self, code, message, field=None):
        super().__init__(message)
        self.code = code
        self.field = field


def invalid(field, message):
    return DiaryError("invalid_input", message, field)
