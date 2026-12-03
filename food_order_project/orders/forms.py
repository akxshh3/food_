from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError

from .models import Order


class OrderCreateForm(forms.ModelForm):
    """Form for creating a new food order (defaults to Pending status)."""

    class Meta:
        model = Order
        fields = ['customer_name', 'food_item', 'quantity', 'price_per_item']
        labels = {
            'customer_name': 'Customer Name',
            'food_item': 'Food Item',
            'quantity': 'Quantity',
            'price_per_item': 'Price per Item (₹)',
        }
        widgets = {
            'customer_name': forms.TextInput(
                attrs={
                    'class': 'form-input',
                    'placeholder': 'e.g. Aarav Sharma',
                    'required': True,
                }
            ),
            'food_item': forms.TextInput(
                attrs={
                    'class': 'form-input',
                    'placeholder': 'e.g. Masala Dosa',
                    'required': True,
                }
            ),
            'quantity': forms.NumberInput(
                attrs={
                    'class': 'form-input',
                    'min': '1',
                    'step': '1',
                    'placeholder': '1',
                    'required': True,
                }
            ),
            'price_per_item': forms.NumberInput(
                attrs={
                    'class': 'form-input',
                    'min': '0.01',
                    'step': '0.01',
                    'placeholder': '0.00',
                    'required': True,
                }
            ),
        }

    def clean_quantity(self):
        quantity = self.cleaned_data.get('quantity')
        if quantity is None or quantity <= 0:
            raise ValidationError('Quantity must be greater than zero.')
        return quantity

    def clean_price_per_item(self):
        price = self.cleaned_data.get('price_per_item')
        if price is None or price <= Decimal('0.00'):
            raise ValidationError('Price per item must be greater than ₹0.')
        return price


class OrderUpdateForm(OrderCreateForm):
    """Form for updating an existing non-delivered food order."""

    class Meta(OrderCreateForm.Meta):
        fields = [
            'customer_name',
            'food_item',
            'quantity',
            'price_per_item',
            'order_status',
        ]
        labels = {
            **OrderCreateForm.Meta.labels,
            'order_status': 'Order Status',
        }
        widgets = {
            **OrderCreateForm.Meta.widgets,
            'order_status': forms.Select(attrs={'class': 'form-input'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        if self.instance and self.instance.pk:
            current_status = (
                Order.objects.filter(pk=self.instance.pk)
                .values_list('order_status', flat=True)
                .first()
            )
            if current_status == Order.Status.DELIVERED:
                raise ValidationError('Delivered orders cannot be updated.')
        return cleaned_data
