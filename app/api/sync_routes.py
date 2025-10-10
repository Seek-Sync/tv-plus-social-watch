from fastapi import APIRouter, Request
from pydantic import BaseModel
from datetime import datetime
from app.services.db import get_cursor

router = APIRouter(prefix="/sync", tags=["sync"])


class SyncEventBody(BaseModel):
    room_id: str
    user_id: str
    action: str  # play, pause, seek
    position_sec: int


@router.post("/events")
async def create_sync_event(body: SyncEventBody, request: Request):
    """Record a sync event (play, pause, seek) and broadcast to room"""
    
    # Store in database
    async with get_cursor() as cur:
        await cur.execute(
            "INSERT INTO sync_events (room_id, user_id, action, ts, position_sec) VALUES (%s, %s, %s, %s, %s)",
            (body.room_id, body.user_id, body.action, datetime.now(), body.position_sec)
        )
        await cur.connection.commit()
    
    # Broadcast via WebSocket
    manager = request.app.state.manager
    await manager.sync_video_state(body.room_id, body.user_id, body.action, body.position_sec)
    
    return {
        "status": "synced",
        "action": body.action,
        "position_sec": body.position_sec,
        "timestamp": datetime.now().isoformat()
    }


@router.get("/rooms/{room_id}/events")
async def get_sync_events(room_id: str, limit: int = 50):
    """Get recent sync events for a room"""
    async with get_cursor() as cur:
        await cur.execute(
            "SELECT * FROM sync_events WHERE room_id = %s ORDER BY ts DESC LIMIT %s",
            (room_id, limit)
        )
        events = await cur.fetchall()
    
    return {
        "events": [
            {
                "room_id": event["room_id"],
                "user_id": event["user_id"], 
                "action": event["action"],
                "timestamp": event["ts"].isoformat(),
                "position_sec": event["position_sec"]
            }
            for event in events
        ]
    }


@router.get("/rooms/{room_id}/current-state")
async def get_current_playback_state(room_id: str):
    """Get the most recent playback state for a room"""
    async with get_cursor() as cur:
        await cur.execute(
            "SELECT * FROM sync_events WHERE room_id = %s ORDER BY ts DESC LIMIT 1",
            (room_id,)
        )
        event = await cur.fetchone()
    
    if not event:
        return {"state": "stopped", "position_sec": 0}
    
    return {
        "state": event["action"],
        "position_sec": event["position_sec"],
        "last_update": event["ts"].isoformat(),
        "updated_by": event["user_id"]
    }
