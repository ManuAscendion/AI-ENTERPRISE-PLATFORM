"""
backend/core/memory_manager.py
───────────────────────────────
Long-term user memory across sessions.
Detects and stores: role, department, preferences, expertise level.
Retrieved memories are injected into the system prompt at query time.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.database import UserMemory

# ── Patterns that extract memory from user text ───────────────────────────────
MEMORY_PATTERNS: List[Dict] = [
    {
        "key": "role",
        "patterns": [
            r"i am (?:a |an |the )?(.+?)(?:\.|$| at | in )",
            r"i'm (?:a |an |the )?(.+?)(?:\.|$| at | in )",
            r"as (?:a |an |the )(.+?)(?:,|\.|$| i )",
            r"my (?:role|title|position) is (.+?)(?:\.|$)",
        ],
    },
    {
        "key": "department",
        "patterns": [
            r"(?:from|in|on) the (.+?) (?:team|department|division)",
            r"i work in (.+?)(?:\.|$)",
        ],
    },
    {
        "key": "company",
        "patterns": [
            r"(?:at|for|from) (.+?) (?:company|corp|ltd|inc|llc)",
            r"our company (?:is|called) (.+?)(?:\.|$)",
        ],
    },
    {
        "key": "focus_area",
        "patterns": [
            r"i(?:'m| am) (?:interested in|focused on|working on) (.+?)(?:\.|$)",
            r"my focus is (.+?)(?:\.|$)",
        ],
    },
]


def extract_memories_from_text(text: str) -> Dict[str, str]:
    """Scan a query for self-identifying statements.  Returns {key: value} dict."""
    found: Dict[str, str] = {}
    text_lower = text.lower().strip()

    for memory_def in MEMORY_PATTERNS:
        key = memory_def["key"]
        for pattern in memory_def["patterns"]:
            match = re.search(pattern, text_lower)
            if match:
                value = match.group(1).strip().rstrip(".,;")
                if 2 <= len(value) <= 80:
                    found[key] = value
                    break

    return found


async def store_memories(
    db: AsyncSession,
    user_id: str,
    memories: Dict[str, str],
) -> None:
    """Upsert memory key-value pairs for a user."""
    for key, value in memories.items():
        existing = await db.execute(
            select(UserMemory).where(
                UserMemory.user_id == user_id,
                UserMemory.memory_key == key,
            )
        )
        row = existing.scalar_one_or_none()

        if row:
            row.memory_value = value
        else:
            db.add(UserMemory(user_id=user_id, memory_key=key, memory_value=value))

    await db.flush()


async def get_user_memories(
    db: AsyncSession,
    user_id: str,
) -> List[Dict[str, str]]:
    """Retrieve all memory items for a user."""
    result = await db.execute(
        select(UserMemory).where(UserMemory.user_id == user_id)
    )
    rows = result.scalars().all()
    return [{"memory_key": r.memory_key, "memory_value": r.memory_value} for r in rows]


async def process_query_for_memory(
    db: AsyncSession,
    user_id: str,
    query: str,
) -> None:
    """Extract and store any self-identifying info from the query."""
    extracted = extract_memories_from_text(query)
    if extracted:
        await store_memories(db, user_id, extracted)
