"""Manually add cart and cart_item tables

Revision ID: 4f638b628b93
Revises: 
Create Date: 2025-10-31 12:50:38.791165

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4f638b628b93'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ### Manually added commands ###
    op.create_table('carts',
        sa.Column('cart_id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.user_id'), nullable=False),
        sa.PrimaryKeyConstraint('cart_id'),
        sa.UniqueConstraint('user_id', name='uq_carts_user_id')
    )
    op.create_index(op.f('ix_carts_cart_id'), 'carts', ['cart_id'], unique=False)
    op.create_index(op.f('ix_carts_user_id'), 'carts', ['user_id'], unique=True)

    op.create_table('cart_items',
        sa.Column('cart_item_id', sa.Integer(), nullable=False),
        sa.Column('cart_id', sa.Integer(), sa.ForeignKey('carts.cart_id'), nullable=False),
        sa.Column('product_id', sa.Integer(), sa.ForeignKey('product.product_id'), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('cart_item_id'),
        sa.UniqueConstraint('cart_id', 'product_id', name='uq_cart_product')
    )
    op.create_index(op.f('ix_cart_items_cart_item_id'), 'cart_items', ['cart_item_id'], unique=False)
    # ### end Alembic commands ###


def downgrade() -> None:
    # ### Manually added commands ###
    op.drop_index(op.f('ix_cart_items_cart_item_id'), table_name='cart_items')
    op.drop_table('cart_items')
    op.drop_index(op.f('ix_carts_user_id'), table_name='carts')
    op.drop_index(op.f('ix_carts_cart_id'), table_name='carts')
    op.drop_table('carts')
    # ### end Alembic commands ###
