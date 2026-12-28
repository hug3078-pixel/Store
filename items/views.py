from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.http import require_POST, require_GET
from django.db.models import Sum, Count, F, Q
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth
from django.contrib import messages
from django.utils import timezone
from datetime import timedelta
from decimal import Decimal
import json
from .models import Item, Sale


# ─── Helpers ───────────────────────────────────────────────

def get_cart(request):
    return request.session.get('cart', {})


def save_cart(request, cart):
    request.session['cart'] = cart
    request.session.modified = True


def cart_totals(cart):
    items = []
    subtotal = Decimal('0.00')
    for item_id, qty in cart.items():
        try:
            item = Item.objects.get(pk=item_id)
            line_total = item.price * qty
            subtotal += line_total
            items.append({
                'item': item,
                'quantity': qty,
                'line_total': line_total,
            })
        except Item.DoesNotExist:
            continue
    return items, subtotal


# ─── Dashboard (Analytics) ─────────────────────────────────

def dashboard(request):
    now = timezone.now()
    today = now.date()
    week_ago = today - timedelta(days=7)
    month_ago = today - timedelta(days=30)

    # Overview cards
    total_products = Item.objects.count()
    total_stock = Item.objects.aggregate(s=Sum('amount'))['s'] or 0
    low_stock = Item.objects.filter(amount__lte=F('low_stock_threshold')).count()
    out_of_stock = Item.objects.filter(amount=0).count()

    # Sales today / week / month
    sales_today = Sale.objects.filter(sold_at__date=today)
    sales_week = Sale.objects.filter(sold_at__date__gte=week_ago)
    sales_month = Sale.objects.filter(sold_at__date__gte=month_ago)

    def agg(qs):
        return {
            'revenue': qs.aggregate(r=Sum('total_price'))['r'] or Decimal('0.00'),
            'count': qs.count(),
            'items_sold': qs.aggregate(q=Sum('quantity'))['q'] or 0,
        }

    today_stats = agg(sales_today)
    week_stats = agg(sales_week)
    month_stats = agg(sales_month)
    all_stats = agg(Sale.objects.all())

    # Daily revenue last 14 days (for chart)
    daily = (
        Sale.objects.filter(sold_at__date__gte=today - timedelta(days=13))
        .annotate(day=TruncDate('sold_at'))
        .values('day')
        .annotate(revenue=Sum('total_price'), qty=Sum('quantity'))
        .order_by('day')
    )
    daily_map = {d['day']: d for d in daily}
    chart_days = []
    for i in range(13, -1, -1):
        d = today - timedelta(days=i)
        row = daily_map.get(d, {})
        chart_days.append({
            'label': d.strftime('%d %b'),
            'revenue': float(row.get('revenue') or 0),
            'qty': row.get('qty') or 0,
        })

    # Weekly revenue last 8 weeks
    weekly = (
        Sale.objects.filter(sold_at__date__gte=today - timedelta(weeks=8))
        .annotate(week=TruncWeek('sold_at'))
        .values('week')
        .annotate(revenue=Sum('total_price'), qty=Sum('quantity'))
        .order_by('week')
    )
    chart_weeks = [
        {
            'label': w['week'].strftime('%d %b') if w['week'] else '',
            'revenue': float(w['revenue'] or 0),
            'qty': w['qty'] or 0,
        }
        for w in weekly
    ]

    # Monthly revenue last 6 months
    monthly = (
        Sale.objects.filter(sold_at__date__gte=today - timedelta(days=180))
        .annotate(month=TruncMonth('sold_at'))
        .values('month')
        .annotate(revenue=Sum('total_price'), qty=Sum('quantity'))
        .order_by('month')
    )
    chart_months = [
        {
            'label': m['month'].strftime('%b %Y') if m['month'] else '',
            'revenue': float(m['revenue'] or 0),
            'qty': m['qty'] or 0,
        }
        for m in monthly
    ]

    # Top products
    top_products = (
        Sale.objects.filter(item__isnull=False)
        .values('item__name', 'item__id')
        .annotate(sold=Sum('quantity'), revenue=Sum('total_price'))
        .order_by('-sold')[:8]
    )

    # Recent sales
    recent_sales = Sale.objects.select_related('item')[:12]

    # Low stock list
    low_stock_items = Item.objects.filter(
        amount__lte=F('low_stock_threshold')
    ).order_by('amount')[:10]

    context = {
        'total_products': total_products,
        'total_stock': total_stock,
        'low_stock': low_stock,
        'out_of_stock': out_of_stock,
        'today_stats': today_stats,
        'week_stats': week_stats,
        'month_stats': month_stats,
        'all_stats': all_stats,
        'chart_days_json': json.dumps(chart_days),
        'chart_weeks_json': json.dumps(chart_weeks),
        'chart_months_json': json.dumps(chart_months),
        'top_products': top_products,
        'recent_sales': recent_sales,
        'low_stock_items': low_stock_items,
    }
    return render(request, 'items/dashboard.html', context)


# ─── Cashier / POS Terminal ────────────────────────────────

def pos(request):
    cart = get_cart(request)
    cart_items, subtotal = cart_totals(cart)
    q = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    products = Item.objects.filter(amount__gt=0)
    if q:
        products = products.filter(
            Q(name__icontains=q) | Q(barcode__icontains=q)
        )
    if category:
        products = products.filter(category__iexact=category)
    products = products[:48]
    categories = (
        Item.objects.filter(amount__gt=0)
        .exclude(category='')
        .values_list('category', flat=True)
        .distinct()
        .order_by('category')
    )
    return render(request, 'items/pos.html', {
        'products': products,
        'cart_items': cart_items,
        'subtotal': subtotal,
        'cart_count': sum(c['quantity'] for c in cart_items),
        'q': q,
        'category': category,
        'categories': categories,
    })


@require_POST
def cart_add(request, pk):
    item = get_object_or_404(Item, pk=pk)
    cart = get_cart(request)
    key = str(pk)
    current = cart.get(key, 0)
    if current + 1 > item.amount:
        messages.error(request, f'Not enough stock for {item.name}. Available: {item.amount}')
    else:
        cart[key] = current + 1
        save_cart(request, cart)
        messages.success(request, f'Added {item.name}')
    next_url = request.POST.get('next') or request.META.get('HTTP_REFERER') or '/pos/'
    return redirect(next_url)


@require_POST
def cart_update(request, pk):
    cart = get_cart(request)
    key = str(pk)
    try:
        qty = int(request.POST.get('quantity', 1))
    except (TypeError, ValueError):
        qty = 1
    item = get_object_or_404(Item, pk=pk)
    if qty <= 0:
        cart.pop(key, None)
    elif qty > item.amount:
        messages.error(request, f'Max available: {item.amount}')
        cart[key] = item.amount
    else:
        cart[key] = qty
    save_cart(request, cart)
    return redirect('pos')


@require_POST
def cart_remove(request, pk):
    cart = get_cart(request)
    cart.pop(str(pk), None)
    save_cart(request, cart)
    return redirect('pos')


@require_POST
def cart_clear(request):
    save_cart(request, {})
    messages.info(request, 'Cart cleared')
    return redirect('pos')


@require_POST
def checkout(request):
    cart = get_cart(request)
    if not cart:
        messages.warning(request, 'Cart is empty')
        return redirect('pos')

    cart_items, subtotal = cart_totals(cart)
    errors = []
    for row in cart_items:
        if row['quantity'] > row['item'].amount:
            errors.append(f"{row['item'].name}: only {row['item'].amount} left")

    if errors:
        for e in errors:
            messages.error(request, e)
        return redirect('pos')

    # Create sales & reduce stock
    for row in cart_items:
        item = row['item']
        qty = row['quantity']
        Sale.objects.create(
            item=item,
            quantity=qty,
            unit_price=item.price,
            total_price=item.price * qty,
        )
        item.amount -= qty
        item.save(update_fields=['amount', 'updated_at'])

    save_cart(request, {})
    messages.success(request, f'Sale completed! Total: {subtotal:.2f}')
    return redirect('pos')


# ─── Inventory ─────────────────────────────────────────────

def inventory(request):
    q = request.GET.get('q', '').strip()
    filter_stock = request.GET.get('stock', '')
    items = Item.objects.all()
    if q:
        items = items.filter(Q(name__icontains=q) | Q(barcode__icontains=q) | Q(description__icontains=q))
    if filter_stock == 'low':
        items = items.filter(amount__lte=F('low_stock_threshold'), amount__gt=0)
    elif filter_stock == 'out':
        items = items.filter(amount=0)
    elif filter_stock == 'ok':
        items = items.filter(amount__gt=F('low_stock_threshold'))

    selected_id = request.GET.get('id')
    selected = None
    if selected_id:
        selected = Item.objects.filter(pk=selected_id).first()

    return render(request, 'items/inventory.html', {
        'items': items,
        'selected': selected,
        'q': q,
        'filter_stock': filter_stock,
        'total_count': Item.objects.count(),
        'low_count': Item.objects.filter(amount__lte=F('low_stock_threshold')).count(),
    })


@require_POST
def inventory_adjust(request, pk):
    item = get_object_or_404(Item, pk=pk)
    action = request.POST.get('action')
    try:
        delta = int(request.POST.get('delta', 0))
    except (TypeError, ValueError):
        delta = 0

    if action == 'set':
        item.amount = max(0, delta)
    elif action == 'add':
        item.amount += abs(delta)
    elif action == 'remove':
        item.amount = max(0, item.amount - abs(delta))
    item.save(update_fields=['amount', 'updated_at'])
    messages.success(request, f'Stock updated: {item.name} → {item.amount}')
    return redirect(f'/inventory/?id={pk}')


# ─── Product list / CRUD helpers ───────────────────────────

def product_list(request):
    q = request.GET.get('q', '').strip()
    items = Item.objects.all()
    if q:
        items = items.filter(Q(name__icontains=q) | Q(barcode__icontains=q))
    return render(request, 'items/list.html', {'items': items, 'q': q})


def product_create(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        barcode = request.POST.get('barcode', '').strip()
        price = request.POST.get('price', '0')
        amount = request.POST.get('amount', '0')
        description = request.POST.get('description', '')
        category = request.POST.get('category', 'General').strip() or 'General'
        if not name or not barcode:
            messages.error(request, 'Name and barcode are required')
            return redirect('product_list')
        if Item.objects.filter(barcode=barcode).exists():
            messages.error(request, 'Barcode already exists')
            return redirect('product_list')
        try:
            item = Item(
                name=name,
                barcode=barcode,
                price=Decimal(price),
                amount=int(amount),
                description=description,
                category=category,
            )
            if request.FILES.get('image'):
                item.image = request.FILES['image']
            item.save()
            messages.success(request, f'Product "{name}" created')
        except Exception as e:
            messages.error(request, str(e))
        return redirect('product_list')
    return redirect('product_list')


@require_POST
def product_edit(request, pk):
    item = get_object_or_404(Item, pk=pk)
    item.name = request.POST.get('name', item.name).strip() or item.name
    barcode = request.POST.get('barcode', item.barcode).strip()
    if barcode != item.barcode and Item.objects.filter(barcode=barcode).exists():
        messages.error(request, 'Barcode already exists')
        return redirect('product_list')
    item.barcode = barcode
    try:
        item.price = Decimal(request.POST.get('price', item.price))
        item.amount = int(request.POST.get('amount', item.amount))
    except Exception:
        pass
    item.description = request.POST.get('description', item.description)
    item.category = request.POST.get('category', item.category).strip() or item.category
    if request.FILES.get('image'):
        item.image = request.FILES['image']
    item.save()
    messages.success(request, f'Updated {item.name}')
    return redirect('product_list')


@require_POST
def product_delete(request, pk):
    item = get_object_or_404(Item, pk=pk)
    name = item.name
    item.delete()
    messages.success(request, f'Deleted {name}')
    return redirect('product_list')


# ─── Barcode lookup (AJAX for POS) ─────────────────────────

@require_GET
def barcode_lookup(request):
    code = request.GET.get('code', '').strip()
    if not code:
        return JsonResponse({'ok': False, 'error': 'Empty barcode'})
    try:
        item = Item.objects.get(barcode=code)
        return JsonResponse({
            'ok': True,
            'id': item.id,
            'name': item.name,
            'price': str(item.price),
            'amount': item.amount,
            'image': item.image.url if item.image else '',
        })
    except Item.DoesNotExist:
        return JsonResponse({'ok': False, 'error': 'Product not found'})
