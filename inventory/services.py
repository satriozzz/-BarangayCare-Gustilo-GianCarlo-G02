from django.db import transaction
from django.utils import timezone

from patients.models import Patient, PatientVisit

from .models import (
    DispenseLine,
    DispenseTransaction,
    Medicine,
    StockAllocation,
    StockBatch,
)


class DispensingError(Exception):
    """A user-correctable problem while recording a medicine dispense."""


@transaction.atomic
def record_dispense(visit, staff_member, notes, requested_lines):
    """Record a dispense and allocate stock in earliest-expiry-first order."""
    if not requested_lines:
        raise DispensingError('Add at least one medicine before saving the dispense.')
    if any(line['quantity_requested'] <= 0 for line in requested_lines):
        raise DispensingError('Requested quantities must be greater than zero.')

    locked_visit = PatientVisit.objects.select_for_update().get(pk=visit.pk)
    patient = Patient.objects.select_for_update().get(pk=locked_visit.patient_id)
    if not patient.is_active:
        raise DispensingError('This patient is inactive and cannot receive medicine.')

    medicine_ids = [line['medicine'].pk for line in requested_lines]
    if len(medicine_ids) != len(set(medicine_ids)):
        raise DispensingError('Add each medicine once and combine its quantity on that line.')

    medicines = {
        medicine.pk: medicine
        for medicine in Medicine.objects.select_for_update().filter(
            pk__in=medicine_ids,
            is_active=True,
        )
    }
    if len(medicines) != len(set(medicine_ids)):
        raise DispensingError('One of the selected medicines is no longer active.')

    today = timezone.localdate()
    batches = list(
        StockBatch.objects.select_for_update().filter(
            medicine_id__in=medicine_ids,
            medicine__is_active=True,
            quantity_remaining__gt=0,
            expires_on__gte=today,
        ).order_by('medicine_id', 'expires_on', 'received_on', 'id')
    )
    batches_by_medicine = {}
    for batch in batches:
        batches_by_medicine.setdefault(batch.medicine_id, []).append(batch)

    for line in requested_lines:
        medicine = medicines[line['medicine'].pk]
        available = sum(
            batch.quantity_remaining
            for batch in batches_by_medicine.get(medicine.pk, [])
        )
        requested = line['quantity_requested']
        if requested > available:
            raise DispensingError(
                f'Not enough unexpired stock for {medicine}. '
                f'Requested {requested}; available {available}.'
            )

    dispense = DispenseTransaction.objects.create(
        visit=locked_visit,
        recorded_by=staff_member,
        notes=notes,
    )

    for line_data in requested_lines:
        medicine = medicines[line_data['medicine'].pk]
        line = DispenseLine.objects.create(
            transaction=dispense,
            medicine=medicine,
            quantity_requested=line_data['quantity_requested'],
            directions=line_data.get('directions', ''),
        )

        quantity_needed = line.quantity_requested
        for batch in batches_by_medicine.get(medicine.pk, []):
            if quantity_needed == 0:
                break

            quantity_from_batch = min(batch.quantity_remaining, quantity_needed)
            if quantity_from_batch <= 0:
                continue

            batch.quantity_remaining -= quantity_from_batch
            batch.save(update_fields=['quantity_remaining'])
            StockAllocation.objects.create(
                dispense_line=line,
                stock_batch=batch,
                quantity=quantity_from_batch,
            )
            quantity_needed -= quantity_from_batch

        if quantity_needed:
            # Protect against unexpected stock changes even while this request
            # is being processed; the atomic block rolls back every write.
            raise DispensingError(f'Stock changed while recording {medicine}. Please retry.')

    return dispense
