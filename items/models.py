from django.db import models
from django.core.validators import MinValueValidator
from decimal import Decimal


class Item(models.Model):
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=50, blank=True, default='General', db_index=True)
    barcode = models.CharField(max_length=50, unique=True, db_index=True)
    description = models.TextField(blank=True, default='')
    image = models.ImageField(upload_to='products/', blank=True, null=True)
    price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))])
    amount = models.PositiveIntegerField(default=0, help_text='Stock quantity')
    low_stock_threshold = models.PositiveIntegerField(default=5)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Product'
        verbose_name_plural = 'Products'

    def __str__(self):
        return f'{self.name} ({self.barcode})'

    @property
    def is_low_stock(self):
        return self.amount <= self.low_stock_threshold

    @property
    def stock_status(self):
        if self.amount == 0:
            return 'out'
        if self.is_low_stock:
            return 'low'
        return 'ok'


class Sale(models.Model):
    item = models.ForeignKey(Item, on_delete=models.SET_NULL, null=True, related_name='sales')
    quantity = models.PositiveIntegerField(default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    total_price = models.DecimalField(max_digits=12, decimal_places=2)
    sold_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-sold_at']
        verbose_name = 'Sale'
        verbose_name_plural = 'Sales'

    def __str__(self):
        name = self.item.name if self.item else 'Deleted item'
        return f'{name} x{self.quantity} = {self.total_price}'

    def save(self, *args, **kwargs):
        if not self.total_price:
            self.total_price = self.unit_price * self.quantity
        super().save(*args, **kwargs)
