from rest_framework import viewsets, permissions, filters, generics
from django.contrib.auth.models import User, Group
from .models import Category, MenuItem, Cart, Order
from .serializers import CategorySerializer, MenuItemSerializer, CartSerializer, OrderSerializer, UserSerializer
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.serializers import ModelSerializer
from .permissions import IsManager, IsDeliveryCrew, IsAdminOrManager

# ------------------------------
# Admin & Manager: Manage Users
# ------------------------------
class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all()
    serializer_class = UserSerializer

    def get_permissions(self):
        if self.action == 'assign_manager':
            return [permissions.IsAdminUser()]
        elif self.action == 'assign_delivery':
            return [IsAdminOrManager()]
        return [permissions.IsAdminUser()]

    @action(detail=True, methods=['post'])
    def assign_manager(self, request, pk=None):
        user = self.get_object()
        manager_group, _ = Group.objects.get_or_create(name='Manager')
        user.groups.add(manager_group)
        return Response({'status': 'User added to manager group'})

    @action(detail=True, methods=['post'])
    def assign_delivery(self, request, pk=None):
        user = self.get_object()
        delivery_group, _ = Group.objects.get_or_create(name='DeliveryCrew')
        user.groups.add(delivery_group)
        return Response({'status': 'User added to delivery crew'})


# ------------------------------
# Categories
# ------------------------------
class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.AllowAny()]
        return [permissions.IsAdminUser()]


# ------------------------------
# Menu Items
# ------------------------------
class MenuItemViewSet(viewsets.ModelViewSet):
    queryset = MenuItem.objects.all()
    serializer_class = MenuItemSerializer
    filter_backends = [filters.OrderingFilter, filters.SearchFilter]
    search_fields = ['category__title']
    ordering_fields = ['price']

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.AllowAny()]
        elif self.action in ['update', 'partial_update']:
            return [IsAdminOrManager()]
        return [permissions.IsAdminUser()]


# ------------------------------
# Cart
# ------------------------------
class CartViewSet(viewsets.ModelViewSet):
    serializer_class = CartSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Cart.objects.filter(user=self.request.user)


# ------------------------------
# Orders
# ------------------------------
class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='DeliveryCrew').exists():
            return Order.objects.filter(delivery_crew=user)
        return Order.objects.filter(user=user)

    @action(detail=True, methods=['post'], permission_classes=[IsAdminOrManager])
    def assign_delivery(self, request, pk=None):
        order = self.get_object()
        delivery_id = request.data.get('delivery_id')
        try:
            delivery_user = User.objects.get(pk=delivery_id)
        except User.DoesNotExist:
            return Response({'status': 'Delivery user not found'}, status=404)
        order.delivery_crew = delivery_user
        order.save()
        return Response({'status': 'Order assigned'})

    @action(detail=True, methods=['post'])
    def mark_delivered(self, request, pk=None):
        order = self.get_object()
        if request.user.groups.filter(name='DeliveryCrew').exists():
            order.status = 'Delivered'
            order.save()
            return Response({'status': 'Order marked delivered'})
        return Response({'status': 'Not allowed'}, status=403)

    @action(detail=False, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def place_order(self, request):
        user = request.user
        cart_items = Cart.objects.filter(user=user)
        if not cart_items.exists():
            return Response({'status': 'Cart is empty'}, status=400)
        
        total = sum([item.menuitem.price * item.quantity for item in cart_items])
        order = Order.objects.create(user=user, total=total)
        
        cart_items.delete()
        return Response({'status': 'Order placed', 'order_id': order.id})


# ------------------------------
# Customer Registration
# ------------------------------
class UserRegisterSerializer(ModelSerializer):
    class Meta:
        model = User
        fields = ['username', 'email', 'password']
        extra_kwargs = {'password': {'write_only': True}}

    def create(self, validated_data):
        user = User(
            username=validated_data['username'],
            email=validated_data.get('email', '')
        )
        user.set_password(validated_data['password'])
        user.save()
        return user


class UserRegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = UserRegisterSerializer
    permission_classes = [permissions.AllowAny]
