import redis.asyncio as redis
from typing import Optional, Any, Dict
import json
from datetime import timedelta

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RedisClient:
    """Redis client wrapper with connection pooling and error handling"""
    
    def __init__(self):
        self._client: Optional[redis.Redis] = None
        self._pool: Optional[redis.ConnectionPool] = None
    
    async def initialize(self):
        """Initialize Redis connection pool"""
        try:
            self._pool = redis.ConnectionPool.from_url(
                settings.REDIS_URL,
                max_connections=settings.REDIS_POOL_SIZE,
                decode_responses=True
            )
            self._client = redis.Redis(connection_pool=self._pool)
            
            # Test connection
            await self._client.ping()
            logger.info("Redis connection established successfully")
            
        except Exception as e:
            logger.error("Failed to initialize Redis connection", error=str(e))
            raise
    
    async def close(self):
        """Close Redis connection pool"""
        if self._pool:
            await self._pool.disconnect()
            logger.info("Redis connection pool closed")
    
    async def get(self, key: str) -> Optional[str]:
        """Get value from Redis"""
        try:
            return await self._client.get(key)
        except Exception as e:
            logger.error("Redis GET operation failed", key=key, error=str(e))
            return None
    
    async def set(
        self, 
        key: str, 
        value: Any, 
        expire: Optional[int] = None
    ) -> bool:
        """Set value in Redis"""
        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            
            return await self._client.set(key, value, ex=expire)
        except Exception as e:
            logger.error("Redis SET operation failed", key=key, error=str(e))
            return False
    
    async def delete(self, key: str) -> bool:
        """Delete key from Redis"""
        try:
            result = await self._client.delete(key)
            return result > 0
        except Exception as e:
            logger.error("Redis DELETE operation failed", key=key, error=str(e))
            return False
    
    async def exists(self, key: str) -> bool:
        """Check if key exists in Redis"""
        try:
            return await self._client.exists(key)
        except Exception as e:
            logger.error("Redis EXISTS operation failed", key=key, error=str(e))
            return False
    
    async def hget(self, name: str, key: str) -> Optional[str]:
        """Get hash field from Redis"""
        try:
            return await self._client.hget(name, key)
        except Exception as e:
            logger.error("Redis HGET operation failed", name=name, key=key, error=str(e))
            return None
    
    async def hset(self, name: str, key: str, value: Any) -> bool:
        """Set hash field in Redis"""
        try:
            if isinstance(value, (dict, list)):
                value = json.dumps(value)
            
            result = await self._client.hset(name, key, value)
            return result > 0
        except Exception as e:
            logger.error("Redis HSET operation failed", name=name, key=key, error=str(e))
            return False
    
    async def hgetall(self, name: str) -> Dict[str, str]:
        """Get all hash fields from Redis"""
        try:
            return await self._client.hgetall(name)
        except Exception as e:
            logger.error("Redis HGETALL operation failed", name=name, error=str(e))
            return {}
    
    async def publish(self, channel: str, message: Any) -> bool:
        """Publish message to Redis channel"""
        try:
            if isinstance(message, (dict, list)):
                message = json.dumps(message)
            
            result = await self._client.publish(channel, message)
            return result > 0
        except Exception as e:
            logger.error("Redis PUBLISH operation failed", channel=channel, error=str(e))
            return False
    
    async def subscribe(self, channel: str):
        """Subscribe to Redis channel"""
        try:
            pubsub = self._client.pubsub()
            await pubsub.subscribe(channel)
            return pubsub
        except Exception as e:
            logger.error("Redis SUBSCRIBE operation failed", channel=channel, error=str(e))
            return None


# Global Redis client instance
redis_client = RedisClient()