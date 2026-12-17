from django.urls import path

from .views import (
    ContestListView,
    CurrentContestListView,
    ContestDetailView,
    ContestSubmitView,
    MyParticipationListView,
    MyParticipationStatusView,
    ContestWinnersView,
    OfficialWinnersListView,
    ContestEventCreateView,
    ContestStatisticsView,
)


app_name = "contests"


urlpatterns = [

    # -----------------------------------------------------
    # PUBLIC CONTESTS
    # -----------------------------------------------------

    path(
        "",
        ContestListView.as_view(),
        name="contest-list",
    ),

    path(
        "current/",
        CurrentContestListView.as_view(),
        name="contest-current",
    ),

    # -----------------------------------------------------
    # OFFICIAL WINNERS
    # -----------------------------------------------------

    path(
        "winners/",
        OfficialWinnersListView.as_view(),
        name="official-winners-list",
    ),

    # -----------------------------------------------------
    # MY PARTICIPATIONS
    # -----------------------------------------------------

    path(
        "my-participations/",
        MyParticipationListView.as_view(),
        name="my-participation-list",
    ),

    path(
        "<slug:slug>/my-participation/",
        MyParticipationStatusView.as_view(),
        name="my-participation-status",
    ),

    # -----------------------------------------------------
    # CONTEST SUBMISSION
    # -----------------------------------------------------

    path(
        "<slug:slug>/submit/",
        ContestSubmitView.as_view(),
        name="contest-submit",
    ),

    # -----------------------------------------------------
    # PUBLIC CONTEST WINNERS
    # -----------------------------------------------------

    path(
        "<slug:slug>/winners/",
        ContestWinnersView.as_view(),
        name="contest-winners",
    ),

    # -----------------------------------------------------
    # CONTEST MARKETING EVENTS
    # -----------------------------------------------------

    path(
        "<slug:slug>/events/",
        ContestEventCreateView.as_view(),
        name="contest-events",
    ),

    # -----------------------------------------------------
    # ADMINISTRATIVE CONTEST STATISTICS
    # -----------------------------------------------------

    path(
        "<slug:slug>/statistics/",
        ContestStatisticsView.as_view(),
        name="contest-statistics",
    ),

    # -----------------------------------------------------
    # PUBLIC CONTEST DETAIL
    # -----------------------------------------------------

    path(
        "<slug:slug>/",
        ContestDetailView.as_view(),
        name="contest-detail",
    ),

]