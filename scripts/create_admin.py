#!/usr/bin/env python
"""Bootstrap an admin user directly in the database.

Usage:
    python scripts/create_admin.py --email admin@example.com --password secret
"""
from __future__ import annotations

import argparse
import asyncio
import sys

sys.path.insert(0, ".")


async def main(email: str, password: str) -> None:
    from sqlalchemy import select
    from app.db.session import AsyncSessionLocal
    from app.db.models import User
    from app.core.security import hash_password
    import uuid

    async with AsyncSessionLocal() as db:
        existing = await db.execute(select(User).where(User.email == email))
        if existing.scalar_one_or_none() is not None:
            print(f"User {email} already exists.")
            return

        user = User(
            id=uuid.uuid4(),
            email=email,
            hashed_password=hash_password(password),
            role="admin",
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        print(f"Admin created: {user.email} (id={user.id})")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create an admin user")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password", required=True)
    args = parser.parse_args()
    asyncio.run(main(args.email, args.password))
