from datetime import datetime, timedelta
from typing import Optional
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.core.config import settings
from app.core.database import get_db
from app.models.database import User, APIKey

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme for Swagger UI
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

# HTTP Bearer scheme for API keys
http_bearer = HTTPBearer(auto_error=False)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Create JWT access token"""
    
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    
    return encoded_jwt


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    """Hash password"""
    
    return pwd_context.hash(password)


async def decode_token(token: str) -> dict:
    """Decode and validate JWT token"""
    
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        
        username: str = payload.get("sub")
        user_id: str = payload.get("user_id")
        
        if username is None or user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid authentication credentials",
                headers={"WWW-Authenticate": "Bearer"}
            )
        
        return {"username": username, "user_id": user_id}
        
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"}
        )


async def get_user_by_username(username: str, db: AsyncSession) -> Optional[User]:
    """Get user by username or email"""
    
    user = await db.scalar(
        select(User).where(
            and_(
                User.username == username,
                User.is_active == True
            )
        )
    )
    
    if not user:
        user = await db.scalar(
            select(User).where(
                and_(
                    User.email == username,
                    User.is_active == True
                )
            )
        )
    
    return user


async def get_user_by_id(user_id: str, db: AsyncSession) -> Optional[User]:
    """Get user by ID"""
    
    return await db.scalar(
        select(User).where(
            and_(
                User.id == user_id,
                User.is_active == True
            )
        )
    )


async def verify_api_key(api_key: str, db: AsyncSession) -> Optional[User]:
    """Verify API key and return associated user"""
    
    import hashlib
    
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    
    api_key_record = await db.scalar(
        select(APIKey).where(
            and_(
                APIKey.key_hash == key_hash,
                APIKey.is_active == True
            )
        )
    )
    
    if not api_key_record:
        return None
    
    # Check expiration
    if api_key_record.expires_at and api_key_record.expires_at < datetime.utcnow():
        return None
    
    # Update last used timestamp
    api_key_record.last_used_at = datetime.utcnow()
    await db.commit()
    
    return api_key_record.user


async def get_current_user_from_token(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db)
) -> User:
    """Get current user from JWT token"""
    
    token_data = await decode_token(token)
    user = await get_user_by_username(token_data["username"], db)
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    return user


async def get_current_user_from_api_key(
    credentials: HTTPAuthorizationCredentials = Depends(http_bearer),
    db: AsyncSession = Depends(get_db)
) -> Optional[User]:
    """Get current user from API key"""
    
    if not credentials:
        return None
    
    api_key = credentials.credentials
    
    if not api_key.startswith("cn_"):
        return None
    
    user = await verify_api_key(api_key, db)
    return user


async def get_current_user(
    token_user: User = Depends(get_current_user_from_token),
    api_key_user: User = Depends(get_current_user_from_api_key),
    db: AsyncSession = Depends(get_db)
) -> User:
    """Get current user from either JWT token or API key"""
    
    if token_user:
        return token_user
    
    if api_key_user:
        return api_key_user
    
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"}
    )


async def get_current_user_optional(
    token: Optional[str] = Depends(oauth2_scheme),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(http_bearer),
    db: AsyncSession = Depends(get_db)
) -> Optional[User]:
    """Get current user if authenticated, otherwise return None"""
    
    try:
        if token:
            return await get_current_user_from_token(token, db)
        elif credentials:
            return await get_current_user_from_api_key(credentials, db)
    except HTTPException:
        pass
    
    return None


async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """Get current active user"""
    
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
    
    return current_user


async def get_current_superuser(current_user: User = Depends(get_current_user)) -> User:
    """Get current superuser"""
    
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not enough permissions"
        )
    
    return current_user


class AuthService:
    """Authentication service"""
    
    @staticmethod
    async def authenticate_user(username: str, password: str, db: AsyncSession) -> Optional[User]:
        """Authenticate user with username and password"""
        
        user = await get_user_by_username(username, db)
        
        if not user:
            return None
        
        if not verify_password(password, user.hashed_password):
            return None
        
        return user
    
    @staticmethod
    async def create_user_token(user: User) -> str:
        """Create access token for user"""
        
        access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        access_token = create_access_token(
            data={"sub": user.username, "user_id": str(user.id)},
            expires_delta=access_token_expires
        )
        
        return access_token
    
    @staticmethod
    async def refresh_user_token(current_user: User) -> str:
        """Refresh access token for user"""
        
        return await AuthService.create_user_token(current_user)


# Export auth service
auth_service = AuthService()