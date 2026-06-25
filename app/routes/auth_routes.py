# app/routes/auth_routes.py
from fastapi import APIRouter, HTTPException, status, Depends, Request
from app.schemas.auth_schema import (
    UserRegisterSchema, 
    UserLoginSchema, 
    RefreshTokenSchema,
    TokenResponseSchema,
    UserResponseSchema,
    SuccessResponseSchema,
    UserRegisterResponseSchema
)
from app.services.auth_service import auth_service
from app.utils.auth_middleware import JWTBearer, get_current_user
from datetime import datetime

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post(
    "/register",
    response_model=UserRegisterResponseSchema,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user",
    description="Create a new user account with full name, email, mobile, and password"
)
async def register_user(user_data: UserRegisterSchema):
    """
    Register a new user:
    - **full_name**: Full name (min 2 characters)
    - **email**: Valid email address
    - **mobile**: 10-digit mobile number starting with 6-9
    - **password**: Strong password with uppercase, lowercase, digit, special char
    - **confirm_password**: Must match password
    """
    success, auth_data, error = auth_service.register_user(user_data.dict())
    
    if not success:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=error
        )

    if auth_data is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Registration succeeded but no authentication data was returned."
        )

    return UserRegisterResponseSchema(**auth_data)

@router.post(
    "/login",
    response_model=TokenResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Login user",
    description="Authenticate user with email and password to get access and refresh tokens"
)
async def login_user(credentials: UserLoginSchema):
    """
    Login user:
    - **email**: Registered email address
    - **password**: Account password
    """
    success, tokens, error = auth_service.login_user(
        credentials.email,
        credentials.password
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=error,
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Safety check (fixes Pylance type warning)
    if tokens is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Login succeeded but no authentication tokens were returned."
        )

    return TokenResponseSchema(**tokens)

@router.post(
    "/refresh",
    response_model=TokenResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Refresh access token",
    description="Get a new access token using refresh token"
)
async def refresh_token(refresh_data: RefreshTokenSchema):
    """
    Refresh access token:
    - **refresh_token**: Valid refresh token
    """
    success, tokens, error = auth_service.refresh_access_token(
        refresh_data.refresh_token
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=error,
            headers={"WWW-Authenticate": "Bearer"}
        )

    # Safety check (fixes Pylance type warning)
    if tokens is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Token refresh succeeded but no tokens were returned."
        )

    return TokenResponseSchema(**tokens)


@router.get(
    "/me",
    response_model=UserResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Get current user profile",
    description="Get authenticated user's profile information",
    dependencies=[Depends(JWTBearer())]
)
async def get_current_user_profile(request: Request):
    """
    Get current user profile:
    - Requires valid access token in Authorization header
    """
    user = await get_current_user(request)
    
    # Format the response
    return UserResponseSchema(
        id=user["_id"],
        full_name=user["full_name"],
        email=user["email"],
        mobile=user["mobile"],
        is_active=user.get("is_active", True),
        created_at=str(user.get("created_at", datetime.utcnow()))
    )

@router.post(
    "/logout",
    response_model=SuccessResponseSchema,
    status_code=status.HTTP_200_OK,
    summary="Logout user",
    description="Logout user (client should discard tokens)",
    dependencies=[Depends(JWTBearer())]
)
async def logout_user():
    """
    Logout user:
    - Client should remove stored tokens
    - Server-side token invalidation can be added using token blacklist
    """
    return SuccessResponseSchema(
        message="Successfully logged out. Please discard your tokens."
    )