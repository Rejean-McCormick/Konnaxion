"""
URL router for the Ekoh app.
Import this in the project-level urls:

    path("api/v1/ekoh/", include("konnaxion.ekoh.urls"))
"""

from django.urls import path

from konnaxion.ekoh.views.profile import ProfileView
from konnaxion.ekoh.views.catalogue import CatalogueView, CatalogueRelationsView, CatalogueDomainsView

from konnaxion.ekoh.views.experience import ExperienceListView, ExperienceDetailView, DossierContextView

from konnaxion.ekoh.views.competence import CompetenceListView, CompetenceDetailView

from konnaxion.ekoh.views.consent import (ConsentListView, ConsentDetailView, SharedDiscoveryView, SharedConsultationView)

from konnaxion.ekoh.views.expertise_lens import ExpertiseReadingView

from konnaxion.ekoh.views.discovery import ExpertiseDiscoveryView
from konnaxion.ekoh.views.fakeplant_simulation import FakePlantSimulationDiscoveryView

app_name = "ekoh"

from konnaxion.ekoh.views.native_preview import NativeContextView, NativePreviewView

from konnaxion.ekoh.views.native_admission import NativeAdmissionView

from konnaxion.ekoh.views.native_draft import NativeDraftView

urlpatterns = [
    path("me/native-dossier/draft/", NativeDraftView.as_view(), name="native-dossier-draft"),
    path("me/native-dossier/admission/", NativeAdmissionView.as_view(), name="native-dossier-admission"),
    path("me/native-dossier/context/", NativeContextView.as_view(), name="native-dossier-context"),
    path("me/native-dossier/preview/", NativePreviewView.as_view(), name="native-dossier-preview"),
    path("simulation/expertise/", FakePlantSimulationDiscoveryView.as_view(), name="fakeplant-simulation-discovery"),
    path("me/context/", DossierContextView.as_view(), name="dossier-context"),
    path("me/expertise-discovery/", ExpertiseDiscoveryView.as_view(), name="expertise-discovery"),
    path("me/expertise-reading/", ExpertiseReadingView.as_view(), name="expertise-reading"),
    path("me/consents/", ConsentListView.as_view(), name="consent-list"),
    path("me/consents/<uuid:grant_id>/", ConsentDetailView.as_view(), name="consent-detail"),
    path("shared/discovery/<uuid:grant_id>/", SharedDiscoveryView.as_view(), name="shared-discovery"),
    path("shared/consultation/<uuid:grant_id>/", SharedConsultationView.as_view(), name="shared-consultation"),
    path("me/competences/", CompetenceListView.as_view(), name="competence-list"),
    path("me/competences/<uuid:competence_id>/", CompetenceDetailView.as_view(), name="competence-detail"),
    path("me/experiences/", ExperienceListView.as_view(), name="experience-list"),
    path("me/experiences/<uuid:experience_id>/", ExperienceDetailView.as_view(), name="experience-detail"),
    path("catalogue/relations/", CatalogueRelationsView.as_view(), name="catalogue-relations"),
    path("catalogue/domains/", CatalogueDomainsView.as_view(), name="catalogue-domains"),
    path("catalogue/", CatalogueView.as_view(), name="catalogue"),
    path("profile/<int:uid>/", ProfileView.as_view(), name="profile"),
]
