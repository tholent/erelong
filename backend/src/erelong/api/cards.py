from fastapi import APIRouter, Depends

from erelong.features import require_feature

router = APIRouter(
    prefix="/api/v1", tags=["cards"], dependencies=[Depends(require_feature("cards"))]
)
