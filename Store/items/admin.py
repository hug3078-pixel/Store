from django.contrib import admin
from .models import Item, Sale


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'barcode', 'price', 'amount', 'stock_status', 'updated_at')
    list_filter = ('category', 'created_at')
    search_fields = ('name', 'barcode', 'description')
    list_editable = ('price', 'amount')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        (None, {'fields': ('name', 'category', 'barcode', 'description', 'image')}),
        ('Pricing & Stock', {'fields': ('price', 'amount', 'low_stock_threshold')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at'), 'classes': ('collapse',)}),
    )


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('item', 'quantity', 'unit_price', 'total_price', 'sold_at')
    list_filter = ('sold_at',)
    search_fields = ('item__name', 'item__barcode')
    date_hierarchy = 'sold_at'
    readonly_fields = ('sold_at',)

# Brand admin panel
admin.site.site_header = 'Market Store Admin'
admin.site.site_title = 'Market Store'
admin.site.index_title = 'Dashboard & Management'
