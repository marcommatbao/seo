"""
Backfill: encrypt existing plaintext workspace secrets at rest.
=================================================================
One-shot migration. Reads each secret column via RAW SQL (bypassing the
EncryptedString TypeDecorator so we see exactly what's stored), and for any
value that is legacy plaintext (no 'enc:' / 'plain:' prefix) re-writes it
through key_manager.encrypt_value(). Idempotent — re-running skips already
prefixed values.

Usage (inside the backend container):
    python -m migrations.encrypt_workspace_secrets --dry-run   # preview only
    python -m migrations.encrypt_workspace_secrets             # apply

Run AFTER deploy (model already uses EncryptedString + columns widened to TEXT).
"""
from __future__ import annotations

import argparse
import sys

from sqlalchemy import text

from app.models.database import engine
from app.core.key_manager import key_manager

# Columns holding secrets that EncryptedString now manages.
SECRET_COLUMNS = [
    "nextjs_api_key",
    "wp_app_password",
    "gsc_credentials_json",
    "telegram_bot_token",
    "nano_banana_api_key",
    "ga4_credentials_json",
]


def _is_already_processed(value: str) -> bool:
    return value.startswith("enc:") or value.startswith("plain:")


def _mask(value: str) -> str:
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}…{value[-2:]} (len={len(value)})"


def run(dry_run: bool) -> int:
    if not key_manager.encryption_enabled:
        print(
            "⚠️  KEY_ENCRYPTION_SECRET is NOT set — values would be stored with a "
            "'plain:' prefix instead of real encryption. Aborting to avoid a "
            "false sense of security. Set the secret first.",
            file=sys.stderr,
        )
        return 2

    col_list = ", ".join(SECRET_COLUMNS)
    updated = 0
    skipped = 0

    # Whole backfill in one transaction (engine.begin commits on clean exit,
    # rolls back on exception). For --dry-run we never issue UPDATEs, so the
    # transaction is a harmless read-only no-op. Raw SQL avoids the
    # TypeDecorator round-trip so we see/write exactly what's in the column.
    with engine.begin() as conn:
        rows = conn.execute(
            text(f"SELECT id, {col_list} FROM workspaces ORDER BY id")
        ).mappings().all()

        for row in rows:
            ws_id = row["id"]
            for col in SECRET_COLUMNS:
                value = row[col]
                if value is None or value == "":
                    continue
                if _is_already_processed(value):
                    skipped += 1
                    continue

                # Legacy plaintext → encrypt it.
                encrypted = key_manager.encrypt_value(value)
                print(
                    f"  ws{ws_id}.{col}: {_mask(value)} → "
                    f"{'[DRY-RUN] would encrypt' if dry_run else 'encrypted'}"
                )
                if not dry_run:
                    conn.execute(
                        text(f"UPDATE workspaces SET {col} = :val WHERE id = :id"),
                        {"val": encrypted, "id": ws_id},
                    )
                updated += 1

    verb = "would be encrypted" if dry_run else "encrypted"
    print(f"\nDone. {updated} value(s) {verb}, {skipped} already processed (skipped).")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview which values would be encrypted without writing.",
    )
    args = parser.parse_args()
    sys.exit(run(args.dry_run))
