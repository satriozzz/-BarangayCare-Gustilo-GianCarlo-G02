
from django.shortcuts import render

from dashboard.models import HealthCenterSettings


def public_home(request):
    """Show public BarangayCare information without exposing dashboard data."""
    return render(request, 'home.html', {
        'health_center': HealthCenterSettings.objects.filter(pk=1).first(),
    })


def custom_404(request, exception):
    return render(request, '404.html', status=404)


def custom_500(request):
    return render(request, '500.html', status=500)
