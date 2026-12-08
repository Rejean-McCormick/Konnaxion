"""Focused HTTP mounts of the actual EkoH and Worlds runtime URL modules.

Match config/urls.py + config/world_urls.py for these surfaces. This is not
an alternative product router and is never used outside the disposable test.
"""
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.decorators.csrf import ensure_csrf_cookie


@ensure_csrf_cookie
def csrf_cookie(request):
    return JsonResponse({'fixture': True})


world_patterns = [
    path('', include('konnaxion.worlds.runtime_urls')),
    path('v1/ekoh/', include(('konnaxion.ekoh.urls', 'ekoh'), namespace='world_ekoh')),
]
urlpatterns = [
    path('_fixture/csrf/', csrf_cookie),
    re_path(r'^api/u/[a-z0-9](?:[a-z0-9-]{0,118}[a-z0-9])?/w/'
            r'[a-z0-9](?:[a-z0-9-]{0,118}[a-z0-9])?/',
            include((world_patterns, 'http_world'), namespace='http_world')),
    re_path(r'^api/w/[a-z0-9](?:[a-z0-9-]{0,118}[a-z0-9])?/',
            include((world_patterns, 'http_world'), namespace='legacy_world')),
    path('api/v1/ekoh/', include(('konnaxion.ekoh.urls', 'ekoh'), namespace='unscoped_ekoh')),
]
