from datetime import date, datetime, time, timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, F, IntegerField, Q, Sum
from django.db.models.functions import Coalesce
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils import timezone

from patients.models import PatientVisit

from .models import DispenseLine, DispenseTransaction, Medicine, StockBatch
from .views import inventory_staff_required


def selected_month(value, today):
    if value:
        try:
            parsed = datetime.strptime(value, '%Y-%m').date()
            return parsed.replace(day=1), None
        except ValueError:
            return today.replace(day=1), 'Choose a valid month.'
    return today.replace(day=1), None


@inventory_staff_required
def report_home(request):
    today = timezone.localdate()
    month_start, month_error = selected_month(request.GET.get('month', ''), today)
    if month_start.month == 12:
        next_month_start = date(month_start.year + 1, 1, 1)
    else:
        next_month_start = date(month_start.year, month_start.month + 1, 1)
    near_expiry_end = today + timedelta(days=30)

    visits = PatientVisit.objects.filter(
        visit_date__gte=month_start,
        visit_date__lt=next_month_start,
    ).select_related('patient', 'created_by')
    dispense_transactions = DispenseTransaction.objects.filter(
        dispensed_at__gte=timezone.make_aware(datetime.combine(month_start, time.min)),
        dispensed_at__lt=timezone.make_aware(datetime.combine(next_month_start, time.min)),
    ).select_related('visit__patient', 'recorded_by')

    if request.user.role == 'HEALTH_WORKER':
        visits = visits.filter(created_by=request.user)
        dispense_transactions = dispense_transactions.filter(visit__created_by=request.user)
    elif request.user.role != 'ADMIN':
        raise PermissionDenied

    purpose_counts = visits.values('purpose').annotate(total=Count('pk')).order_by('purpose')
    purpose_labels = dict(PatientVisit.PURPOSE_CHOICES)
    purpose_rows = [
        {
            'purpose': purpose_labels.get(row['purpose'], row['purpose']),
            'total': row['total'],
        }
        for row in purpose_counts
    ]
    highest_purpose_count = max(
        (row['total'] for row in purpose_rows),
        default=0,
    )
    visit_purpose_rows = [
        {
            **row,
            'chart_percent': max(
                6,
                round(row['total'] * 100 / highest_purpose_count),
            ) if highest_purpose_count else 0,
        }
        for row in purpose_rows
    ]

    inventory = Medicine.objects.filter(is_active=True).select_related('category').annotate(
        available_stock=Coalesce(
            Sum(
                'batches__quantity_remaining',
                filter=Q(batches__expires_on__gte=today),
            ),
            0,
            output_field=IntegerField(),
        )
    ).order_by('generic_name', 'strength', 'form')
    low_stock_medicines = inventory.filter(
        available_stock__lte=F('low_stock_threshold')
    )
    near_expiry_batches = StockBatch.objects.filter(
        medicine__is_active=True,
        quantity_remaining__gt=0,
        expires_on__gte=today,
        expires_on__lte=near_expiry_end,
    ).select_related('medicine').order_by('expires_on', 'received_on', 'id')
    expired_batches = StockBatch.objects.filter(
        medicine__is_active=True,
        quantity_remaining__gt=0,
        expires_on__lt=today,
    ).select_related('medicine').order_by('expires_on', 'received_on', 'id')

    dispense_rows = DispenseLine.objects.filter(
        transaction__in=dispense_transactions,
    ).values(
        'transaction__dispensed_at__date',
        'medicine__generic_name',
        'medicine__strength',
        'medicine__dispensing_unit',
        'transaction__visit_id',
        'transaction__visit__patient__first_name',
        'transaction__visit__patient__last_name',
        'transaction__recorded_by__first_name',
        'transaction__recorded_by__last_name',
        'transaction__recorded_by__username',
    ).annotate(
        quantity=Sum('quantity_requested'),
    ).order_by(
        'transaction__dispensed_at__date',
        'medicine__generic_name',
        'transaction__visit_id',
    )
    dispensing_summary = [
        {
            'day': row['transaction__dispensed_at__date'],
            'medicine': f"{row['medicine__generic_name']} {row['medicine__strength']}",
            'unit': row['medicine__dispensing_unit'],
            'visit_id': row['transaction__visit_id'],
            'patient': f"{row['transaction__visit__patient__last_name']}, {row['transaction__visit__patient__first_name']}",
            'staff': (
                f"{row['transaction__recorded_by__first_name']} "
                f"{row['transaction__recorded_by__last_name']}"
            ).strip() or row['transaction__recorded_by__username'],
            'quantity': row['quantity'],
        }
        for row in dispense_rows
    ]

    return render(request, 'inventory/reports.html', {
        'month_value': month_start.strftime('%Y-%m'),
        'month_label': month_start.strftime('%B %Y'),
        'month_error': month_error,
        'visit_count': visits.count(),
        'visit_purpose_rows': visit_purpose_rows,
        'dispense_transaction_count': dispense_transactions.count(),
        'dispensing_summary': dispensing_summary,
        'inventory': inventory,
        'low_stock_medicines': low_stock_medicines,
        'near_expiry_batches': near_expiry_batches,
        'expired_batches': expired_batches,
        'near_expiry_end': near_expiry_end,
    })
