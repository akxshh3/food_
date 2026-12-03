from django.urls import path

from . import views

urlpatterns = [
    path('', views.order_list, name='order_list'),
    path('orders/', views.order_list, name='orders_home'),
    path('orders/high-value/', views.high_value_orders, name='high_value_orders'),
    path('orders/create/', views.order_create, name='order_create'),
    path('orders/<int:order_id>/edit/', views.order_update, name='order_update'),
    path('orders/<int:order_id>/delete/', views.order_delete, name='order_delete'),
]
