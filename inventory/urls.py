from django.urls import path

from . import reports, views


urlpatterns = [
    path('', views.inventory_home, name='inventory_home'),
    path('medicines/new/', views.medicine_create, name='medicine_create'),
    path('medicines/<int:pk>/', views.medicine_detail, name='medicine_detail'),
    path('medicines/<int:pk>/edit/', views.medicine_update, name='medicine_update'),
    path(
        'medicines/<int:pk>/deactivate/',
        views.medicine_deactivate,
        name='medicine_deactivate',
    ),
    path('categories/', views.category_list, name='category_list'),
    path('categories/new/', views.category_create, name='category_create'),
    path('categories/<int:pk>/edit/', views.category_update, name='category_update'),
    path(
        'categories/<int:pk>/deactivate/',
        views.category_deactivate,
        name='category_deactivate',
    ),
    path(
        'medicines/<int:medicine_id>/batches/new/',
        views.stock_batch_create,
        name='stock_batch_create',
    ),
    path('batches/<int:pk>/edit/', views.stock_batch_update, name='stock_batch_update'),
    path('dispensing/', views.dispense_list, name='dispense_list'),
    path('dispensing/new/', views.dispense_create, name='dispense_create'),
    path('dispensing/<int:pk>/', views.dispense_detail, name='dispense_detail'),
    path('reports/', reports.report_home, name='report_home'),
]
