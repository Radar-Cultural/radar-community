from django.urls import path

from .views import (
    BookmarksView,
    BookmarkView,
    NotificationsView,
    SettingsView,
    SubscriptionsView,
    SubscriptionView,
    TestPushView,
)

urlpatterns = [
    path('me/bookmarks/', BookmarksView.as_view()),
    path('me/bookmarks/<uuid:event_id>/', BookmarkView.as_view()),
    path('me/notifications/settings/', SettingsView.as_view()),
    path('me/notifications/subscriptions/', SubscriptionsView.as_view()),
    path('me/notifications/subscriptions/<uuid:subscription_id>/', SubscriptionView.as_view()),
    path('me/notifications/test/', TestPushView.as_view()),
    path('me/notifications/', NotificationsView.as_view()),
]
