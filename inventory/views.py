from datetime import timedelta
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import F, IntegerField, Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import (
    DispenseLineFormSet,
    DispenseTransactionForm,
    MedicineCategoryForm,
    MedicineForm,
    StockBatchForm,
    StockBatchUpdateForm,
)
from .models import (
    DispenseTransaction,
    Medicine,
    MedicineCategory,
    StockBatch,
)
from .services import DispensingError, record_dispense


def inventory_staff_required(view_func):
    """Require a signed-in BarangayCare Admin or Health Worker."""
    @login_required
    @wraps(view_func)
    def wrapped_view(request, *args, **kwargs):
        if request.user.role not in ('ADMIN', 'HEALTH_WORKER'):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapped_view


def medicines_with_available_stock(today=None):
    if today is None:
        today = timezone.localdate()

    return Medicine.objects.select_related('category').annotate(
        available_stock=Coalesce(
            Sum(
                'batches__quantity_remaining',
                filter=Q(batches__expires_on__gte=today),
            ),
            0,
            output_field=IntegerField(),
        )
    )


@inventory_staff_required
def inventory_home(request):
    today = timezone.localdate()
    near_expiry_end = today + timedelta(days=30)
    include_inactive = request.GET.get('include_inactive') == '1'
    search_query = request.GET.get('search', '').strip()
    status_filter = request.GET.get('status', '').strip()

    medicines = medicines_with_available_stock(today)
    if not include_inactive:
        medicines = medicines.filter(is_active=True)

    if search_query:
        medicines = medicines.filter(
            Q(generic_name__icontains=search_query)
            | Q(brand_name__icontains=search_query)
            | Q(code__icontains=search_query)
            | Q(category__name__icontains=search_query)
        )

    active_batches = StockBatch.objects.filter(quantity_remaining__gt=0)
    if not include_inactive:
        active_batches = active_batches.filter(medicine__is_active=True)

    near_expiry_medicine_ids = active_batches.filter(
        expires_on__gte=today,
        expires_on__lte=near_expiry_end,
    ).values_list('medicine_id', flat=True)
    expired_medicine_ids = active_batches.filter(
        expires_on__lt=today,
    ).values_list('medicine_id', flat=True)

    if status_filter == 'low_stock':
        medicines = medicines.filter(
            available_stock__lte=F('low_stock_threshold')
        )
    elif status_filter == 'near_expiry':
        medicines = medicines.filter(pk__in=near_expiry_medicine_ids)
    elif status_filter == 'expired':
        medicines = medicines.filter(pk__in=expired_medicine_ids)
    else:
        status_filter = ''

    active_medicines = medicines_with_available_stock(today).filter(is_active=True)
    summary_batches = StockBatch.objects.filter(
        medicine__is_active=True,
        quantity_remaining__gt=0,
    )

    context = {
        'medicines': medicines,
        'search_query': search_query,
        'status_filter': status_filter,
        'include_inactive': include_inactive,
        'near_expiry_medicine_ids': set(near_expiry_medicine_ids),
        'expired_medicine_ids': set(expired_medicine_ids),
        'total_medicines': active_medicines.count(),
        'low_stock_count': active_medicines.filter(
            available_stock__lte=F('low_stock_threshold')
        ).count(),
        'near_expiry_count': summary_batches.filter(
            expires_on__gte=today,
            expires_on__lte=near_expiry_end,
        ).count(),
        'expired_batch_count': summary_batches.filter(
            expires_on__lt=today,
        ).count(),
    }
    return render(request, 'inventory/home.html', context)


@inventory_staff_required
def medicine_detail(request, pk):
    today = timezone.localdate()
    medicine = get_object_or_404(
        medicines_with_available_stock(today),
        pk=pk,
    )
    batches = medicine.batches.select_related('created_by').order_by(
        'expires_on', 'received_on', 'id'
    )
    return render(request, 'inventory/medicine_detail.html', {
        'medicine': medicine,
        'batches': batches,
        'today': today,
        'near_expiry_end': today + timedelta(days=30),
    })


@inventory_staff_required
def medicine_create(request):
    initial = {}
    requested_category = request.GET.get('category', '').strip()
    if requested_category.isdigit():
        category = MedicineCategory.objects.filter(
            pk=requested_category,
            is_active=True,
        ).first()
        if category:
            initial['category'] = category.pk

    form = MedicineForm(request.POST or None, initial=initial)
    if request.method == 'POST' and form.is_valid():
        medicine = form.save()
        messages.success(request, 'Medicine added to the catalog.')
        return redirect('medicine_detail', pk=medicine.pk)
    return render(request, 'inventory/medicine_form.html', {
        'form': form,
        'title': 'Add Medicine',
        'has_categories': form.fields['category'].queryset.exists(),
    })


@inventory_staff_required
def medicine_update(request, pk):
    medicine = get_object_or_404(Medicine, pk=pk)
    form = MedicineForm(request.POST or None, instance=medicine)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Medicine details updated.')
        return redirect('medicine_detail', pk=medicine.pk)
    return render(request, 'inventory/medicine_form.html', {
        'form': form,
        'title': 'Edit Medicine',
        'medicine': medicine,
        'has_categories': form.fields['category'].queryset.exists(),
    })


@inventory_staff_required
def medicine_deactivate(request, pk):
    medicine = get_object_or_404(Medicine, pk=pk)
    if request.method == 'POST':
        medicine.is_active = False
        medicine.save(update_fields=['is_active', 'updated_at'])
        messages.success(request, 'Medicine deactivated; its stock history was kept.')
        return redirect('inventory_home')
    return render(request, 'inventory/confirm_deactivate.html', {
        'object': medicine,
        'object_type': 'medicine',
        'cancel_url': 'medicine_detail',
        'cancel_pk': medicine.pk,
    })


@inventory_staff_required
def category_list(request):
    categories = MedicineCategory.objects.all()
    return render(request, 'inventory/category_list.html', {
        'categories': categories,
    })


@inventory_staff_required
def category_create(request):
    return_to_medicine = (
        request.GET.get('return_to') == 'medicine_create'
        or request.POST.get('return_to') == 'medicine_create'
    )
    form = MedicineCategoryForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        category = form.save()
        messages.success(request, 'Medicine category created.')
        if return_to_medicine:
            return redirect(
                f"{reverse('medicine_create')}?category={category.pk}"
            )
        return redirect('category_list')
    return render(request, 'inventory/category_form.html', {
        'form': form,
        'title': 'Add Category',
        'return_to_medicine': return_to_medicine,
    })


@inventory_staff_required
def category_update(request, pk):
    category = get_object_or_404(MedicineCategory, pk=pk)
    form = MedicineCategoryForm(request.POST or None, instance=category)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Medicine category updated.')
        return redirect('category_list')
    return render(request, 'inventory/category_form.html', {
        'form': form,
        'title': 'Edit Category',
        'category': category,
    })


@inventory_staff_required
def category_deactivate(request, pk):
    category = get_object_or_404(MedicineCategory, pk=pk)
    if request.method == 'POST':
        category.is_active = False
        category.save(update_fields=['is_active'])
        messages.success(request, 'Category deactivated; existing medicines were kept.')
        return redirect('category_list')
    return render(request, 'inventory/confirm_deactivate.html', {
        'object': category,
        'object_type': 'category',
        'cancel_url': 'category_list',
    })


@inventory_staff_required
def stock_batch_create(request, medicine_id):
    medicine = get_object_or_404(Medicine, pk=medicine_id, is_active=True)
    form = StockBatchForm(request.POST or None, medicine=medicine)
    if request.method == 'POST' and form.is_valid():
        batch = form.save(commit=False)
        batch.medicine = medicine
        batch.created_by = request.user
        batch.quantity_remaining = batch.quantity_received
        batch.save()
        messages.success(request, 'Stock batch received and added to inventory.')
        return redirect('medicine_detail', pk=medicine.pk)
    return render(request, 'inventory/batch_form.html', {
        'form': form,
        'medicine': medicine,
        'title': 'Receive Stock Batch',
    })


@inventory_staff_required
def stock_batch_update(request, pk):
    batch = get_object_or_404(
        StockBatch.objects.select_related('medicine'),
        pk=pk,
    )
    form = StockBatchUpdateForm(request.POST or None, instance=batch)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Stock batch details updated.')
        return redirect('medicine_detail', pk=batch.medicine_id)
    return render(request, 'inventory/batch_form.html', {
        'form': form,
        'medicine': batch.medicine,
        'batch': batch,
        'title': 'Edit Stock Batch Details',
    })


def accessible_dispenses(user):
    if user.role == 'ADMIN':
        return DispenseTransaction.objects.all()
    if user.role == 'HEALTH_WORKER':
        return DispenseTransaction.objects.filter(visit__created_by=user)
    raise PermissionDenied


@inventory_staff_required
def dispense_list(request):
    dispenses = accessible_dispenses(request.user).select_related(
        'visit__patient', 'recorded_by'
    ).prefetch_related('lines__medicine')
    return render(request, 'dispensing/list.html', {
        'dispenses': dispenses,
    })


@inventory_staff_required
def dispense_create(request):
    transaction_form = DispenseTransactionForm(
        request.POST or None,
        user=request.user,
    )
    line_formset = DispenseLineFormSet(request.POST or None)
    stock_error = None

    if (
        request.method == 'POST'
        and transaction_form.is_valid()
        and line_formset.is_valid()
    ):
        requested_lines = [
            form.cleaned_data
            for form in line_formset.forms
            if form.cleaned_data.get('medicine')
        ]
        try:
            dispense = record_dispense(
                visit=transaction_form.cleaned_data['visit'],
                staff_member=request.user,
                notes=transaction_form.cleaned_data['notes'],
                requested_lines=requested_lines,
            )
        except DispensingError as error:
            stock_error = str(error)
        else:
            messages.success(request, 'Medicine dispense recorded and stock updated.')
            return redirect('dispense_detail', pk=dispense.pk)

    return render(request, 'dispensing/form.html', {
        'transaction_form': transaction_form,
        'line_formset': line_formset,
        'stock_error': stock_error,
    })


@inventory_staff_required
def dispense_detail(request, pk):
    dispense = get_object_or_404(
        accessible_dispenses(request.user).select_related(
            'visit__patient', 'recorded_by'
        ).prefetch_related(
            'lines__medicine',
            'lines__allocations__stock_batch',
        ),
        pk=pk,
    )
    return render(request, 'dispensing/detail.html', {
        'dispense': dispense,
    })
