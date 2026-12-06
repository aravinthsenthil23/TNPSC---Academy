"""Protected student workspace endpoints enforcing APPROVED + verified status and student permissions."""

from fastapi import APIRouter, Depends

from app.api.deps import AuthContext, require_permissions
from app.models.rbac import PermissionKey
from app.schemas.auth import UserRead
from app.schemas.common import ApiResponse
from app.services.auth_service import serialize_user

router = APIRouter(prefix="/student", tags=["Student Workspace"])


@router.get("/workspace-access", response_model=ApiResponse[dict[str, object]])
async def verify_student_workspace_access(
    ctx: AuthContext = Depends(require_permissions(PermissionKey.ACCESS_STUDENT_LEARNING)),
) -> ApiResponse[dict[str, object]]:
    """Verify approved & email-verified student access to protected learning modules."""
    user_read: UserRead = serialize_user(ctx.user)
    return ApiResponse(
        data={
            "access_granted": True,
            "user": user_read.model_dump(mode="json"),
        }
    )
