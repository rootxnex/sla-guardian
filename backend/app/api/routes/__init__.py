from .complaints import router as complaints_router
from .operations import router as operations_router
from .auth import router as auth_router
from .complaints import router as complaints_router
from .operations import router as operations_router

__all__ = ["auth_router", "complaints_router", "operations_router"]
