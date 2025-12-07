from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth.models import User
from .models import Category, MenuItem, Booking, Cart

class APITests(APITestCase):
    def setUp(self):
        # Create user
        self.user = User.objects.create_user(
            username="testuser",
            password="password123",
            email="test@example.com"
        )

        # Create sample category and menu
        self.category = Category.objects.create(title="Drinks")
        self.menuitem = MenuItem.objects.create(
            title="Coffee",
            price=5.00,
            inventory=10,
            category=self.category
        )

        # Obtain JWT token
        token_url = reverse("token_obtain_pair")
        resp = self.client.post(token_url, {
            "username": "testuser",
            "password": "password123"
        })
        assert resp.status_code == 200, f"Token obtain failed: {resp.data}"
        access = resp.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")

    def test_list_categories(self):
        url = reverse("category-list")   # -> /api/categories/
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertTrue(len(resp.data) >= 1)

    def test_list_menu_items(self):
        url = reverse("menuitem-list")   # -> /api/menu-items/
        resp = self.client.get(url)
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        # paginated list or list — check presence
        if isinstance(resp.data, dict) and 'results' in resp.data:
            items = resp.data['results']
        else:
            items = resp.data
        self.assertTrue(len(items) >= 1)

    def test_create_booking(self):
        url = reverse("booking-list")  # -> /api/booking/
        payload = {
            "name": "John Doe",
            "email": "test@example.com",
            "guests": 2,
            "date": "2025-01-01",
            "time": "18:00:00"
        }
        resp = self.client.post(url, payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Booking.objects.count(), 1)
