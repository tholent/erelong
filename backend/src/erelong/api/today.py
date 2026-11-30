from fastapi import APIRouter, Depends

from erelong.features import require_feature

router = APIRouter(
    prefix="/api/v1", tags=["today"], dependencies=[Depends(require_feature("today"))]
)
