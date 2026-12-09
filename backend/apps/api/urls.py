from django.urls import include, path
from rest_framework.permissions import AllowAny
from rest_framework.routers import APIRootView, DefaultRouter

from .account_security_views import (
    EmailVerificationConfirmView,
    EmailVerificationRequestView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
)
from .auth_views import (
    CapabilitiesView,
    CsrfView,
    EnableOrganizerView,
    LoginView,
    LogoutView,
    MeView,
    RegisterView,
)
from .contribution_views import OwnEventsView, OwnEventView, SubmitOwnEventView
from .export_views import PublicEventExportView
from .nearby_views import NearbyEventsView
from .organization_request_views import (
    OwnOrganizationRequestsView,
    OwnOrganizationRequestView,
    SubmitOrganizationRequestView,
)
from .preference_views import OwnPreferencesView
from .team_views import (
    AcceptInvitationView,
    LeaveOrganizationView,
    OrganizationInvitationsView,
    OrganizationInvitationView,
    OrganizationMembersView,
    OrganizationMemberView,
    OwnOrganizationsView,
)
from .views import (
    AudienceViewSet,
    CategoryViewSet,
    EventViewSet,
    OrganizationViewSet,
    PlaceViewSet,
    event_calendar_view,
    event_rdf_view,
    event_schema_view,
    status_view,
)
from .widget_views import WidgetConfigView, WidgetPreviewView
from .wikidata_views import WikidataSearchView


class PublicApiRoot(APIRootView):
    permission_classes = (AllowAny,)


class RadarRouter(DefaultRouter):
    APIRootView = PublicApiRoot


router = RadarRouter()
router.register('events', EventViewSet, basename='event')
router.register('categories', CategoryViewSet, basename='category')
router.register('audiences', AudienceViewSet, basename='audience')
router.register('places', PlaceViewSet, basename='place')
router.register('organizations', OrganizationViewSet, basename='organization')

urlpatterns = [
    path('', include('apps.notifications.urls')),
    path('exports/events.jsonld', PublicEventExportView.as_view(), name='public-event-export'),
    path('', include('apps.integrations.urls')),
    path('', include('apps.proposals.urls')),
    path('widgets/config/', WidgetConfigView.as_view(), name='widget-config'),
    path('widgets/preview/', WidgetPreviewView.as_view({'get': 'preview'}), name='widget-preview'),
    path(
        'me/organization-requests/',
        OwnOrganizationRequestsView.as_view(),
        name='own-organization-requests',
    ),
    path(
        'me/organization-requests/<uuid:pk>/',
        OwnOrganizationRequestView.as_view(),
        name='own-organization-request',
    ),
    path(
        'me/organization-requests/<uuid:pk>/submit/',
        SubmitOrganizationRequestView.as_view(),
        name='submit-organization-request',
    ),
    path('me/organizations/', OwnOrganizationsView.as_view(), name='own-organizations'),
    path(
        'organizations/<slug:slug>/members/',
        OrganizationMembersView.as_view(),
        name='organization-members',
    ),
    path(
        'organizations/<slug:slug>/members/<uuid:member_id>/',
        OrganizationMemberView.as_view(),
        name='organization-member',
    ),
    path(
        'organizations/<slug:slug>/leave/',
        LeaveOrganizationView.as_view(),
        name='leave-organization',
    ),
    path(
        'organizations/<slug:slug>/invitations/',
        OrganizationInvitationsView.as_view(),
        name='organization-invitations',
    ),
    path(
        'organizations/<slug:slug>/invitations/<uuid:invitation_id>/',
        OrganizationInvitationView.as_view(),
        name='organization-invitation',
    ),
    path(
        'organization-invitations/accept/',
        AcceptInvitationView.as_view(),
        name='accept-organization-invitation',
    ),
    path('me/preferences/', OwnPreferencesView.as_view(), name='own-preferences'),
    path('editorial/wikidata/search/', WikidataSearchView.as_view(), name='wikidata-search'),
    path('auth/capabilities/', CapabilitiesView.as_view(), name='auth-capabilities'),
    path('events/nearby/', NearbyEventsView.as_view(), name='nearby-events'),
    path('me/events/', OwnEventsView.as_view(), name='own-events'),
    path('me/events/<uuid:pk>/', OwnEventView.as_view(), name='own-event'),
    path('me/events/<uuid:pk>/submit/', SubmitOwnEventView.as_view(), name='submit-own-event'),
    path('auth/csrf/', CsrfView.as_view(), name='auth-csrf'),
    path(
        'auth/email-verification/request/',
        EmailVerificationRequestView.as_view(),
        name='email-verification-request',
    ),
    path(
        'auth/email-verification/confirm/',
        EmailVerificationConfirmView.as_view(),
        name='email-verification-confirm',
    ),
    path(
        'auth/password-reset/request/',
        PasswordResetRequestView.as_view(),
        name='password-reset-request',
    ),
    path(
        'auth/password-reset/confirm/',
        PasswordResetConfirmView.as_view(),
        name='password-reset-confirm',
    ),
    path('auth/register/', RegisterView.as_view(), name='auth-register'),
    path('auth/login/', LoginView.as_view(), name='auth-login'),
    path('auth/logout/', LogoutView.as_view(), name='auth-logout'),
    path('auth/me/', MeView.as_view(), name='auth-me'),
    path('auth/organizer/', EnableOrganizerView.as_view(), name='auth-organizer'),
    path('status/', status_view, name='status'),
    path('events/<slug:slug>/schema/', event_schema_view, name='event-schema'),
    path('events/<slug:slug>/schema.rdf', event_rdf_view, name='event-rdf'),
    path('events/<slug:slug>/calendar.ics', event_calendar_view, name='event-calendar'),
    path('', include(router.urls)),
]
