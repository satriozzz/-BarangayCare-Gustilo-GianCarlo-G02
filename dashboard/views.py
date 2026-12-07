from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render

from accounts.models import CustomUser

from .forms import HealthCenterSettingsForm
from .models import HealthCenterSettings


def dashboard_context():
    return {'health_center': HealthCenterSettings.get_solo()}


@login_required
def admin_dashboard(request):
    if request.user.role != 'ADMIN':
        return redirect('health_worker_dashboard')

    context = dashboard_context()
    context['health_workers'] = CustomUser.objects.filter(
        role=CustomUser.Role.HEALTH_WORKER,
        is_active=True,
    ).order_by('first_name', 'last_name', 'username')
    return render(request, 'dashboard/owner.html', context)


@login_required
def health_worker_dashboard(request):
    if request.user.role != 'HEALTH_WORKER':
        return redirect('admin_dashboard')

    return render(request, 'dashboard/staff.html', dashboard_context())


@login_required
def health_center_settings(request):
    if request.user.role != 'ADMIN':
        raise PermissionDenied

    settings = HealthCenterSettings.get_solo()
    if request.method == 'POST':
        form = HealthCenterSettingsForm(
            request.POST,
            request.FILES,
            instance=settings,
        )
        if form.is_valid():
            form.save()
            messages.success(request, 'Health center settings saved.')
            return redirect('health_center_settings')
    else:
        form = HealthCenterSettingsForm(instance=settings)

    return render(request, 'dashboard/health_center_settings.html', {
        'form': form,
        'health_center': settings,
    })
