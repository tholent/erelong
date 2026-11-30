from fastapi import APIRouter, Depends

from erelong.features import require_feature

router = APIRouter(
    prefix="/api/v1", tags=["boards"], dependencies=[Depends(require_feature("boards"))]
)
