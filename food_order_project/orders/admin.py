from django.contrib import admin

from .models import Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_id',
        'customer_name',
        'food_item',
        'quantity',
        'price_per_item',
        'total_amount',
        'order_status',
        'order_date',
    )
    list_filter = ('order_status', 'order_date')
    search_fields = ('customer_name', 'food_item')
    readonly_fields = ('order_id', 'total_amount')
