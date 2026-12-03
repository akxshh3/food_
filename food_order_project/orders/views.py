from decimal import Decimal

from django.contrib import messages
from django.db.models import Count, Sum
from django.shortcuts import get_object_or_404, redirect, render

from .forms import OrderCreateForm, OrderUpdateForm
from .models import Order


def _build_order_list_context(request, force_above_500=False):
    """Build filtered order queryset and dashboard analytics context."""
    search_query = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '').strip()
    above_500 = force_above_500 or request.GET.get('above_500', '') in ('1', 'true', 'on')

    orders = Order.objects.all()

    if search_query:
        orders = orders.filter(customer_name__icontains=search_query)

    valid_statuses = set(Order.Status.values)
    if status_filter in valid_statuses:
        orders = orders.filter(order_status=status_filter)
    else:
        status_filter = ''

    if above_500:
        orders = orders.filter(total_amount__gt=Decimal('500.00'))

    all_orders = Order.objects.all()
    total_orders_count = all_orders.count()
    delivered_revenue = (
        all_orders.filter(order_status=Order.Status.DELIVERED).aggregate(
            total=Sum('total_amount')
        )['total']
        or Decimal('0.00')
    )
    highest_order = all_orders.order_by('-total_amount', '-order_date').first()
    above_500_count = all_orders.filter(total_amount__gt=Decimal('500.00')).count()

    raw_status_counts = (
        all_orders.values('order_status')
        .annotate(total=Count('order_id'))
    )
    status_counts = {status: 0 for status in Order.Status.values}
    for row in raw_status_counts:
        status_counts[row['order_status']] = row['total']

    return {
        'orders': orders,
        'filtered_count': orders.count(),
        'search_query': search_query,
        'status_filter': status_filter,
        'above_500': above_500,
        'status_choices': Order.Status.choices,
        'total_orders_count': total_orders_count,
        'delivered_revenue': delivered_revenue,
        'highest_order': highest_order,
        'above_500_count': above_500_count,
        'status_counts': status_counts,
    }


def order_list(request):
    """Display all customer orders with search, status filter, and above-₹500 filter."""
    context = _build_order_list_context(request, force_above_500=False)
    return render(request, 'orders/order_list.html', context)


def high_value_orders(request):
    """Display only orders with a total amount above ₹500."""
    context = _build_order_list_context(request, force_above_500=True)
    return render(request, 'orders/order_list.html', context)


def order_create(request):
    """Create a new food order with Pending status and auto-calculated total."""
    if request.method == 'POST':
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.order_status = Order.Status.PENDING
            order.save()
            messages.success(
                request,
                f'Order #{order.order_id} for {order.customer_name} created (Total: ₹{order.total_amount}).',
            )
            return redirect('order_list')
    else:
        form = OrderCreateForm()

    return render(
        request,
        'orders/order_form.html',
        {
            'form': form,
            'is_edit': False,
            'page_title': 'Create New Food Order',
        },
    )


def order_update(request, order_id):
    """Update an existing order unless its current status is Delivered."""
    order = get_object_or_404(Order, pk=order_id)

    if order.is_delivered:
        messages.error(
            request,
            f'Order #{order.order_id} is already Delivered and cannot be updated.',
        )
        return redirect('order_list')

    if request.method == 'POST':
        form = OrderUpdateForm(request.POST, instance=order)
        if form.is_valid():
            updated_order = form.save()
            messages.success(
                request,
                f'Order #{updated_order.order_id} updated (Total: ₹{updated_order.total_amount}, Status: {updated_order.order_status}).',
            )
            return redirect('order_list')
    else:
        form = OrderUpdateForm(instance=order)

    return render(
        request,
        'orders/order_form.html',
        {
            'form': form,
            'order': order,
            'is_edit': True,
            'page_title': f'Update Order #{order.order_id}',
        },
    )


def order_delete(request, order_id):
    """Delete an existing order after POST confirmation."""
    order = get_object_or_404(Order, pk=order_id)

    if request.method == 'POST':
        deleted_id = order.order_id
        customer = order.customer_name
        order.delete()
        messages.success(
            request,
            f'Order #{deleted_id} for {customer} has been deleted.',
        )
        return redirect('order_list')

    return render(
        request,
        'orders/order_confirm_delete.html',
        {
            'order': order,
        },
    )
