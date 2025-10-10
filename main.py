from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import json
from dotenv import load_dotenv
from contextlib import asynccontextmanager

# Load environment variables
load_dotenv()

from app.api.room_routes import router as room_router
from app.api.vote_routes import router as vote_router
from app.api.expense_routes import router as expense_router
from app.api.chat_routes import router as chat_router
from app.api.user_routes import router as user_router
from app.api.sync_routes import router as sync_router
from app.api import router as db_router
from app.core.config import settings
from app.websockets.room_manager import RoomManager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize all data on startup - database only"""
    from app.services.db import get_cursor
    from datetime import datetime, timedelta
    
    print("\n" + "="*60)
    print("🚀 INITIALIZING DATABASE...")
    print("="*60 + "\n")
    
    try:
        # Initialize database schema first
        from app.services.db import init_database
        await init_database()
        
        async with get_cursor() as cur:
            # 1. Create users (matching PDF examples)
            print("👥 Creating users...")
            users = [
                ("U1", "Ayşe", "u1.png"),
                ("U2", "Ali", "u2.png"),
                ("U3", "Deniz", "u3.png"),
                ("U4", "Mert", "u4.png")
            ]
            for user_id, name, avatar in users:
                await cur.execute(
                    "INSERT INTO users (user_id, name, avatar) VALUES (%s, %s, %s) ON CONFLICT (user_id) DO NOTHING",
                    (user_id, name, avatar)
                )
            print(f"   ✅ {len(users)} users added")
            
            # 2. Create catalog (matching PDF examples)
            print("\n🎬 Creating catalog...")
            catalog = [
                ("T100", "Interstellar", "movie", 169, "sci-fi;space"),
                ("T200", "The Office", "series", 22, "comedy;workplace"),
                ("T300", "Derby Match", "sports", 120, "football;live")
            ]
            for content_id, title, content_type, duration, tags in catalog:
                await cur.execute(
                    "INSERT INTO catalog (content_id, title, type, duration_min, tags) VALUES (%s, %s, %s, %s, %s) ON CONFLICT (content_id) DO NOTHING",
                    (content_id, title, content_type, duration, tags)
                )
            print(f"   ✅ {len(catalog)} movies added to catalog")
            
            # 3. Create room (matching PDF example)
            print("\n🏠 Creating room...")
            start_time = datetime.now() + timedelta(hours=1)
            await cur.execute(
                "INSERT INTO rooms (room_id, title, start_at, host_id) VALUES (%s, %s, %s, %s) ON CONFLICT (room_id) DO UPDATE SET title = EXCLUDED.title, start_at = EXCLUDED.start_at",
                ("R1", "Friday Movie Night", start_time, "U1")
            )
            print("   ✅ R1 created")
            
            # 4. Create candidates (voting options, matching PDF)
            print("\n🗳️  Creating voting candidates...")
            candidates = [
                ("R1", "T100"),
                ("R1", "T200"),
                ("R1", "T300")
            ]
            for room_id, content_id in candidates:
                await cur.execute(
                    "INSERT INTO candidates (room_id, content_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                    (room_id, content_id)
                )
            print(f"   ✅ {len(candidates)} voting candidates added")
            
            await cur.connection.commit()
            
            print("\n" + "="*60)
            print("✅ DATABASE INITIALIZED SUCCESSFULLY!")
            print("="*60)
            print("\n📊 Available data:")
            print(f"   - {len(users)} users (U1-U4)")
            print(f"   - {len(catalog)} content items (T100-T300)")
            print(f"   - 1 room (R1: Friday Movie Night)")
            print(f"   - {len(candidates)} voting candidates")
            print("\n🎉 Ready to use at: http://localhost:8000/app\n")
            
    except Exception as e:
        print(f"\n❌ Database initialization failed: {e}")
        import traceback
        traceback.print_exc()
    
    yield
    # Cleanup (if needed)


app = FastAPI(title=settings.app_name, debug=settings.debug, lifespan=lifespan)
manager = RoomManager()

# Store manager in app state so routes can access it
app.state.manager = manager

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(room_router)
app.include_router(vote_router)
app.include_router(expense_router)
app.include_router(chat_router)
app.include_router(user_router)
app.include_router(sync_router)
app.include_router(db_router)


@app.get("/")
def root():
    return FileResponse('static/login.html')

@app.get("/app")
def app_page():
    return FileResponse('static/index.html')

@app.get("/login")
def login():
    return FileResponse('static/login.html')

@app.get("/register")
def register():
    return FileResponse('static/register.html')


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/rooms/{room_id}/status")
def get_room_status(room_id: str):
    users = manager.get_room_users(room_id)
    return {
        "room_id": room_id,
        "user_count": len(users),
        "users": list(users)
    }


@app.websocket("/ws/{room_id}/{user_id}")
async def ws_endpoint(websocket: WebSocket, room_id: str, user_id: str):
    await websocket.accept()
    await manager.join(room_id, user_id, websocket)
    
    try:
        while True:
            data = await websocket.receive_text()
            try:
                message_data = json.loads(data)
                await manager.handle_message(room_id, user_id, message_data)
            except json.JSONDecodeError:
                # Invalid JSON, ignore
                pass
    except WebSocketDisconnect:
        await manager.leave(room_id, user_id)


