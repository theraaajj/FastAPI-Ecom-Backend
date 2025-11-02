"""
This file is responsible for handling HTTP requests. It has decorators to define the URL paths and HTTP methods they respond to.

It calls the functions from the CRUD layer.

"""
from typing import List, Optional

from fastapi import Body, Response
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from . import crud, models, schemas
from .database import get_db
from auth import utils as auth_util

from sqlalchemy.exc import SQLAlchemyError

from .database import engine
models.Base.metadata.create_all(bind=engine)

app = FastAPI()


@app.post("/token", tags=["Authentication"], summary='Login')
def login_for_access_token(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    user = crud.get_user_by_email(db, email=form_data.username)

    login_password = form_data.password[:72]

    if not user or not auth_util.verify_password(login_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token = auth_util.create_access_token(data={"user_id": user.user_id})

    return {"access_token": access_token, "token_type": "bearer"}


### ----------------------------Endpoints that deal with USERS----------------------------------------------------------------------------------

# Sign Up, creating a new account
@app.post("/users/", response_model=schemas.User, tags=["Users"], status_code=status.HTTP_201_CREATED, summary='Sign Up')
def create_user(user: schemas.UserCreate, db: Session = Depends(get_db)):
    db_user = crud.get_user_by_email(db, email=user.email)

    if db_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    new_user = crud.create_user(db=db, user=user)

    return new_user


# Getting list of all users (admin only)
@app.get("/users/", response_model=List[schemas.User], tags=["Admin"], summary='Get All Users')
def read_users(skip: int = 0, limit: int = 100, db: Session = Depends(get_db), current_user: schemas.User = Depends(auth_util.get_current_admin_user)):
    users = crud.get_users(db, skip=skip, limit=limit)
    return users


# Getting the current user
@app.get("/users/me", response_model=schemas.User, tags=["Users"], summary='Get Current User')
def read_users_me(current_user: models.User = Depends(auth_util.get_current_user)):
    return current_user


# @app.get("/users/{user_id}", response_model=schemas.User, tags=["Users"])
# def read_user(user_id: int, db: Session = Depends(get_db)):
#     db_user = crud.get_user(db, user_id=user_id)

#     if db_user is None:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

#     return db_user


### Creating a new user by admin
@app.post("/admin/users/", response_model=schemas.User, tags=["Admin"], status_code=status.HTTP_201_CREATED)
def create_user_by_admin(
    user: schemas.AdminUserCreate,  # Expects email, password, AND role
    db: Session = Depends(get_db),
    current_admin: models.User = Depends(auth_util.get_current_admin_user) 
):
    
    db_user = crud.get_user_by_email(db, email=user.email)
    if db_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    
    new_user = crud.create_user_with_role(db=db, user=user, role=user.role) 

    return new_user


### Delete a user (admin only)
@app.delete("/admin/users/", response_model=schemas.User, tags=["Admin"], summary="Delete User By Admin")
def delete_user_by_admin(user_id_to_delete: int, db: Session = Depends(get_db), current_admin: models.User = Depends(auth_util.get_current_admin_user)):
    """
    Deletes a user by their ID. 
    This operation is restricted to admin users.
    """
    # Admin check
    if user_id_to_delete == current_admin.user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Admin cannot delete their own account.")
    
    # Find the user to delete
    user_to_delete = db.query(models.User)\
                       .filter(models.User.user_id == user_id_to_delete)\
                       .first()

    # Exception handled if user not found
    if not user_to_delete:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with id {user_id_to_delete} not found.")

    db.delete(user_to_delete)
    db.commit()

    return user_to_delete


### ----------------------------PRODUCTS----------------------------------------------------------------------------------

# Create a new product (admin only)
@app.post("/products/", response_model=schemas.Product, tags=["Admin"], status_code=status.HTTP_201_CREATED, summary='Create New Product')
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db), current_admin_user: models.User = Depends(auth_util.get_current_admin_user)):
    return crud.create_product(db=db, product=product)


@app.get("/products/", response_model=List[schemas.Product], tags=["Products"], summary='Get all products')
def read_products(
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    products = crud.get_filtered_products(
        db,
        category=category,
        subcategory=subcategory,
        skip=skip,
        limit=limit
    )
    return products


# <<<<<<<<<<<<<<<< For updating product details (only by admin) >>>>>>>>>>>>
@app.patch("/products/{product_id}", response_model=schemas.Product, tags=["Admin"])
def update_product(
    product_id: int,
    product_update: schemas.ProductUpdate,
    db: Session = Depends(get_db),
    current_admin_user: models.User = Depends(auth_util.get_current_admin_user)):
    updated_product = crud.update_product(db, product_id=product_id, product_update=product_update)
    if updated_product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return updated_product


# <<<<<<<<<<<< For deleting a product (only by admin) >>>>>>>>
@app.delete("/products/{product_id}", status_code=status.HTTP_200_OK, tags=["Admin"])
def delete_product(product_id: int, db: Session = Depends(get_db), current_admin_user: models.User = Depends(auth_util.get_current_admin_user)):
    success = crud.delete_product(db, product_id=product_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return {"detail": "Product deleted successfully"}


## <<<<<<<<<<<  Search a product by ID  >>>>>>>>>>>
@app.get("/products/{product_id}", response_model=schemas.Product, tags=["Products"])
def read_product(product_id: int, db: Session = Depends(get_db)):
    db_product = crud.get_product(db, product_id=product_id)
    if db_product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return db_product



##---------------------ADDRESS---------------------------------------------------------------------------------------------


# <<<<<<<<<<<< Create an address for the current user >>>>>>>>>>>>
@app.post("/addresses/", response_model=schemas.Address, tags=["Addresses"], status_code=status.HTTP_201_CREATED)
def create_user_address(address: schemas.AddressCreateByUser, db: Session = Depends(get_db), current_user: models.User = Depends(auth_util.get_current_user)):
    db_address = crud.create_address(db=db, address=address, user_id=current_user.user_id)
    # now the user_id coming from the token of the logged in user.
    # checks if the CRUD function returned None (meaning user_id was invalid)
    if db_address is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"User with ID {current_user.user_id} not found.")

    return db_address

# Read all addresses for the current user
@app.get("/addresses/", response_model=List[schemas.Address], tags=["Addresses"])
def read_user_addresses(skip: int = 0, limit: int = 100, db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user)):

    addresses = crud.get_addresses_by_user(db, user_id=current_user.user_id, skip=skip, limit=limit)
    return addresses


# Read a specific address (by user or admin) 
@app.get("/addresses/{address_id}", response_model=schemas.Address, tags=["Addresses"])
def read_address(address_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(auth_util.get_current_user)):
    db_address = crud.get_address(db, address_id=address_id)
    if db_address is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")

    # Checking if the user is the owner of the address or an admin
    if db_address.user_id != current_user.user_id and current_user.role != models.UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this address")

    return db_address


# Update an address (by user or admin)
@app.patch("/addresses/{address_id}", response_model=schemas.Address, tags=["Addresses"])
def update_address(
    address_id: int,
    address_update: schemas.AddressUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user)
):
    # First, verify ownership
    db_address = crud.get_address(db, address_id=address_id)
    if db_address is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
    if db_address.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to update this address")

    # If ownership is verified, proceed with the update
    updated_address = crud.update_address(db, address_id=address_id, address_update=address_update)
    return updated_address


# Delete an address (by user or admin)
@app.delete("/addresses/{address_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Addresses"])
def delete_address(
    address_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user)
):
    # Verify ownership before deleting
    db_address = crud.get_address(db, address_id=address_id)
    if db_address is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Address not found")
    if db_address.user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this address")

    # If ownership is verified, proceed with deletion
    crud.delete_address(db, address_id=address_id)
    return {"detail": "Address deleted successfully"}



## ------------------------------ORDERS-------------------------------------------------------------------------------------------


# Get a specific order (by user or admin)
@app.get("/orders/{order_id}", response_model=schemas.Order, tags=["Orders"])
def read_order(order_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(auth_util.get_current_user)):
    db_order = crud.get_order(db, order_id=order_id)
    if db_order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    # Checking if the user is the owner of the order or an admin
    if db_order.user_id != current_user.user_id and current_user.role != models.UserRole.admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this order")

    return db_order

# Get all orders for the current user
@app.get("/orders/", response_model=List[schemas.Order], tags=["Orders"])
def read_user_orders(skip: int = 0, limit: int = 100, db: Session = Depends(get_db),
                     current_user: models.User = Depends(auth_util.get_current_user)):
    orders = crud.get_user_orders(db, user_id=current_user.user_id, skip=skip, limit=limit)
    return orders


# # Placing a new order (by authenticated user)
# @app.post("/orders/", response_model=schemas.Order, tags=["Orders"], status_code=status.HTTP_201_CREATED)
# def place_order(
#     order: schemas.OrderCreateByUser,
#     db: Session = Depends(get_db),
#     current_user: models.User = Depends(auth_util.get_current_user)
# ):
#     """
#     Only accessible to authenticated users.
#     """
#     # Ensuring order.user_id matches current_user.user_id here
#     # for security, but the main point is the dependency check.
#     result = crud.create_order(db=db, order=order, user_id=current_user.user_id)
#     if isinstance(result, dict) and 'error' in result:
#         raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=result['error'])

#     return result

from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError

# Placing a new order (by authenticated user)
@app.post("/orders/", response_model=schemas.Order, tags=["Orders"], status_code=status.HTTP_201_CREATED)
def place_order(

    order_create: schemas.OrderCreate,  
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user) 
):
    """
    Places a new order based on the user's current cart.
    1. Checks inventory for all items.
    2. Locks inventory rows to prevent 'two buyers for same product' conditions.
    3. Creates the Order and OrderDetails.
    4. Decrements stock.
    5. Clears the cart.
    """
    # Get the user's cart and preloads all related items and products
    # We use get_cart_by_user_id, not get_or_create_cart
    cart = db.query(models.Cart)\
                .options(joinedload(models.Cart.items).joinedload(models.CartItem.product))\
                .filter(models.Cart.user_id == current_user.user_id)\
                .first()    
    
    if not cart or not cart.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cart is empty"
        )
    
    try:
        # ensures all operations (lock, update, create) 
        # either ALL succeed or ALL fail.
        with db.begin_nested():
            
            total_amount = 0
            order_details_to_create = []

            # check stock for each item in the cart
            for item in cart.items:
                
                # This locks the inventory row for this product.
                # No other transaction can touch this row until we commit.
                inventory = db.query(models.Inventory)\
                              .filter(models.Inventory.product_id == item.product_id)\
                              .with_for_update()\
                              .first()

                # check if stock is sufficient
                if (not inventory) or (item.quantity > inventory.stock_quantity):
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT, # 409 Conflict
                        detail=f"Sorry, product '{item.product.name}' is out of stock or quantity is unavailable."
                    )
                
                # update quantity and calculate price for stocked quantity
                inventory.stock_quantity -= item.quantity
                
                current_price = item.product.discount_price if item.product.discount_price is not None else item.product.price
                total_amount += current_price * item.quantity
                
                # Save details for the next step
                order_details_to_create.append({
                    "product_id": item.product_id,
                    "quantity": item.quantity,
                    "price_at_purchase": current_price
                })

            # now create the main Order
            db_order = models.Order(
                user_id=current_user.user_id,
                shipping_address_id=order_create.shipping_address_id,
                billing_address_id=order_create.billing_address_id,
                total_amount=total_amount 
            )
            db.add(db_order)
            db.flush() # This assigns db_order.order_id

            # OrderDetail records
            for detail_data in order_details_to_create:
                db_order_detail = models.OrderDetail(
                    order_id=db_order.order_id,
                    **detail_data
                )
                db.add(db_order_detail)
            
            # clearing the cart (pass the cart object, not just ID)
            crud.clear_cart(db, cart_id=cart.cart_id) 

        # Commit the transaction (this is done automatically
        # by 'with db.begin_nested()' if no errors were raised)
        db.commit()
        db.refresh(db_order)
        
        return db_order

    except HTTPException as e:
        # Re-raise the "Out of stock" error
        db.rollback()
        raise e
    except SQLAlchemyError as e:
        # Catch any other database error
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"An error occurred while placing the order: {str(e)}"
        )


### --------------------------------------CART---------------------------------------------------------------------------------


@app.get("/cart/", response_model=schemas.Cart, tags=["Cart"])
def read_user_cart(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user)
):
    """
    Get the current logged-in user's cart.
    Creates a new cart if one doesn't exist.
    """
    cart = crud.get_or_create_cart(db, user_id=current_user.user_id)
    return cart


@app.post("/cart/items/", response_model=schemas.CartItem, tags=["Cart"])
def add_to_cart(
    item: schemas.CartItemCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user)
):
    """
    Add a product to the cart.
    - If the item already exists, its quantity is increased.
    - Validates that the product exists and is active.
    """
    if item.quantity <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quantity must be a positive number"
        )
        
    # Check if product exists and is active
    product = db.query(models.Product).filter(
        models.Product.product_id == item.product_id
    ).first()

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Product not found"
        )
    if not product.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Product is no longer active"
        )

    # Get the user's cart (or create it)
    cart = crud.get_or_create_cart(db, user_id=current_user.user_id)
    
    # Add the item
    db_item = crud.add_item_to_cart(
        db=db,
        cart_id=cart.cart_id,
        product_id=item.product_id,
        quantity=item.quantity
    )
    return db_item


@app.delete("/cart/items/{cart_item_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Cart"])
def remove_from_cart(
    cart_item_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user)
):
    """
    Remove an item from the current user's cart.
    """
    # This function creates/gets the cart but does not commit
    cart = crud.get_or_create_cart(db, user_id=current_user.user_id)
    
    # This function now finds and deletes, but does not commit
    deleted_item = crud.remove_item_from_cart(
        db, 
        cart_id=cart.cart_id, 
        cart_item_id=cart_item_id
    )
    
    if deleted_item is None:
        # No item was found, so we don't need to commit
        # Just raise the error
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Item not found in cart"
        )
    
    # If the item *was* found and deleted, NOW we commit all changes.
    db.commit() 
    
    return Response(status_code=status.HTTP_204_NO_CONTENT)


### --------------------------------------REVIEWS---------------------------------------------------------------------------------

@app.post("/products/{product_id}/reviews", response_model=schemas.Review, tags=["Reviews"], status_code=status.HTTP_201_CREATED)
def submit_review(product_id: int, review: schemas.ReviewCreate, db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user)
):
    """
    Submit a review for a product.
    
    - User must be authenticated.
    - User must have purchased the product to leave a review.
    - User can only review a product once.
    """
    # Check if product exists
    product = crud.get_product(db, product_id=product_id)
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
        
    # The CRUD function handles all the logic (purchase check, etc.)
    return crud.create_review(
        db=db, 
        review=review, 
        user_id=current_user.user_id, 
        product_id=product_id
    )


# Get all reviews for a specific product
@app.get("/products/{product_id}/reviews", response_model=list[schemas.Review], tags=["Reviews"])
def get_product_reviews(product_id: int, db: Session = Depends(get_db), skip: int = 0, limit: int = 100):
    """
    Get a list of all reviews for a specific product.
    This is a public endpoint.
    """
    # Check if product exists
    product = crud.get_product(db, product_id=product_id)
    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, 
            detail="Product not found"
        )
        
    # If the product exists, fetch its reviews.
    reviews = crud.get_reviews_by_product_id(
        db=db, 
        product_id=product_id, 
        skip=skip, 
        limit=limit
    )
    return reviews


# delete a review (by the review owner or ADMIN)
@app.delete("/reviews/{review_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Reviews"], summary="Delete a review")
def delete_review_endpoint(review_id: int, db: Session = Depends(get_db),
    current_user: models.User = Depends(auth_util.get_current_user)
):
    """
    Delete a review.
    
    - A user can delete their *own* review.
    - An *admin* can delete *any* review.
    """

    review = crud.get_review_by_id(db, review_id=review_id)
    if not review:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Review not found")

    # check if the current user is the owner of the review or an admin
    is_owner = review.user_id == current_user.user_id
    is_admin = current_user.role.value == "admin"

    if not is_owner and not is_admin:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not authorized to delete this review.")

    crud.delete_review(db, review=review)
    return



## Change order ka status (admin only)
@app.patch("/admin/orders/{order_id}", response_model=schemas.Order, tags=["Admin"], summary="Update Order Status")
def update_order_status_endpoint(order_id: int, order_update: schemas.OrderUpdate, db: Session = Depends(get_db),
    current_admin: models.User = Depends(auth_util.get_current_admin_user)):
    """
    Update the status of an order (e.g., "pending" -> "shipped").
    admin-only endpoint.
    If an order is "cancelled", its items will be restocked.
    """
    
    # The CRUD function now handles all the logic
    updated_order = crud.update_order_status(db=db, order_id=order_id, new_status=order_update.status)
    
    if not updated_order:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Order with id {order_id} not found.")
    return updated_order