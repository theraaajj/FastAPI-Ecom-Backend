
from enum import Enum as PyEnum
from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime
import app.models
from .models import UserRole, OrderStatus 



# # ------------------ Address Schemas ------------------

class AddressBase(BaseModel):
    user_id: int
    address_line1: str
    address_line2: Optional[str] = None
    city: str
    state: str
    country: str = "India"
    postal_code: str
    is_default_shipping: Optional[bool] = False
    is_default_billing: Optional[bool] = False

    class Config:
        from_attributes = True


class AddressCreate(AddressBase):
    pass


class Address(AddressBase):
    address_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# Schema for a user creating their OWN address
class AddressCreateByUser(BaseModel):
    address_line1: str
    address_line2: Optional[str] = None
    city: str
    state: str
    country: str = "India"
    postal_code: str
    is_default_shipping: Optional[bool] = False
    is_default_billing: Optional[bool] = False

# Schema for updating address details (by user or admin)
class AddressUpdate(BaseModel):
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = None
    postal_code: Optional[str] = None
    is_default_shipping: Optional[bool] = None
    is_default_billing: Optional[bool] = None


# # ------------------ OrderDetail Schemas ------------------

class OrderDetailBase(BaseModel):
    product_id: int
    quantity: int


class OrderDetailCreate(OrderDetailBase):
    pass


class OrderDetail(OrderDetailBase):
    order_detail_id: int
    order_id: int  # Links back to the parent order table
    price_at_purchase: float
    created_at: datetime

    class Config:
        from_attributes = True


# # ------------------ Order Schemas ------------------

# class OrderCreate(BaseModel):
#     user_id: int
#     shipping_address_id: int
#     billing_address_id: int

#     # The list of items being purchased
#     items: List[OrderDetailCreate]  # Uses the list of line items defined above


class OrderStatusSchema(str, PyEnum):
    pending = "pending"
    processing = "processing"
    shipped = "shipped"
    delivered = "delivered"
    cancelled = "cancelled"

class OrderCreateByUser(BaseModel): 
    shipping_address_id: int
    billing_address_id: int
    items: List[OrderDetailCreate]



### -------------------------------------------------------------


# from pydantic import BaseModel, EmailStr
# from typing import List, Optional
# from datetime import datetime
# # Make sure to import your enums from your models file
# from .models import UserRole, OrderStatus 

# ------------------ User Schemas ------------------
class UserBase(BaseModel):
    email: EmailStr
    first_name: str
    last_name: str
    phone_number: Optional[str] = None

class UserCreate(UserBase):
    password: str

class User(UserBase):
    user_id: int
    role: UserRole
    created_at: datetime
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class AdminUserCreate(UserBase):
    password: str
    role: UserRole 



## ------------------ Inventory Schemas ------------------

# this will be returned when showing inventory details
class Inventory(BaseModel):
    stock_quantity: int
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True



### ----------------------REVIEWS------------------------------

# to show who wrote the review
class Reviewer(BaseModel):
    user_id: int
    first_name: str
    last_name: str

    class Config:
        from_attributes = True

# full review response model
class Review(BaseModel):
    review_id: int
    rating: int
    comment: Optional[str] = None
    created_at: datetime
    owner: Reviewer  # Nested user details

    class Config:
        from_attributes = True

# schema for creating a new review
class ReviewCreate(BaseModel):
    rating: int
    comment: Optional[str] = None


# ------------------ Product Schemas ------------------
class ProductBase(BaseModel):
    name: str
    description: str
    brand: Optional[str] = None
    price: float
    discount_price: Optional[float] = None
    is_active: Optional[bool] = True
    category_name: str
    subcategory_name: Optional[str] = None

    class Config:
        from_attributes = True

class ProductCreate(ProductBase):
    # Admin must provide the starting stock when creating a product
    stock_quantity: int

class Product(ProductBase):
    product_id: int
    created_at: datetime
    updated_at: Optional[datetime] = None
    inventory: Optional[Inventory] = None  

    reviews: list[Review] = []  # List of reviews for the product

    class Config:
        from_attributes = True

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    price: Optional[float] = None
    discount_price: Optional[float] = None
    is_active: Optional[bool] = None
    category_name: Optional[str] = None
    subcategory_name: Optional[str] = None
    
    # This allows an admin to update the stock level
    stock_quantity: Optional[int] = None



# ------------------------- Order Schemas ----------------------------------------
# (Needed for the "Place Order" endpoint)

class OrderDetail(BaseModel):
    """
    Schema for returning a single item within an order.
    """
    order_detail_id: int
    product_id: int
    quantity: int
    price_at_purchase: float
    
    # This nests the full product details inside the order detail
    product: Product  

    class Config:
        from_attributes = True


class Order(BaseModel):
    """
    Schema for returning a full order.
    """
    order_id: int
    user_id: int
    shipping_address_id: int
    billing_address_id: int
    order_date: datetime
    total_amount: float
    status: OrderStatus
    
    # This nests the list of order items inside the order
    details: List[OrderDetail] = []

    class Config:
        from_attributes = True


class OrderUpdate(BaseModel):
    status: app.models.OrderStatus


class OrderCreate(BaseModel):
    """
    Schema for creating a new order.
    User just needs to provide their address IDs.
    """
    shipping_address_id: int
    billing_address_id: int


# --------------------------Cart Schemas-------------------------------

class CartItemBase(BaseModel):
    product_id: int
    quantity: int = 1

class CartItemCreate(CartItemBase):
    """
    Schema for adding an item to the cart.
    """
    pass


class CartItem(CartItemBase):
    """
    Schema for returning a cart item.
    """
    cart_item_id: int
    
    # Nests the product details inside the cart item
    product: Product  

    class Config:
        from_attributes = True


class Cart(BaseModel):
    """
    Schema for returning the user's full cart.
    """
    cart_id: int
    user_id: int
    
    # Nests the list of cart items inside the cart
    items: List[CartItem] = []

    class Config:
        from_attributes = True



