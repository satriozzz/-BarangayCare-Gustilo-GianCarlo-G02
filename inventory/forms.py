from django import forms
from django.db.models import Q
from django.forms import BaseFormSet, formset_factory
from django.utils import timezone

from patients.models import PatientVisit

from .models import DispenseTransaction, Medicine, MedicineCategory, StockBatch


class MedicineCategoryForm(forms.ModelForm):
    class Meta:
        model = MedicineCategory
        fields = ['name', 'description', 'is_active']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }


class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = [
            'category',
            'code',
            'generic_name',
            'brand_name',
            'form',
            'strength',
            'dispensing_unit',
            'low_stock_threshold',
            'is_active',
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        categories = MedicineCategory.objects.filter(is_active=True)
        if self.instance.pk and self.instance.category_id:
            categories = MedicineCategory.objects.filter(
                Q(is_active=True) | Q(pk=self.instance.category_id)
            )
        self.fields['category'].queryset = categories.order_by('name')


class StockBatchForm(forms.ModelForm):
    class Meta:
        model = StockBatch
        fields = ['batch_number', 'received_on', 'expires_on', 'quantity_received']
        widgets = {
            'received_on': forms.DateInput(attrs={'type': 'date'}),
            'expires_on': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, medicine=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.medicine = medicine

    def clean_batch_number(self):
        batch_number = self.cleaned_data['batch_number']
        if self.medicine and StockBatch.objects.filter(
            medicine=self.medicine,
            batch_number=batch_number,
        ).exists():
            raise forms.ValidationError(
                'This batch number already exists for this medicine.'
            )
        return batch_number


class StockBatchUpdateForm(forms.ModelForm):
    class Meta:
        model = StockBatch
        fields = ['batch_number', 'received_on', 'expires_on']
        widgets = {
            'received_on': forms.DateInput(attrs={'type': 'date'}),
            'expires_on': forms.DateInput(attrs={'type': 'date'}),
        }


class DispenseTransactionForm(forms.ModelForm):
    class Meta:
        model = DispenseTransaction
        fields = ['visit', 'notes']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        visits = PatientVisit.objects.filter(
            patient__is_active=True
        ).select_related('patient')
        if user and user.role == 'HEALTH_WORKER':
            visits = visits.filter(created_by=user)
        elif not user or user.role != 'ADMIN':
            visits = visits.none()
        self.fields['visit'].queryset = visits.order_by('-visit_date', '-id')
        self.fields['visit'].label_from_instance = lambda visit: (
            f'{visit.patient} · {visit.visit_date:%b %d, %Y} · '
            f'{visit.get_purpose_display()}'
        )


class DispenseLineForm(forms.Form):
    medicine = forms.ModelChoiceField(queryset=Medicine.objects.none())
    quantity_requested = forms.IntegerField(min_value=1)
    directions = forms.CharField(max_length=255, required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        today = timezone.localdate()
        self.fields['medicine'].queryset = Medicine.objects.filter(
            is_active=True,
            batches__quantity_remaining__gt=0,
            batches__expires_on__gte=today,
        ).distinct().order_by('generic_name', 'strength', 'form')


class BaseDispenseLineFormSet(BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return

        medicine_ids = [
            form.cleaned_data['medicine'].pk
            for form in self.forms
            if form.cleaned_data.get('medicine')
        ]
        if len(medicine_ids) != len(set(medicine_ids)):
            raise forms.ValidationError(
                'Add each medicine once and combine its quantity on that line.'
            )


DispenseLineFormSet = formset_factory(
    DispenseLineForm,
    formset=BaseDispenseLineFormSet,
    extra=1,
    min_num=1,
    validate_min=True,
)
