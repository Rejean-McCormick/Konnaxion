"""
URL router for the Ekoh app.
Import this in the project-level urls:

    path("api/v1/ekoh/", include("konnaxion.ekoh.urls"))
"""

from django.urls import path

from konnaxion.ekoh.views.profile import ProfileView
from konnaxion.ekoh.views.catalogue import CatalogueView

app_name = "ekoh"

urlpatterns = [
    path("catalogue/", CatalogueView.as_view(), name="catalogue"),
    path("profile/<int:uid>/", ProfileView.as_view(), name="profile"),
]
