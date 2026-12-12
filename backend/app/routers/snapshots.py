"""Historical SQLite snapshot replay endpoints."""

from fastapi import APIRouter, HTTPException, Query, Request


router = APIRouter(prefix="/api/snapshots", tags=["snapshots"])


@router.get("")
async def list_snapshots(
    request: Request,
    cache_key: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict:
    cache = request.app.state.cache
    items = cache.list_snapshots(cache_key=cache_key, limit=limit)
    return {"snapshots": items, "count": len(items)}


@router.get("/{snapshot_id}")
async def get_snapshot_by_id(snapshot_id: int, request: Request) -> dict:
    cache = request.app.state.cache
    snap = cache.get_snapshot(snapshot_id)
    if snap is None:
        raise HTTPException(status_code=404, detail="Snapshot not found")
    return snap
