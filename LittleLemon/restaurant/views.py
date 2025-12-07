from rest_framework import viewsets, permissions, filters, generics
from django.contrib.auth.models import User, Group
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.serializers import ModelSerializer
from rest_framework import status
import json
from django.shortcuts import render, redirect
from datetime import datetime, date
from django.http import JsonResponse
from django.core.serializers import serialize
from .models import Category, MenuItem, Cart, Order, Booking, Reservation
from .serializers import CategorySerializer, MenuItemSerializer, CartSerializer, OrderSerializer, UserSerializer, BookingSerializer
from .permissions import IsManager, IsDeliveryCrew, IsAdminOrManager
from .forms import ReservationForm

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
    queryset = Cart.objects.all()
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Cart.objects.filter(user=self.request.user)

    def create(self, request, *args, **kwargs):
        menuitem_id = request.data.get('menuitem')
        quantity = request.data.get('quantity', 1)

        try:
            menuitem = MenuItem.objects.get(id=menuitem_id)
        except MenuItem.DoesNotExist:
            return Response({"error": "Menu item not found."}, status=400)

        cart_item, created = Cart.objects.get_or_create(
            user=request.user,
            menuitem=menuitem,
            defaults={'quantity': quantity}
        )

        if not created:
            cart_item.quantity += int(quantity)
            cart_item.save()

        serializer = CartSerializer(cart_item)
        return Response(serializer.data, status=201)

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

class BookingViewSet(viewsets.ModelViewSet):
    queryset = Booking.objects.all()
    serializer_class = BookingSerializer
    permission_classes = [permissions.AllowAny] 

    def create(self, request, *args, **kwargs):
        """
        Override create to ensure POST returns 201 and uses serializer properly.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)  # validate data
        self.perform_create(serializer)  # save to DB
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

def make_reservation(request):
    current_date = date.today()

    if request.method == 'POST':
        form = ReservationForm(request.POST)
        if form.is_valid():
            Reservation.objects.create(
                name=form.cleaned_data['name'],
                reservation_date=form.cleaned_data['reservation_date'],
                reservation_time=form.cleaned_data['reservation_time'] 
            )
            return redirect('all_reservations')
    else:
        form = ReservationForm() 

    existing_bookings = Reservation.objects.filter(reservation_date=current_date).order_by('reservation_time')
    
    if not existing_bookings.exists():
        example_bookings = [
            {'name': 'Jimmy Doe', 'time_display': '7 PM'},
            {'name': 'Jane Doe', 'time_display': '5 PM'},
        ]
    else:
        example_bookings = [{'name': booking.name, 'time_display': booking.reservation_time.strftime('%I %p').lstrip('0')} for booking in existing_bookings]

    context = {
        'form': form,
        'bookings': example_bookings,
        'booking_date': current_date.strftime('%Y-%m-%d'),
    }
    return render(request, 'restaurant/reservation_form.html', context)

def reservation_page(request):
    raw_json = serialize("json", Reservation.objects.all())
    python_data = json.loads(raw_json)
    pretty_json = json.dumps(python_data, indent=4)
    return render(request, "restaurant/all_reservations.html", {"json_data": pretty_json})

def bookings_by_date(request, date):
    try:
        date_obj = datetime.strptime(date, "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"error": "Invalid date format"}, status=400)

    bookings = Reservation.objects.filter(reservation_date=date_obj).order_by('reservation_time')
    data = [
        {
            "name": b.name,
            "reservation_time": b.reservation_time.strftime("%I:%M %p")
        }
        for b in bookings
    ]
    return JsonResponse({"bookings": data})