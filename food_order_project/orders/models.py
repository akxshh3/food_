from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Order(models.Model):
    """Represents a customer food order with automatic total calculation and status locks."""

    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        PREPARING = 'Preparing', 'Preparing'
        DELIVERED = 'Delivered', 'Delivered'
        CANCELLED = 'Cancelled', 'Cancelled'

    order_id = models.AutoField(primary_key=True)
    customer_name = models.CharField(max_length=150)
    food_item = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1, message='Quantity must be greater than zero.')]
    )
    price_per_item = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'), message='Price per item must be greater than ₹0.')],
    )
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        editable=False,
        default=Decimal('0.00'),
    )
    order_status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    order_date = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ['-order_date', '-order_id']

    def __str__(self):
        return f'Order #{self.order_id} - {self.customer_name} ({self.food_item})'

    @property
    def is_delivered(self):
        return self.order_status == self.Status.DELIVERED

    def clean(self):
        super().clean()
        errors = {}

        if self.customer_name is not None:
            self.customer_name = self.customer_name.strip()
        if not self.customer_name:
            errors['customer_name'] = 'Customer name is required.'

        if self.food_item is not None:
            self.food_item = self.food_item.strip()
        if not self.food_item:
            errors['food_item'] = 'Food item is required.'

        if self.quantity is None or self.quantity <= 0:
            errors['quantity'] = 'Quantity must be greater than zero.'

        if self.price_per_item is None or self.price_per_item <= Decimal('0.00'):
            errors['price_per_item'] = 'Price per item must be greater than ₹0.'

        if self.pk:
            existing_status = (
                Order.objects.filter(pk=self.pk)
                .values_list('order_status', flat=True)
                .first()
            )
            if existing_status == self.Status.DELIVERED:
                raise ValidationError('Delivered orders cannot be updated.')

        if errors:
            raise ValidationError(errors)

        self.total_amount = (
            Decimal(self.quantity) * Decimal(self.price_per_item)
        ).quantize(Decimal('0.01'))

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
