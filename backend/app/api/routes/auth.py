from fastapi import APIRouter, HTTPException

from ...core.auth import login
from ...schemas.complaints import LoginRequest

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login")
def sign_in(request: LoginRequest):
    result = login(request.username, request.password)
    if not result:
        raise HTTPException(401, "Invalid username or password")
    token, actor = result
    return {"access_token": token, "token_type": "bearer", "user": {"username": actor.username, "role": actor.role, "customer_id": actor.customer_id}}
