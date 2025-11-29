from rest_framework import generics, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework.response import Response
from django.contrib.auth.models import User, Group
from django.shortcuts import get_object_or_404
from django.db.models import Q, Sum
from .models import Category, MenuItem, Cart, Order, OrderItem
from .serializers import (
    CategorySerializer,
    MenuItemSerializer,
    CartSerializer,
    OrderSerializer,
    OrderItemSerializer,
    UserSerializer,
)


# Category Views
class CategoryView(generics.ListCreateAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated()]
        return [IsAdminUser()]


# Menu Item Views
class MenuItemView(generics.ListCreateAPIView):
    queryset = MenuItem.objects.all()
    serializer_class = MenuItemSerializer
    ordering_fields = ["price"]
    search_fields = ["title", "category__title"]

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated()]
        return [IsAdminUser()]

    def get_queryset(self):
        queryset = MenuItem.objects.all()
        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category__title=category)
        return queryset


class SingleMenuItemView(generics.RetrieveUpdateDestroyAPIView):
    queryset = MenuItem.objects.all()
    serializer_class = MenuItemSerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [IsAuthenticated()]
        return [IsAdminUser()]


# Manager Group Management
@api_view(["GET", "POST"])
@permission_classes([IsAdminUser])
def manager_group_management(request):
    if request.method == "GET":
        managers = User.objects.filter(groups__name="Manager")
        serializer = UserSerializer(managers, many=True)
        return Response(serializer.data)

    elif request.method == "POST":
        username = request.data.get("username")
        if not username:
            return Response(
                {"error": "Username is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        user = get_object_or_404(User, username=username)
        manager_group = Group.objects.get(name="Manager")
        manager_group.user_set.add(user)

        return Response(
            {"message": f"User {username} added to Manager group"},
            status=status.HTTP_201_CREATED,
        )


@api_view(["DELETE"])
@permission_classes([IsAdminUser])
def remove_manager(request, user_id):
    user = get_object_or_404(User, id=user_id)
    manager_group = Group.objects.get(name="Manager")
    manager_group.user_set.remove(user)

    return Response({"message": f"User {user.username} removed from Manager group"})


# Delivery Crew Management
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def delivery_crew_management(request):
    if not request.user.groups.filter(name="Manager").exists():
        return Response(
            {"error": "Only managers can access this"}, status=status.HTTP_403_FORBIDDEN
        )

    if request.method == "GET":
        delivery_crew = User.objects.filter(groups__name="Delivery Crew")
        serializer = UserSerializer(delivery_crew, many=True)
        return Response(serializer.data)

    elif request.method == "POST":
        username = request.data.get("username")
        if not username:
            return Response(
                {"error": "Username is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        user = get_object_or_404(User, username=username)
        delivery_group = Group.objects.get(name="Delivery Crew")
        delivery_group.user_set.add(user)

        return Response(
            {"message": f"User {username} added to Delivery Crew group"},
            status=status.HTTP_201_CREATED,
        )


@api_view(["DELETE"])
@permission_classes([IsAuthenticated])
def remove_delivery_crew(request, user_id):
    if not request.user.groups.filter(name="Manager").exists():
        return Response(
            {"error": "Only managers can access this"}, status=status.HTTP_403_FORBIDDEN
        )

    user = get_object_or_404(User, id=user_id)
    delivery_group = Group.objects.get(name="Delivery Crew")
    delivery_group.user_set.remove(user)

    return Response(
        {"message": f"User {user.username} removed from Delivery Crew group"}
    )


# Cart Management
class CartView(generics.ListCreateAPIView, generics.DestroyAPIView):
    serializer_class = CartSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Cart.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        menuitem = serializer.validated_data["menuitem"]
        quantity = serializer.validated_data["quantity"]
        unit_price = menuitem.price
        price = unit_price * quantity

        # Update if item already exists in cart
        cart_item, created = Cart.objects.get_or_create(
            user=self.request.user,
            menuitem=menuitem,
            defaults={"quantity": quantity, "unit_price": unit_price, "price": price},
        )

        if not created:
            cart_item.quantity += quantity
            cart_item.price = cart_item.quantity * unit_price
            cart_item.save()

    def delete(self, request, *args, **kwargs):
        Cart.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# Order Management
class OrderView(generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        if user.groups.filter(name="Manager").exists():
            return Order.objects.all()
        elif user.groups.filter(name="Delivery Crew").exists():
            return Order.objects.filter(delivery_crew=user)
        else:
            return Order.objects.filter(user=user)

    def perform_create(self, serializer):
        cart_items = Cart.objects.filter(user=self.request.user)

        if not cart_items.exists():
            raise serializers.ValidationError("Cart is empty")

        total = sum(item.price for item in cart_items)
        order = serializer.save(user=self.request.user, total=total)

        # Create order items from cart
        for cart_item in cart_items:
            OrderItem.objects.create(
                order=order,
                menuitem=cart_item.menuitem,
                quantity=cart_item.quantity,
                unit_price=cart_item.unit_price,
                price=cart_item.price,
            )

        # Clear cart
        cart_items.delete()


class SingleOrderView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        if user.groups.filter(name="Manager").exists():
            return Order.objects.all()
        elif user.groups.filter(name="Delivery Crew").exists():
            return Order.objects.filter(delivery_crew=user)
        else:
            return Order.objects.filter(user=user)

    def patch(self, request, *args, **kwargs):
        order = self.get_object()

        if request.user.groups.filter(name="Manager").exists():
            # Manager can assign delivery crew and update status
            if "delivery_crew" in request.data:
                delivery_crew_id = request.data["delivery_crew"]
                if delivery_crew_id:
                    delivery_crew = get_object_or_404(User, id=delivery_crew_id)
                    if not delivery_crew.groups.filter(name="Delivery Crew").exists():
                        return Response(
                            {"error": "User is not in Delivery Crew"},
                            status=status.HTTP_400_BAD_REQUEST,
                        )
                    order.delivery_crew = delivery_crew
                else:
                    order.delivery_crew = None

            if "status" in request.data:
                order.status = request.data["status"]

        elif request.user.groups.filter(name="Delivery Crew").exists():
            # Delivery crew can only update status
            if "status" in request.data:
                order.status = request.data["status"]
            else:
                return Response(
                    {"error": "Delivery crew can only update order status"},
                    status=status.HTTP_403_FORBIDDEN,
                )

        else:
            return Response(
                {"error": "You are not allowed to update this order"},
                status=status.HTTP_403_FORBIDDEN,
            )

        order.save()
        serializer = self.get_serializer(order)
        return Response(serializer.data)


# Featured Menu Item (Item of the Day)
@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
def update_featured_item(request, item_id):
    if not request.user.groups.filter(name="Manager").exists():
        return Response(
            {"error": "Only managers can update featured items"},
            status=status.HTTP_403_FORBIDDEN,
        )

    # Clear all featured items first
    MenuItem.objects.filter(featured=True).update(featured=False)

    # Set new featured item
    menu_item = get_object_or_404(MenuItem, id=item_id)
    menu_item.featured = True
    menu_item.save()

    return Response({"message": f"{menu_item.title} is now the featured item"})
