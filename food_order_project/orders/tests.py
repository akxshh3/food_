from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Order


class OrderModelTests(TestCase):
    def test_create_order_defaults_and_auto_total(self):
        order = Order.objects.create(
            customer_name='Aarav Sharma',
            food_item='Paneer Tikka',
            quantity=3,
            price_per_item=Decimal('180.50'),
        )
        self.assertIsNotNone(order.order_id)
        self.assertEqual(order.order_status, Order.Status.PENDING)
        self.assertEqual(order.total_amount, Decimal('541.50'))
        self.assertIsNotNone(order.order_date)

    def test_quantity_must_be_greater_than_zero(self):
        with self.assertRaises(ValidationError):
            Order.objects.create(
                customer_name='Priya Nair',
                food_item='Idli',
                quantity=0,
                price_per_item=Decimal('50.00'),
            )

    def test_price_must_be_greater_than_zero(self):
        with self.assertRaises(ValidationError):
            Order.objects.create(
                customer_name='Priya Nair',
                food_item='Idli',
                quantity=2,
                price_per_item=Decimal('0.00'),
            )

        with self.assertRaises(ValidationError):
            Order.objects.create(
                customer_name='Priya Nair',
                food_item='Idli',
                quantity=2,
                price_per_item=Decimal('-10.00'),
            )

    def test_cannot_update_delivered_order_at_model_level(self):
        order = Order.objects.create(
            customer_name='Rohan Mehta',
            food_item='Biryani',
            quantity=2,
            price_per_item=Decimal('300.00'),
        )
        order.order_status = Order.Status.DELIVERED
        order.save()

        order.quantity = 5
        with self.assertRaises(ValidationError):
            order.save()


class OrderViewsTests(TestCase):
    def setUp(self):
        self.pending_order = Order.objects.create(
            customer_name='Ananya Rao',
            food_item='Masala Dosa',
            quantity=2,
            price_per_item=Decimal('120.00'),
            order_status=Order.Status.PENDING,
        )  # Total: 240.00
        self.preparing_order = Order.objects.create(
            customer_name='Vikram Singh',
            food_item='Butter Chicken',
            quantity=2,
            price_per_item=Decimal('250.00'),
            order_status=Order.Status.PREPARING,
        )  # Total: 500.00 (boundary: NOT above 500)
        self.delivered_order = Order.objects.create(
            customer_name='Meera Iyer',
            food_item='Family Combo',
            quantity=2,
            price_per_item=Decimal('350.00'),
            order_status=Order.Status.DELIVERED,
        )  # Total: 700.00
        self.cancelled_order = Order.objects.create(
            customer_name='Kabir Verma',
            food_item='Pizza',
            quantity=3,
            price_per_item=Decimal('300.00'),
            order_status=Order.Status.CANCELLED,
        )  # Total: 900.00 (highest-value order overall, but Cancelled)

    def test_order_list_displays_all_orders_and_analytics(self):
        response = self.client.get(reverse('order_list'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['orders']), 4)
        self.assertEqual(response.context['delivered_revenue'], Decimal('700.00'))
        self.assertEqual(response.context['highest_order'].customer_name, 'Kabir Verma')
        self.assertContains(response, '₹700.00')
        self.assertContains(response, 'Kabir Verma')

    def test_create_order_view_defaults_to_pending_and_calculates_total(self):
        response = self.client.post(
            reverse('order_create'),
            {
                'customer_name': 'Sneha Kapoor',
                'food_item': 'Veg Thali',
                'quantity': 4,
                'price_per_item': '150.00',
            },
        )
        self.assertRedirects(response, reverse('order_list'))
        created = Order.objects.get(customer_name='Sneha Kapoor')
        self.assertEqual(created.order_status, Order.Status.PENDING)
        self.assertEqual(created.total_amount, Decimal('600.00'))

    def test_create_order_rejects_invalid_quantity_and_price(self):
        response = self.client.post(
            reverse('order_create'),
            {
                'customer_name': 'Test User',
                'food_item': 'Burger',
                'quantity': 0,
                'price_per_item': '0',
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Order.objects.filter(customer_name='Test User').exists())
        self.assertContains(response, 'Quantity must be greater than zero.')
        self.assertContains(response, 'Price per item must be greater than ₹0.')

    def test_update_non_delivered_order_recalculates_total(self):
        response = self.client.post(
            reverse('order_update', args=[self.pending_order.order_id]),
            {
                'customer_name': 'Ananya Rao',
                'food_item': 'Masala Dosa',
                'quantity': 5,
                'price_per_item': '120.00',
                'order_status': Order.Status.PREPARING,
            },
        )
        self.assertRedirects(response, reverse('order_list'))
        self.pending_order.refresh_from_db()
        self.assertEqual(self.pending_order.quantity, 5)
        self.assertEqual(self.pending_order.total_amount, Decimal('600.00'))
        self.assertEqual(self.pending_order.order_status, Order.Status.PREPARING)

    def test_prevent_updating_delivered_order_in_view(self):
        get_resp = self.client.get(
            reverse('order_update', args=[self.delivered_order.order_id]),
            follow=True,
        )
        self.assertContains(get_resp, 'cannot be updated')

        post_resp = self.client.post(
            reverse('order_update', args=[self.delivered_order.order_id]),
            {
                'customer_name': 'Hacked Name',
                'food_item': 'Hacked Item',
                'quantity': 99,
                'price_per_item': '999.00',
                'order_status': Order.Status.CANCELLED,
            },
            follow=True,
        )
        self.assertContains(post_resp, 'cannot be updated')
        self.delivered_order.refresh_from_db()
        self.assertEqual(self.delivered_order.customer_name, 'Meera Iyer')
        self.assertEqual(self.delivered_order.order_status, Order.Status.DELIVERED)
        self.assertEqual(self.delivered_order.total_amount, Decimal('700.00'))

    def test_delete_order(self):
        response = self.client.post(
            reverse('order_delete', args=[self.pending_order.order_id])
        )
        self.assertRedirects(response, reverse('order_list'))
        self.assertFalse(Order.objects.filter(pk=self.pending_order.order_id).exists())

    def test_search_by_customer_name(self):
        response = self.client.get(reverse('order_list'), {'q': 'meera'})
        self.assertEqual(response.status_code, 200)
        orders = list(response.context['orders'])
        self.assertEqual(orders, [self.delivered_order])

    def test_filter_by_order_status(self):
        response = self.client.get(reverse('order_list'), {'status': 'Preparing'})
        self.assertEqual(response.status_code, 200)
        orders = list(response.context['orders'])
        self.assertEqual(orders, [self.preparing_order])

    def test_display_only_orders_above_500(self):
        for url in (
            f"{reverse('order_list')}?above_500=1",
            reverse('high_value_orders'),
        ):
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200)
            orders = set(response.context['orders'])
            self.assertEqual(orders, {self.delivered_order, self.cancelled_order})
            self.assertNotIn(self.preparing_order, orders)
            self.assertNotIn(self.pending_order, orders)
