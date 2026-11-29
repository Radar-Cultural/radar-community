from django.urls import path

from . import views

urlpatterns = [
    path('proposals/', views.PublicProposalsView.as_view(), name='proposal-list'),
    path('proposals/<uuid:pk>/', views.PublicProposalView.as_view(), name='proposal-detail'),
    path('me/proposals/', views.OwnProposalsView.as_view(), name='own-proposal-list'),
    path('me/proposals/<uuid:pk>/', views.OwnProposalView.as_view(), name='own-proposal-detail'),
    path(
        'me/proposals/<uuid:pk>/submit/', views.SubmitProposalView.as_view(), name='submit-proposal'
    ),
    path(
        'me/proposals/<uuid:pk>/withdraw/',
        views.WithdrawProposalView.as_view(),
        name='withdraw-proposal',
    ),
    path(
        'editorial/proposals/',
        views.EditorialProposalsView.as_view(),
        name='editorial-proposal-list',
    ),
    path(
        'editorial/proposals/<uuid:pk>/',
        views.EditorialProposalView.as_view(),
        name='editorial-proposal-detail',
    ),
    path(
        'editorial/proposals/<uuid:pk>/decision/',
        views.ModerateProposalView.as_view(),
        name='moderate-proposal',
    ),
]
