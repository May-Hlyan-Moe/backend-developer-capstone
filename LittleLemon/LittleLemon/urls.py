from django.contrib import admin
from django.urls import path, include
from .views import IndexView, AboutView, MenuView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', IndexView.as_view(), name="index"),
    path('about/', AboutView.as_view(), name="about"),
    path('menu/', MenuView.as_view(), name="menu"),
    path('restaurant/', include('restaurant.urls')),
]
