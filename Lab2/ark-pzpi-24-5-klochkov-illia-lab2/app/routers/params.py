"""Спільні параметри шляху."""

from typing import Annotated

from fastapi import Path

from app.schemas.common import MAX_ID

EntityId = Annotated[int, Path(ge=1, le=MAX_ID)]
