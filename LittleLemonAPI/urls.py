from django.urls import path
from . import views

urlpatterns = [
    # Categories
    path("categories/", views.CategoryView.as_view(), name="categories"),
    # Menu Items
    path("menu-items/", views.MenuItemView.as_view(), name="menu-items"),
    path(
        "menu-items/<int:pk>/",
        views.SingleMenuItemView.as_view(),
        name="single-menu-item",
    ),
    # Manager Group Management
    path("groups/manager/users/", views.manager_group_management, name="manager-users"),
    path(
        "groups/manager/users/<int:user_id>/",
        views.remove_manager,
        name="remove-manager",
    ),
    # Delivery Crew Management
    path(
        "groups/delivery-crew/users/",
        views.delivery_crew_management,
        name="delivery-crew-users",
    ),
    path(
        "groups/delivery-crew/users/<int:user_id>/",
        views.remove_delivery_crew,
        name="remove-delivery-crew",
    ),
    # Cart Management
    path("cart/menu-items/", views.CartView.as_view(), name="cart"),
    # Order Management
    path("orders/", views.OrderView.as_view(), name="orders"),
    path("orders/<int:pk>/", views.SingleOrderView.as_view(), name="single-order"),
    # Featured Item
    path(
        "menu-items/<int:item_id>/featured/",
        views.update_featured_item,
        name="update-featured",
    ),
]
