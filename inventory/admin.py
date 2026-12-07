from django.contrib import admin

from .models import (
    DispenseLine,
    DispenseTransaction,
    Medicine,
    MedicineCategory,
    StockAllocation,
    StockBatch,
)


@admin.register(MedicineCategory)
class MedicineCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name',)


@admin.register(Medicine)
class MedicineAdmin(admin.ModelAdmin):
    list_display = ('code', 'generic_name', 'category', 'low_stock_threshold', 'is_active')
    list_filter = ('category', 'is_active', 'form')
    search_fields = ('code', 'generic_name', 'brand_name')


@admin.register(StockBatch)
class StockBatchAdmin(admin.ModelAdmin):
    list_display = (
        'medicine',
        'batch_number',
        'received_on',
        'expires_on',
        'quantity_received',
        'quantity_remaining',
    )
    list_filter = ('expires_on', 'received_on')
    search_fields = ('medicine__generic_name', 'medicine__code', 'batch_number')


class DispenseLineInline(admin.TabularInline):
    model = DispenseLine
    extra = 0
    show_change_link = True


@admin.register(DispenseTransaction)
class DispenseTransactionAdmin(admin.ModelAdmin):
    list_display = ('id', 'visit', 'recorded_by', 'dispensed_at')
    list_filter = ('dispensed_at',)
    search_fields = ('visit__patient__first_name', 'visit__patient__last_name')
    inlines = [DispenseLineInline]


@admin.register(DispenseLine)
class DispenseLineAdmin(admin.ModelAdmin):
    list_display = ('transaction', 'medicine', 'quantity_requested')
    list_filter = ('medicine',)
    search_fields = ('medicine__generic_name', 'medicine__code')


@admin.register(StockAllocation)
class StockAllocationAdmin(admin.ModelAdmin):
    list_display = ('dispense_line', 'stock_batch', 'quantity', 'created_at')
    list_filter = ('created_at',)
