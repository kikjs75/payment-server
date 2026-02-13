from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


from app.models.product import Product  # noqa: E402, F401
from app.models.order import Order  # noqa: E402, F401
from app.models.payment import Payment  # noqa: E402, F401
