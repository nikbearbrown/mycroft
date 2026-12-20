"""One canonical identifier per exception item, shared by the matcher and the answer key."""


def exception_key(side: str, subledger_txn_id: str | None, gl_entry_id: str | None) -> str:
    return f"{side}|SL:{subledger_txn_id or ''}|GL:{gl_entry_id or ''}"
