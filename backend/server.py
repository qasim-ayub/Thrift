from fastapi import FastAPI, APIRouter, HTTPException, Request, Response, Depends
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional, Dict, Any
import uuid
from datetime import datetime, timezone, timedelta
import httpx
import base64
from io import BytesIO

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

app = FastAPI()
api_router = APIRouter(prefix="/api")

logger = logging.getLogger(__name__)

# ==================== MODELS ====================
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    phone: Optional[str] = None
    bio: Optional[str] = None
    followers_count: int = 0
    following_count: int = 0
    created_at: datetime

class UserProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")
    user_id: str
    email: str
    name: str
    picture: Optional[str] = None
    phone: Optional[str] = None
    bio: Optional[str] = None
    followers_count: int = 0
    following_count: int = 0
    is_following: bool = False
    items_count: int = 0

class Item(BaseModel):
    model_config = ConfigDict(extra="ignore")
    item_id: str
    seller_id: str
    seller_name: str
    seller_picture: Optional[str] = None
    title: str
    description: str
    price: float
    category: str
    images: List[str] = []
    condition: str
    size: Optional[str] = None
    brand: Optional[str] = None
    is_sold: bool = False
    likes_count: int = 0
    created_at: datetime

class ItemWithLike(BaseModel):
    model_config = ConfigDict(extra="ignore")
    item_id: str
    seller_id: str
    seller_name: str
    seller_picture: Optional[str] = None
    title: str
    description: str
    price: float
    category: str
    images: List[str] = []
    condition: str
    size: Optional[str] = None
    brand: Optional[str] = None
    is_sold: bool = False
    likes_count: int = 0
    created_at: datetime
    is_liked: bool = False

class Drop(BaseModel):
    model_config = ConfigDict(extra="ignore")
    drop_id: str
    seller_id: str
    seller_name: str
    seller_picture: Optional[str] = None
    title: str
    description: str
    drop_time: datetime
    items: List[str] = []
    preview_images: List[str] = []
    is_active: bool = True
    notify_count: int = 0
    created_at: datetime

class Message(BaseModel):
    model_config = ConfigDict(extra="ignore")
    message_id: str
    conversation_id: str
    sender_id: str
    receiver_id: str
    content: str
    created_at: datetime

class Conversation(BaseModel):
    model_config = ConfigDict(extra="ignore")
    conversation_id: str
    participants: List[str]
    last_message: Optional[str] = None
    last_message_time: Optional[datetime] = None
    updated_at: datetime

class Category(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str
    count: int = 0

# ==================== INPUT MODELS ====================
class ItemCreate(BaseModel):
    title: str
    description: str
    price: float
    category: str
    images: List[str] = []
    condition: str
    size: Optional[str] = None
    brand: Optional[str] = None

class ItemUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    category: Optional[str] = None
    images: Optional[List[str]] = None
    condition: Optional[str] = None
    size: Optional[str] = None
    brand: Optional[str] = None
    is_sold: Optional[bool] = None

class DropCreate(BaseModel):
    title: str
    description: str
    drop_time: datetime
    preview_images: List[str] = []

class MessageCreate(BaseModel):
    receiver_id: str
    content: str

class UserUpdate(BaseModel):
    name: Optional[str] = None
    bio: Optional[str] = None
    phone: Optional[str] = None
    picture: Optional[str] = None

class PhoneVerifyRequest(BaseModel):
    phone: str

# ==================== AUTH HELPERS ====================
async def get_current_user(request: Request) -> dict:
    # Check cookie first
    session_token = request.cookies.get("session_token")
    
    # Fallback to Authorization header
    if not session_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            session_token = auth_header[7:]
    
    if not session_token:
        raise HTTPException(status_code=401, detail="Not authenticated")
    
    # Find session
    session_doc = await db.user_sessions.find_one(
        {"session_token": session_token},
        {"_id": 0}
    )
    
    if not session_doc:
        raise HTTPException(status_code=401, detail="Invalid session")
    
    # Check expiry
    expires_at = session_doc["expires_at"]
    if isinstance(expires_at, str):
        expires_at = datetime.fromisoformat(expires_at)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Session expired")
    
    # Get user
    user_doc = await db.users.find_one(
        {"user_id": session_doc["user_id"]},
        {"_id": 0}
    )
    
    if not user_doc:
        raise HTTPException(status_code=401, detail="User not found")
    
    # Convert datetime strings if needed
    if isinstance(user_doc.get("created_at"), str):
        user_doc["created_at"] = datetime.fromisoformat(user_doc["created_at"])
    
    return user_doc

# ==================== AUTH ROUTES ====================
@api_router.post("/auth/session")
async def create_session(request: Request, response: Response):
    body = await request.json()
    session_id = body.get("session_id")
    
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    
    # Call Emergent Auth API
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(
                "https://demobackend.emergentagent.com/auth/v1/env/oauth/session-data",
                headers={"X-Session-ID": session_id}
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            logger.error(f"Failed to get session data: {e}")
            raise HTTPException(status_code=400, detail="Invalid session_id")
    
    email = data.get("email")
    name = data.get("name")
    picture = data.get("picture")
    session_token = data.get("session_token")
    
    # Check if user exists
    existing_user = await db.users.find_one({"email": email}, {"_id": 0})
    
    if existing_user:
        user_id = existing_user["user_id"]
        # Update user info
        await db.users.update_one(
            {"user_id": user_id},
            {"$set": {"name": name, "picture": picture}}
        )
    else:
        # Create new user
        user_id = f"user_{uuid.uuid4().hex[:12]}"
        user_doc = {
            "user_id": user_id,
            "email": email,
            "name": name,
            "picture": picture,
            "phone": None,
            "bio": None,
            "followers_count": 0,
            "following_count": 0,
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        await db.users.insert_one(user_doc)
    
    # Store session
    session_doc = {
        "user_id": user_id,
        "session_token": session_token,
        "expires_at": datetime.now(timezone.utc) + timedelta(days=7),
        "created_at": datetime.now(timezone.utc)
    }
    await db.user_sessions.insert_one(session_doc)
    
    # Set cookie (REMINDER: DO NOT HARDCODE THE URL, OR ADD ANY FALLBACKS OR REDIRECT URLS, THIS BREAKS THE AUTH)
    response.set_cookie(
        key="session_token",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="none",
        path="/",
        max_age=7*24*60*60
    )
    
    # Get user data
    user = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if isinstance(user["created_at"], str):
        user["created_at"] = datetime.fromisoformat(user["created_at"])
    
    return User(**user)

@api_router.get("/auth/me", response_model=User)
async def get_me(request: Request):
    user = await get_current_user(request)
    return User(**user)

@api_router.post("/auth/logout")
async def logout(request: Request, response: Response):
    session_token = request.cookies.get("session_token")
    if session_token:
        await db.user_sessions.delete_one({"session_token": session_token})
    response.delete_cookie("session_token", path="/")
    return {"message": "Logged out"}

@api_router.post("/auth/verify-phone")
async def verify_phone(data: PhoneVerifyRequest, request: Request):
    user = await get_current_user(request)
    # Dummy phone verification - just store it
    await db.users.update_one(
        {"user_id": user["user_id"]},
        {"$set": {"phone": data.phone}}
    )
    return {"message": "Phone verified", "phone": data.phone}

# ==================== USER ROUTES ====================
@api_router.get("/users/{user_id}", response_model=UserProfile)
async def get_user(user_id: str, request: Request):
    current_user = await get_current_user(request)
    
    user_doc = await db.users.find_one({"user_id": user_id}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Check if current user follows this user
    follow = await db.follows.find_one({
        "follower_id": current_user["user_id"],
        "following_id": user_id
    })
    
    # Count items
    items_count = await db.items.count_documents({"seller_id": user_id})
    
    if isinstance(user_doc["created_at"], str):
        user_doc["created_at"] = datetime.fromisoformat(user_doc["created_at"])
    
    return UserProfile(
        **user_doc,
        is_following=follow is not None,
        items_count=items_count
    )

@api_router.put("/users/me", response_model=User)
async def update_me(data: UserUpdate, request: Request):
    user = await get_current_user(request)
    
    update_data = {k: v for k, v in data.model_dump().items() if v is not None}
    if update_data:
        await db.users.update_one(
            {"user_id": user["user_id"]},
            {"$set": update_data}
        )
    
    updated_user = await db.users.find_one({"user_id": user["user_id"]}, {"_id": 0})
    if isinstance(updated_user["created_at"], str):
        updated_user["created_at"] = datetime.fromisoformat(updated_user["created_at"])
    
    return User(**updated_user)

@api_router.post("/users/{user_id}/follow")
async def follow_user(user_id: str, request: Request):
    current_user = await get_current_user(request)
    
    if user_id == current_user["user_id"]:
        raise HTTPException(status_code=400, detail="Cannot follow yourself")
    
    # Check if already following
    existing = await db.follows.find_one({
        "follower_id": current_user["user_id"],
        "following_id": user_id
    })
    
    if existing:
        raise HTTPException(status_code=400, detail="Already following")
    
    # Create follow
    await db.follows.insert_one({
        "follower_id": current_user["user_id"],
        "following_id": user_id,
        "created_at": datetime.now(timezone.utc)
    })
    
    # Update counts
    await db.users.update_one(
        {"user_id": current_user["user_id"]},
        {"$inc": {"following_count": 1}}
    )
    await db.users.update_one(
        {"user_id": user_id},
        {"$inc": {"followers_count": 1}}
    )
    
    return {"message": "Followed"}

@api_router.delete("/users/{user_id}/follow")
async def unfollow_user(user_id: str, request: Request):
    current_user = await get_current_user(request)
    
    result = await db.follows.delete_one({
        "follower_id": current_user["user_id"],
        "following_id": user_id
    })
    
    if result.deleted_count == 0:
        raise HTTPException(status_code=400, detail="Not following")
    
    # Update counts
    await db.users.update_one(
        {"user_id": current_user["user_id"]},
        {"$inc": {"following_count": -1}}
    )
    await db.users.update_one(
        {"user_id": user_id},
        {"$inc": {"followers_count": -1}}
    )
    
    return {"message": "Unfollowed"}

# ==================== ITEM ROUTES ====================
@api_router.post("/items", response_model=Item)
async def create_item(data: ItemCreate, request: Request):
    user = await get_current_user(request)
    
    item_doc = {
        "item_id": f"item_{uuid.uuid4().hex[:12]}",
        "seller_id": user["user_id"],
        "seller_name": user["name"],
        "seller_picture": user.get("picture"),
        **data.model_dump(),
        "is_sold": False,
        "likes_count": 0,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.items.insert_one(item_doc)
    
    item_doc["created_at"] = datetime.fromisoformat(item_doc["created_at"])
    return Item(**item_doc)

@api_router.get("/items/{item_id}", response_model=ItemWithLike)
async def get_item(item_id: str, request: Request):
    user = await get_current_user(request)
    
    item_doc = await db.items.find_one({"item_id": item_id}, {"_id": 0})
    if not item_doc:
        raise HTTPException(status_code=404, detail="Item not found")
    
    # Check if user liked
    like = await db.likes.find_one({
        "user_id": user["user_id"],
        "item_id": item_id
    })
    
    if isinstance(item_doc["created_at"], str):
        item_doc["created_at"] = datetime.fromisoformat(item_doc["created_at"])
    
    return ItemWithLike(**item_doc, is_liked=like is not None)

@api_router.put("/items/{item_id}", response_model=Item)
async def update_item(item_id: str, data: ItemUpdate, request: Request):
    user = await get_current_user(request)
    
    item = await db.items.find_one({"item_id": item_id}, {"_id": 0})
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    
    if item["seller_id"] != user["user_id"]:
        raise HTTPException(status_code=403, detail="Not your item")
    
    update_data = {k: v for k, v in data.model_dump().items() if v is not None}
    if update_data:
        await db.items.update_one(
            {"item_id": item_id},
            {"$set": update_data}
        )
    
    updated_item = await db.items.find_one({"item_id": item_id}, {"_id": 0})
    if isinstance(updated_item["created_at"], str):
        updated_item["created_at"] = datetime.fromisoformat(updated_item["created_at"])
    
    return Item(**updated_item)

@api_router.delete("/items/{item_id}")
async def delete_item(item_id: str, request: Request):
    user = await get_current_user(request)
    
    item = await db.items.find_one({"item_id": item_id}, {"_id": 0})
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    
    if item["seller_id"] != user["user_id"]:
        raise HTTPException(status_code=403, detail="Not your item")
    
    await db.items.delete_one({"item_id": item_id})
    await db.likes.delete_many({"item_id": item_id})
    
    return {"message": "Item deleted"}

@api_router.post("/items/{item_id}/like")
async def like_item(item_id: str, request: Request):
    user = await get_current_user(request)
    
    # Check if already liked
    existing = await db.likes.find_one({
        "user_id": user["user_id"],
        "item_id": item_id
    })
    
    if existing:
        # Unlike
        await db.likes.delete_one({"user_id": user["user_id"], "item_id": item_id})
        await db.items.update_one({"item_id": item_id}, {"$inc": {"likes_count": -1}})
        return {"message": "Unliked", "is_liked": False}
    else:
        # Like
        await db.likes.insert_one({
            "user_id": user["user_id"],
            "item_id": item_id,
            "created_at": datetime.now(timezone.utc)
        })
        await db.items.update_one({"item_id": item_id}, {"$inc": {"likes_count": 1}})
        return {"message": "Liked", "is_liked": True}

@api_router.get("/feed", response_model=List[ItemWithLike])
async def get_feed(request: Request, skip: int = 0, limit: int = 20):
    user = await get_current_user(request)
    
    # Get items from followed users + own items
    follows = await db.follows.find({"follower_id": user["user_id"]}, {"_id": 0}).to_list(1000)
    following_ids = [f["following_id"] for f in follows]
    following_ids.append(user["user_id"])
    
    items = await db.items.find(
        {"seller_id": {"$in": following_ids}},
        {"_id": 0}
    ).sort("created_at", -1).skip(skip).limit(limit).to_list(limit)
    
    # Get liked items
    liked_items = await db.likes.find(
        {"user_id": user["user_id"]},
        {"_id": 0}
    ).to_list(1000)
    liked_item_ids = {like["item_id"] for like in liked_items}
    
    result = []
    for item in items:
        if isinstance(item["created_at"], str):
            item["created_at"] = datetime.fromisoformat(item["created_at"])
        result.append(ItemWithLike(**item, is_liked=item["item_id"] in liked_item_ids))
    
    return result

@api_router.get("/users/{user_id}/items", response_model=List[ItemWithLike])
async def get_user_items(user_id: str, request: Request, skip: int = 0, limit: int = 20):
    user = await get_current_user(request)
    
    items = await db.items.find(
        {"seller_id": user_id},
        {"_id": 0}
    ).sort("created_at", -1).skip(skip).limit(limit).to_list(limit)
    
    # Get liked items
    liked_items = await db.likes.find(
        {"user_id": user["user_id"]},
        {"_id": 0}
    ).to_list(1000)
    liked_item_ids = {like["item_id"] for like in liked_items}
    
    result = []
    for item in items:
        if isinstance(item["created_at"], str):
            item["created_at"] = datetime.fromisoformat(item["created_at"])
        result.append(ItemWithLike(**item, is_liked=item["item_id"] in liked_item_ids))
    
    return result

# ==================== DROP ROUTES ====================
@api_router.post("/drops", response_model=Drop)
async def create_drop(data: DropCreate, request: Request):
    user = await get_current_user(request)
    
    drop_doc = {
        "drop_id": f"drop_{uuid.uuid4().hex[:12]}",
        "seller_id": user["user_id"],
        "seller_name": user["name"],
        "seller_picture": user.get("picture"),
        **data.model_dump(),
        "items": [],
        "is_active": True,
        "notify_count": 0,
        "created_at": datetime.now(timezone.utc).isoformat()
    }
    
    await db.drops.insert_one(drop_doc)
    
    drop_doc["created_at"] = datetime.fromisoformat(drop_doc["created_at"])
    if isinstance(drop_doc["drop_time"], str):
        drop_doc["drop_time"] = datetime.fromisoformat(drop_doc["drop_time"])
    
    return Drop(**drop_doc)

@api_router.get("/drops", response_model=List[Drop])
async def get_drops(request: Request, upcoming: bool = True):
    await get_current_user(request)
    
    now = datetime.now(timezone.utc)
    
    if upcoming:
        drops = await db.drops.find(
            {"drop_time": {"$gte": now}, "is_active": True},
            {"_id": 0}
        ).sort("drop_time", 1).to_list(100)
    else:
        drops = await db.drops.find(
            {"drop_time": {"$lt": now}},
            {"_id": 0}
        ).sort("drop_time", -1).to_list(100)
    
    result = []
    for drop in drops:
        if isinstance(drop["created_at"], str):
            drop["created_at"] = datetime.fromisoformat(drop["created_at"])
        if isinstance(drop["drop_time"], str):
            drop["drop_time"] = datetime.fromisoformat(drop["drop_time"])
        result.append(Drop(**drop))
    
    return result

@api_router.post("/drops/{drop_id}/notify")
async def notify_drop(drop_id: str, request: Request):
    user = await get_current_user(request)
    
    # Check if already notified
    existing = await db.drop_notifications.find_one({
        "user_id": user["user_id"],
        "drop_id": drop_id
    })
    
    if existing:
        return {"message": "Already notified", "is_notified": True}
    
    await db.drop_notifications.insert_one({
        "user_id": user["user_id"],
        "drop_id": drop_id,
        "created_at": datetime.now(timezone.utc)
    })
    
    await db.drops.update_one(
        {"drop_id": drop_id},
        {"$inc": {"notify_count": 1}}
    )
    
    return {"message": "Notification set", "is_notified": True}

# ==================== SEARCH & CATEGORIES ====================
@api_router.get("/search", response_model=List[ItemWithLike])
async def search_items(request: Request, q: str = "", category: str = "", skip: int = 0, limit: int = 20):
    user = await get_current_user(request)
    
    query = {}
    if q:
        query["$or"] = [
            {"title": {"$regex": q, "$options": "i"}},
            {"description": {"$regex": q, "$options": "i"}},
            {"brand": {"$regex": q, "$options": "i"}}
        ]
    if category:
        query["category"] = category
    
    items = await db.items.find(query, {"_id": 0}).sort("created_at", -1).skip(skip).limit(limit).to_list(limit)
    
    # Get liked items
    liked_items = await db.likes.find({"user_id": user["user_id"]}, {"_id": 0}).to_list(1000)
    liked_item_ids = {like["item_id"] for like in liked_items}
    
    result = []
    for item in items:
        if isinstance(item["created_at"], str):
            item["created_at"] = datetime.fromisoformat(item["created_at"])
        result.append(ItemWithLike(**item, is_liked=item["item_id"] in liked_item_ids))
    
    return result

@api_router.get("/categories", response_model=List[Category])
async def get_categories(request: Request):
    await get_current_user(request)
    
    # Aggregate items by category
    pipeline = [
        {"$group": {"_id": "$category", "count": {"$sum": 1}}},
        {"$sort": {"count": -1}}
    ]
    
    results = await db.items.aggregate(pipeline).to_list(100)
    
    return [Category(name=r["_id"], count=r["count"]) for r in results if r["_id"]]

# ==================== MESSAGING ROUTES ====================
@api_router.post("/messages", response_model=Message)
async def send_message(data: MessageCreate, request: Request):
    user = await get_current_user(request)
    
    # Create conversation ID (sorted user IDs)
    participants = sorted([user["user_id"], data.receiver_id])
    conversation_id = f"conv_{participants[0]}_{participants[1]}"
    
    # Create or update conversation
    message_content = data.content
    now = datetime.now(timezone.utc)
    
    await db.conversations.update_one(
        {"conversation_id": conversation_id},
        {
            "$set": {
                "participants": participants,
                "last_message": message_content,
                "last_message_time": now,
                "updated_at": now
            },
            "$setOnInsert": {"created_at": now}
        },
        upsert=True
    )
    
    # Create message
    message_doc = {
        "message_id": f"msg_{uuid.uuid4().hex[:12]}",
        "conversation_id": conversation_id,
        "sender_id": user["user_id"],
        "receiver_id": data.receiver_id,
        "content": message_content,
        "created_at": now.isoformat()
    }
    
    await db.messages.insert_one(message_doc)
    
    message_doc["created_at"] = datetime.fromisoformat(message_doc["created_at"])
    return Message(**message_doc)

@api_router.get("/conversations", response_model=List[Dict[str, Any]])
async def get_conversations(request: Request):
    user = await get_current_user(request)
    
    conversations = await db.conversations.find(
        {"participants": user["user_id"]},
        {"_id": 0}
    ).sort("updated_at", -1).to_list(100)
    
    result = []
    for conv in conversations:
        # Get other user
        other_user_id = [p for p in conv["participants"] if p != user["user_id"]][0]
        other_user = await db.users.find_one({"user_id": other_user_id}, {"_id": 0, "user_id": 1, "name": 1, "picture": 1})
        
        result.append({
            "conversation_id": conv["conversation_id"],
            "other_user": other_user,
            "last_message": conv.get("last_message"),
            "last_message_time": conv.get("last_message_time"),
            "updated_at": conv["updated_at"]
        })
    
    return result

@api_router.get("/conversations/{conversation_id}/messages", response_model=List[Message])
async def get_messages(conversation_id: str, request: Request, skip: int = 0, limit: int = 50):
    user = await get_current_user(request)
    
    # Verify user is part of conversation
    conv = await db.conversations.find_one({"conversation_id": conversation_id}, {"_id": 0})
    if not conv or user["user_id"] not in conv["participants"]:
        raise HTTPException(status_code=403, detail="Not authorized")
    
    messages = await db.messages.find(
        {"conversation_id": conversation_id},
        {"_id": 0}
    ).sort("created_at", -1).skip(skip).limit(limit).to_list(limit)
    
    result = []
    for msg in reversed(messages):
        if isinstance(msg["created_at"], str):
            msg["created_at"] = datetime.fromisoformat(msg["created_at"])
        result.append(Message(**msg))
    
    return result

# ==================== DUMMY PAYMENT ====================
@api_router.post("/payment/checkout")
async def checkout(request: Request):
    data = await request.json()
    item_id = data.get("item_id")
    
    user = await get_current_user(request)
    
    item = await db.items.find_one({"item_id": item_id}, {"_id": 0})
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    
    if item["is_sold"]:
        raise HTTPException(status_code=400, detail="Item already sold")
    
    # Dummy payment - just mark as sold
    await db.items.update_one(
        {"item_id": item_id},
        {"$set": {"is_sold": True}}
    )
    
    # Create order record
    order_doc = {
        "order_id": f"order_{uuid.uuid4().hex[:12]}",
        "item_id": item_id,
        "buyer_id": user["user_id"],
        "seller_id": item["seller_id"],
        "price": item["price"],
        "status": "completed",
        "created_at": datetime.now(timezone.utc)
    }
    await db.orders.insert_one(order_doc)
    
    return {"message": "Payment successful", "order_id": order_doc["order_id"]}

app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()
