from django.contrib import admin

from .models import HealthCenterSettings


@admin.register(HealthCenterSettings)
class HealthCenterSettingsAdmin(admin.ModelAdmin):
    list_display = ('name', 'barangay', 'municipality', 'province', 'updated_at')

    def has_add_permission(self, request):
        return not HealthCenterSettings.objects.filter(pk=1).exists()
