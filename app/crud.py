from sqlalchemy.orm import Session, selectinload
from typing import List, Optional
from . import models, schemas
from auth import utils as auth_util
from .models import UserRole
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException, status


def get_user(db: Session, user_id: int) -> Optional[models.User]:
    db_user = db.query(models.User).filter(models.User.user_id == user_id).first()    
    return db_user


def get_users(db: Session, skip: int = 0, limit: int = 100) -> List[models.User]:
    # result as list of models.user object
    db_users = db.query(models.User).offset(skip).limit(limit).all()
    return db_users


def get_user_by_email(db: Session, email: str) -> Optional[models.User]:
    db_user = db.query(models.User).filter(models.User.email == email).first()
    return db_user


def create_user(db: Session, user: schemas.UserCreate) -> models.User:
    safe_password_string = user.password[:72]
    hashed_password = auth_util.hash_password(safe_password_string)

    db_user = models.User(
        email=user.email,
        password_hash=hashed_password,
        first_name=user.first_name,
        last_name=user.last_name,
        phone_number=user.phone_number,
    )

    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def create_user_with_role(db: Session, user: schemas.AdminUserCreate, role: UserRole) -> models.User:
    safe_password_string = user.password[:72]
    hashed_password = auth_util.hash_password(safe_password_string)

    db_user = models.User(
        email=user.email,
        password_hash=hashed_password,
        first_name=user.first_name,
        last_name=user.last_name,
        phone_number=user.phone_number,
        role=role
    ) 

    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user



from sqlalchemy.orm import joinedload
def get_product(db: Session, product_id: int) -> Optional[models.Product]:
    """
    Gets a product by its ID, and "eagerly loads" its
    inventory record in the same query for efficiency.
    """
    db_product = db.query(models.Product)\
                   .options(
                       joinedload(models.Product.inventory),
                       joinedload(models.Product.reviews).joinedload(models.Review.owner)
                   )\
                   .filter(models.Product.product_id == product_id)\
                   .first()
    return db_product

# new helper function
def get_inventory_by_product_id(db: Session, product_id: int):
    return db.query(models.Inventory)\
             .filter(models.Inventory.product_id == product_id)\
             .first()


def create_product(db: Session, product: schemas.ProductCreate) -> models.Product:
    
    # pydantic model to dict
    product_data = product.model_dump()
    
    # pop() to remove stock_quantity. We'll use this value
    # for the inventory table, but we can't pass it to the Product.
    stock_quantity = product_data.pop('stock_quantity')
    db_product = models.Product(**product_data) # unpacking the remaining fields # creating the Product object with the remaining data
    db.add(db_product)       # add the product to the session
    db.flush()       # flush gets the new product_id.

    # inventory object linking it to the new product
    db_inventory = models.Inventory(product_id=db_product.product_id, stock_quantity=stock_quantity)
    
    db.add(db_inventory)       # adding the inventory to the session
   
    # saves both the product and inventory at the same time.
    db.commit()       # if one fails, both are rolled back.
    db.refresh(db_product)
    
    return db_product


def get_filtered_products(
    db: Session,
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    skip: int = 0,
    limit: int = 100
) -> List[models.Product]:
    query = db.query(models.Product)

    if category:
        query = query.filter(models.Product.category_name.ilike(f"%{category}%"))

    if subcategory:
        query = query.filter(models.Product.subcategory_name.ilike(f"%{subcategory}%"))

    db_products = query.offset(skip).limit(limit).all()
    return db_products


# New function to update product details (only by admin)
def update_product(db: Session, product_id: int, product_update: schemas.ProductUpdate) -> Optional[models.Product]:
    
    # gets the product (and its inventory) to update from the DB
    db_product = get_product(db, product_id=product_id)
    if not db_product:
        return None

    # gets a dictionary of the fields to update
    update_data = product_update.model_dump(exclude_unset=True)

    # checks if 'stock_quantity' is in the update data
    if 'stock_quantity' in update_data:
        new_stock = update_data.pop('stock_quantity')    # to be handled separately
        inventory_record = db_product.inventory
        
        if inventory_record:
            inventory_record.stock_quantity = new_stock     # If it exists, just update the stock
        else:
            inventory_record = models.Inventory(product_id=product_id, stock_quantity=new_stock)
            # If no inventory record exists, create one

            db.add(inventory_record)

    for key, value in update_data.items():
        setattr(db_product, key, value)
    db.add(db_product)
    db.commit()
    db.refresh(db_product)

    return db_product



def delete_product(db: Session, product_id: int) -> bool:
    db_product = get_product(db, product_id=product_id)
    
    if not db_product:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    try:
        db.delete(db_product)
        db.commit()
    except IntegrityError:
        # Rollback the session to a clean state
        db.rollback() 
        
        # Raise a specific HTTP error that explains what happened
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot delete product. It is referenced by an existing order or cart.")
        
    return True






# Address and Order CRUD operations
def get_address(db: Session, address_id: int) -> Optional[models.Address]:
    db_address = db.query(models.Address).filter(models.Address.address_id == address_id).first()
    return db_address


# Update an address (by owner or admin)
def update_address(db: Session, address_id: int, address_update: schemas.AddressUpdate) -> models.Address:
    db_address = get_address(db, address_id=address_id)
    # The check for existence and ownership is now in main.py, so we can proceed.
    update_data = address_update.model_dump(exclude_unset=True)
    
    for key, value in update_data.items():
        setattr(db_address, key, value)

    db.add(db_address)
    db.commit()
    db.refresh(db_address)
    return db_address


# Delete an address (by owner or admin)
def delete_address(db: Session, address_id: int) -> bool:
    db_address = get_address(db, address_id=address_id)
    # Ownership check is in main.py
    db.delete(db_address)
    db.commit()
    return True


# Get all addresses for a specific user
def get_addresses_by_user(
    db: Session,
    user_id: int,
    skip: int = 0,
    limit: int = 100
) -> List[models.Address]:
    db_addresses = (
        db.query(models.Address)
        .filter(models.Address.user_id == user_id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return db_addresses

# Create address for a specific user
def create_address(db: Session, address: schemas.AddressCreateByUser, user_id: int) -> models.Address:

    # we create a dictionary from the schema and add the secured user_id to it.
    address_data = address.model_dump()
    address_data["user_id"] = user_id

    db_address = models.Address(**address_data)

    db.add(db_address)
    db.commit()
    db.refresh(db_address)
    return db_address


def create_order(db: Session, order: schemas.OrderCreateByUser, user_id: int) -> Optional[models.Order]:
    db_user = db.query(models.User).filter(models.User.user_id == user_id).first()
    if not db_user:
        return {"error": f"User ID {user_id} not found."}

    # for shipping
    db_shipping_address = db.query(models.Address).filter(
        models.Address.address_id == order.shipping_address_id
    ).first()
    if not db_shipping_address:
        return {"error": f"Shipping Address ID {order.shipping_address_id} not found."}

    # for billing
    db_billing_address = db.query(models.Address).filter(
        models.Address.address_id == order.billing_address_id
    ).first()
    if not db_billing_address:
        return {"error": f"Billing Address ID {order.billing_address_id} not found."}

    # This list will hold the final OrderDetail model objects
    db_details = []
    total_amount = 0.0

    for item in order.items:
        db_product = get_product(db, product_id=item.product_id)

        if not db_product:
            return {"error": f"Product ID {item.product_id} not found."}

        if item.quantity <= 0:
            return {"error": f"Quantity for Product ID {item.product_id} must be positive."}

        item_price = db_product.discount_price if db_product.discount_price is not None else db_product.price

        line_total = item_price * item.quantity
        total_amount += line_total

        db_detail = models.OrderDetail(
            product_id=item.product_id,
            quantity=item.quantity,
            price_at_purchase=item_price
        )
        db_details.append(db_detail)

    db_order = models.Order(
        user_id=user_id,
        shipping_address_id=order.shipping_address_id,
        billing_address_id=order.billing_address_id,
        total_amount=total_amount,
        # status defaults to OrderStatus.pending as defined in models.py
    )

    db_order.details.extend(db_details)

    db.add(db_order)
    db.commit()
    db.refresh(db_order)

    return db_order


def get_order(db: Session, order_id: int) -> Optional[models.Order]:
    db_order = db.query(models.Order).filter(models.Order.order_id == order_id).first()
    return db_order


def get_user_orders(db: Session, user_id: int, skip: int = 0, limit: int = 100) -> List[models.Order]:
    db_orders = (
        db.query(models.Order)
        .filter(models.Order.user_id == user_id)
        .offset(skip)
        .limit(limit)
        .all()
    )
    return db_orders



### -----------------------------------------------------------------------------
# for cart functionality

def get_cart_by_user_id(db: Session, user_id: int):
    """
    Fetches a user's cart (without creating one).
    Used in the order process.
    """
    return db.query(models.Cart).filter(models.Cart.user_id == user_id).first()


def get_or_create_cart(db: Session, user_id: int) -> models.Cart:
    """
    Gets a user's cart. If it doesn't exist, it creates one.
    """
    db_cart = db.query(models.Cart).filter(models.Cart.user_id == user_id).first()
    
    if not db_cart:
        db_cart = models.Cart(user_id=user_id)
        db.add(db_cart)
        db.commit()
        db.refresh(db_cart)
    return db_cart


def add_item_to_cart(db: Session, cart_id: int, product_id: int, quantity: int):
    """
    Adds an item to the cart.
    If the item already exists, its quantity is updated.
    """
    # Check if this product is already in the cart
    db_item = db.query(models.CartItem).filter(
        models.CartItem.cart_id == cart_id,
        models.CartItem.product_id == product_id
    ).first()
    
    if db_item:
        # If it exists, update the quantity
        db_item.quantity += quantity
    else:
        # If not, create a new cart item
        db_item = models.CartItem(
            cart_id=cart_id,
            product_id=product_id,
            quantity=quantity
        )
        db.add(db_item)
    
    db.commit()
    db.refresh(db_item)
    return db_item


def remove_item_from_cart(db: Session, cart_id: int, cart_item_id: int):
    """
    Finds and deletes an item from the cart.
    Does NOT commit the transaction.
    """
    # Find the specific item in the user's specific cart
    db_item = db.query(models.CartItem).filter(
        models.CartItem.cart_item_id == cart_item_id,
        models.CartItem.cart_id == cart_id
    ).first()
    
    if db_item:
        db.delete(db_item)
        # NO db.commit() HERE
        return db_item  # Return the item to signal success
    
    return None # Return None if not found


def clear_cart(db: Session, cart_id: int):
    """
    Deletes all CartItems associated with a cart.
    Used after an order is placed.
    """
    db.query(models.CartItem).filter(models.CartItem.cart_id == cart_id).delete(synchronize_session=False)
    db.commit()


### ------------------------------------REVIEWS------------------------------------------------

# checks if user has purchased a product, used for review eligibility
def check_user_purchase(db: Session, user_id: int, product_id: int) -> bool:
    """
    Checks if a user has ever purchased a specific product.
    """
    purchase = db.query(models.OrderDetail)\
                   .join(models.Order)\
                   .filter(
                       models.Order.user_id == user_id,
                       models.OrderDetail.product_id == product_id
                   )\
                   .first()
    return purchase is not None


# create a review
def create_review(db: Session, review: schemas.ReviewCreate, user_id: int, product_id: int) -> models.Review:
    
    # Check for purchase first
    has_purchased = check_user_purchase(db, user_id=user_id, product_id=product_id)
    if not has_purchased:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only review products you have purchased."
        )

    # Check if user already reviewed this product
    existing_review = db.query(models.Review).filter(
        models.Review.user_id == user_id,
        models.Review.product_id == product_id
    ).first()
    
    if existing_review:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a review for this product."
        )

    # Create the new review
    db_review = models.Review(
        **review.model_dump(),
        user_id=user_id,
        product_id=product_id
    )
    db.add(db_review)
    db.commit()
    db.refresh(db_review)
    return db_review


# get reviews for a product
def get_reviews_by_product_id(db: Session, product_id: int, skip: int = 0, limit: int = 100) -> list[models.Review]:
    """
    Gets all reviews for a specific product.
    Eager-loads the 'owner' relationship to prevent N+1 queries.
    Orders by newest first.
    """
    all_reviews = db.query(models.Review)\
             .options(joinedload(models.Review.owner))\
             .filter(models.Review.product_id == product_id)\
             .order_by(models.Review.created_at.desc())\
             .offset(skip)\
             .limit(limit)\
             .all()
    return all_reviews

# get a single review by its ID
def get_review_by_id(db: Session, review_id: int) -> Optional[models.Review]:
    """
    Gets a single review by its ID.
    """
    return db.query(models.Review).filter(models.Review.review_id == review_id).first()

# delete a review
def delete_review(db: Session, review: models.Review):
    """
    Deletes a review object from the database.
    """
    db.delete(review)
    db.commit()
    return


### ------------------------------------Order status update------------------------------------------------
def get_order_by_id(db: Session, order_id: int) -> Optional[models.Order]:
    """
    Gets a single order by its ID.
    Eager-loads the details (which you need for restocking).
    """
    order = db.query(models.Order)\
             .options(joinedload(models.Order.details))\
             .filter(models.Order.order_id == order_id)\
             .first()
    return order

def update_order_status(db: Session, order_id: int, new_status: models.OrderStatus) -> Optional[models.Order]:
    """
    Finds an order and updates its status.
    Includes logic to restock items if an order is cancelled.
    """
    # Use the function above to get the order and its details
    db_order = get_order_by_id(db, order_id=order_id)
    
    if not db_order:
        return None
    
    # --- Restock Logic ---
    # Check if the status is changing TO "cancelled"
    # and that it wasn't already "pending" (since pending orders haven't removed stock)
    
    is_being_cancelled = new_status == models.OrderStatus.cancelled
    was_not_pending_or_cancelled = db_order.status not in [models.OrderStatus.pending, models.OrderStatus.cancelled]
    
    if is_being_cancelled and was_not_pending_or_cancelled:
        # Loop through the order's items and add them back to stock
        # We lock the inventory rows to prevent race conditions
        for detail in db_order.details:
            inventory = db.query(models.Inventory)\
                          .filter(models.Inventory.product_id == detail.product_id)\
                          .with_for_update()\
                          .first()
            if inventory:
                inventory.stock_quantity += detail.quantity
        
    db_order.status = new_status
    
    db.commit()
    db.refresh(db_order)
    return db_order