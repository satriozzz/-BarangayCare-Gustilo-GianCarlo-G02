from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class MedicineCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'medicine categories'

    def __str__(self):
        return self.name


class Medicine(models.Model):
    category = models.ForeignKey(
        MedicineCategory,
        on_delete=models.PROTECT,
        related_name='medicines',
    )
    code = models.CharField(max_length=40, unique=True)
    generic_name = models.CharField(max_length=150)
    brand_name = models.CharField(max_length=150, blank=True)
    form = models.CharField(max_length=60)
    strength = models.CharField(max_length=60)
    dispensing_unit = models.CharField(max_length=40)
    low_stock_threshold = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['generic_name', 'strength', 'form']
        constraints = [
            models.CheckConstraint(
                condition=Q(low_stock_threshold__gte=0),
                name='inventory_threshold_nonnegative',
            ),
        ]

    def __str__(self):
        return f'{self.generic_name} {self.strength} ({self.form})'


class StockBatch(models.Model):
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name='batches',
    )
    batch_number = models.CharField(max_length=80)
    received_on = models.DateField()
    expires_on = models.DateField()
    quantity_received = models.PositiveIntegerField()
    quantity_remaining = models.PositiveIntegerField(default=None)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='received_stock_batches',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['expires_on', 'received_on', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['medicine', 'batch_number'],
                name='inventory_unique_medicine_batch',
            ),
            models.CheckConstraint(
                condition=Q(quantity_received__gt=0),
                name='inventory_batch_received_positive',
            ),
            models.CheckConstraint(
                condition=Q(quantity_remaining__gte=0),
                name='inventory_batch_remaining_nonnegative',
            ),
            models.CheckConstraint(
                condition=Q(quantity_remaining__lte=models.F('quantity_received')),
                name='inventory_batch_remaining_not_over_received',
            ),
        ]

    def clean(self):
        super().clean()

        if self.quantity_remaining is None and self.quantity_received is not None:
            self.quantity_remaining = self.quantity_received

        if self.received_on and self.expires_on and self.expires_on <= self.received_on:
            raise ValidationError({
                'expires_on': 'Expiry date must be after the date received.'
            })

        if (
            self.quantity_received is not None
            and self.quantity_remaining is not None
            and self.quantity_remaining > self.quantity_received
        ):
            raise ValidationError({
                'quantity_remaining': 'Remaining stock cannot exceed the amount received.'
            })

    def save(self, *args, **kwargs):
        if self._state.adding and self.quantity_remaining is None:
            self.quantity_remaining = self.quantity_received
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.medicine} · {self.batch_number}'


class DispenseTransaction(models.Model):
    visit = models.ForeignKey(
        'patients.PatientVisit',
        on_delete=models.PROTECT,
        related_name='dispenses',
    )
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='dispensed_transactions',
    )
    dispensed_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['-dispensed_at', '-id']

    def __str__(self):
        return f'Dispense {self.pk} for visit {self.visit_id}'


class DispenseLine(models.Model):
    transaction = models.ForeignKey(
        DispenseTransaction,
        on_delete=models.PROTECT,
        related_name='lines',
    )
    medicine = models.ForeignKey(
        Medicine,
        on_delete=models.PROTECT,
        related_name='dispense_lines',
    )
    quantity_requested = models.PositiveIntegerField()
    directions = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['id']
        constraints = [
            models.UniqueConstraint(
                fields=['transaction', 'medicine'],
                name='dispense_one_line_per_medicine',
            ),
            models.CheckConstraint(
                condition=Q(quantity_requested__gt=0),
                name='dispense_requested_quantity_positive',
            ),
        ]

    def __str__(self):
        return f'{self.medicine}: {self.quantity_requested}'


class StockAllocation(models.Model):
    dispense_line = models.ForeignKey(
        DispenseLine,
        on_delete=models.PROTECT,
        related_name='allocations',
    )
    stock_batch = models.ForeignKey(
        StockBatch,
        on_delete=models.PROTECT,
        related_name='allocations',
    )
    quantity = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['stock_batch__expires_on', 'stock_batch__received_on', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['dispense_line', 'stock_batch'],
                name='dispense_one_allocation_per_batch',
            ),
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name='dispense_allocation_quantity_positive',
            ),
        ]

    def __str__(self):
        return f'{self.quantity} from {self.stock_batch}'
