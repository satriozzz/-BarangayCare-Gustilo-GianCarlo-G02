
from django.contrib import admin
from django.urls import include, path

from . import views

urlpatterns = [
    path('', views.public_home, name='home'),
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('dashboard/', include('dashboard.urls')),
    path('patients/', include('patients.urls')),
    path('inventory/', include('inventory.urls')),
]

handler404 = 'BarangayCare.views.custom_404'
handler500 = 'BarangayCare.views.custom_500'
