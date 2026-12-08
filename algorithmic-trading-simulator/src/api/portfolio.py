
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.core.database import get_db
from src.core.security import get_current_user
from src.schemas.portfolio import PortfolioResponse
from src.services.portfolio_service import PortfolioService


router = APIRouter(
    prefix="/api/portfolio",
    tags=["Portfolio"],
)


@router.get(
    "/",
    response_model=PortfolioResponse,
)
def get_portfolio(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    try:
        return PortfolioService.get_user_portfolio(
            db=db,
            user_id=current_user.id,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )
