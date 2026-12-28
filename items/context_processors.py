from django.db.models import F


def low_stock_alerts(request):
    try:
        from .models import Item
        items = list(
            Item.objects.filter(amount__lte=F('low_stock_threshold'))
            .order_by('amount')[:15]
        )
        return {
            'low_stock_nav': len(items),
            'low_stock_items_nav': items,
        }
    except Exception:
        return {'low_stock_nav': 0, 'low_stock_items_nav': []}
