from datetime import datetime, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from app.core.auth import (
    create_access_token, get_current_user, verify_password, get_password_hash
)
from app.core.config import settings
from app.core.database import get_db
from app.models.database import User, APIKey
from app.schemas.auth import (
    UserCreate, UserResponse, UserLogin, TokenResponse,
    APIKeyCreate, APIKeyResponse, APIKeyWithSecret
)

router = APIRouter()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_user(
    user: UserCreate,
    response: Response,
    db: AsyncSession = Depends(get_db)
):
    """Register a new user"""
    
    # Check if user already exists
    existing_user = await db.scalar(
        select(User).where(
            and_(
                User.email == user.email,
                User.username == user.username
            )
        )
    )
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User with this email or username already exists"
        )
    
    # Create new user
    hashed_password = get_password_hash(user.password)
    
    db_user = User(
        email=user.email,
        username=user.username,
        hashed_password=hashed_password,
        full_name=user.full_name
    )
    
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)
    
    # Create access token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": db_user.username, "user_id": str(db_user.id)},
        expires_delta=access_token_expires
    )
    
    # Set HTTP-only cookie
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax"
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(db_user)
    )


@router.post("/login", response_model=TokenResponse)
async def login_user(
    response: Response,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db)
):
    """Login user and return access token"""
    
    # Get user by username or email
    user = await db.scalar(
        select(User).where(
            and_(
                User.username == form_data.username,
                User.is_active == True
            )
        )
    )
    
    if not user:
        user = await db.scalar(
            select(User).where(
                and_(
                    User.email == form_data.username,
                    User.is_active == True
                )
            )
        )
    
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    # Create access token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "user_id": str(user.id)},
        expires_delta=access_token_expires
    )
    
    # Set HTTP-only cookie
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax"
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user)
    )


@router.post("/logout")
async def logout_user(response: Response):
    """Logout user by clearing cookie"""
    
    response.delete_cookie("access_token")
    return {"message": "Successfully logged out"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user)
):
    """Get current user information"""
    
    return UserResponse.model_validate(current_user)


@router.put("/me", response_model=UserResponse)
async def update_current_user(
    user_update: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Update current user information"""
    
    # Update allowed fields only
    allowed_fields = ["full_name", "email"]
    
    for field in allowed_fields:
        if field in user_update:
            setattr(current_user, field, user_update[field])
    
    current_user.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(current_user)
    
    return UserResponse.model_validate(current_user)


@router.post("/api-keys", response_model=APIKeyWithSecret, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    api_key_create: APIKeyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Create a new API key"""
    
    import secrets
    import hashlib
    
    # Generate API key
    api_key = f"cn_{secrets.token_urlsafe(32)}"
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    
    # Create API key record
    db_api_key = APIKey(
        user_id=current_user.id,
        key_name=api_key_create.key_name,
        key_hash=key_hash,
        permissions=api_key_create.permissions,
        expires_at=api_key_create.expires_at
    )
    
    db.add(db_api_key)
    await db.commit()
    await db.refresh(db_api_key)
    
    return APIKeyWithSecret(
        id=db_api_key.id,
        key_name=db_api_key.key_name,
        api_key=api_key,  # Only shown once!
        permissions=db_api_key.permissions,
        expires_at=db_api_key.expires_at,
        created_at=db_api_key.created_at
    )


@router.get("/api-keys", response_model=List[APIKeyResponse])
async def list_api_keys(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """List user's API keys"""
    
    query = select(APIKey).where(
        APIKey.user_id == current_user.id
    ).offset(skip).limit(limit)
    
    result = await db.execute(query)
    api_keys = result.scalars().all()
    
    # Add key prefix for display
    api_key_responses = []
    for api_key in api_keys:
        key_prefix = f"cn_{api_key.key_hash[:8]}..."
        api_key_responses.append(
            APIKeyResponse(
                id=api_key.id,
                key_name=api_key.key_name,
                key_prefix=key_prefix,
                permissions=api_key.permissions,
                is_active=api_key.is_active,
                last_used_at=api_key.last_used_at,
                expires_at=api_key.expires_at,
                created_at=api_key.created_at
            )
        )
    
    return api_key_responses


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(
    key_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Delete an API key"""
    
    query = select(APIKey).where(
        and_(
            APIKey.id == key_id,
            APIKey.user_id == current_user.id
        )
    )
    
    result = await db.execute(query)
    api_key = result.scalar_one_or_none()
    
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found"
        )
    
    await db.delete(api_key)
    await db.commit()


@router.post("/refresh-token", response_model=TokenResponse)
async def refresh_token(
    response: Response,
    current_user: User = Depends(get_current_user)
):
    """Refresh access token"""
    
    # Create new access token
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": current_user.username, "user_id": str(current_user.id)},
        expires_delta=access_token_expires
    )
    
    # Update cookie
    response.set_cookie(
        key="access_token",
        value=f"Bearer {access_token}",
        httponly=True,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax"
    )
    
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(current_user)
    )


@router.get("/validate-token")
async def validate_token(
    current_user: User = Depends(get_current_user)
):
    """Validate current token"""
    
    return {
        "valid": True,
        "user": UserResponse.model_validate(current_user),
        "expires_at": datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    }