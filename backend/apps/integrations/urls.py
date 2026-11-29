from django.urls import path

from . import views

BASE = 'me/organizations/<slug:slug>/integrations/'
DETAIL = BASE + '<uuid:integration_id>/'

urlpatterns = [
    path(BASE, views.IntegrationsView.as_view(), name='site-integrations'),
    path(DETAIL, views.IntegrationView.as_view(), name='site-integration'),
    path(DETAIL + 'verify/', views.VerifyIntegrationView.as_view(), name='verify-site-integration'),
    path(DETAIL + 'credentials/', views.CredentialsView.as_view(), name='site-credentials'),
    path(
        DETAIL + 'credentials/<uuid:credential_id>/',
        views.CredentialView.as_view(),
        name='site-credential',
    ),
    path(
        DETAIL + 'credentials/<uuid:credential_id>/rotate/',
        views.CredentialsView.as_view(),
        name='rotate-site-credential',
    ),
    path(DETAIL + 'activity/', views.ActivityView.as_view(), name='site-activity'),
    path('integrations/events/', views.SiteEventsView.as_view(), name='site-event-proposals'),
    path(
        'integrations/events/<str:origin_id>/',
        views.SiteEventView.as_view(),
        name='site-event-state',
    ),
    path('integrations/changes/', views.SiteChangesView.as_view(), name='site-changes'),
]
