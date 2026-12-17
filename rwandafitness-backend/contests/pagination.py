from rest_framework.pagination import PageNumberPagination


# =========================================================
# MY PARTICIPATIONS PAGINATION
# =========================================================

class MyParticipationPagination(PageNumberPagination):
    """
    Pagination for the authenticated user's contest history.

    A fixed page size keeps responses predictable and limits
    the number of participation records serialized per request.
    """

    page_size = 12
    page_query_param = "page"
    page_size_query_param = None


# =========================================================
# OFFICIAL WINNERS PAGINATION
# =========================================================

class OfficialWinnersPagination(PageNumberPagination):
    """
    Pagination for publicly published contest winners.

    Each page contains completed contests with their
    officially published winners.
    """

    page_size = 12
    page_query_param = "page"
    page_size_query_param = None