from django.urls import path

from collections_api.api.views.collection_catalogue_issue_detail_view import (
    CollectionCatalogueIssueDetailView,
)
from collections_api.api.views.collection_catalogue_issues_view import (
    CollectionCatalogueIssuesView,
)
from collections_api.api.views.collection_catalogue_year_view import (
    CollectionCatalogueYearView,
)
from collections_api.api.views.collection_issue_detail_view import (
    CollectionIssueDetailView,
)
from collections_api.api.views.collection_issue_items_view import (
    CollectionIssueItemsView,
)
from collections_api.api.views.collection_issues_view import CollectionIssuesView
from collections_api.api.views.collection_items_bulk_view import (
    CollectionItemsBulkView,
)
from collections_api.api.views.collection_valuation_series_view import (
    CollectionValuationSeriesView,
)
from collections_api.api.views.collection_valuation_stamps_view import (
    CollectionValuationStampsView,
)
from collections_api.api.views.collection_valuation_view import (
    CollectionValuationView,
)
from collections_api.api.views.collection_years_view import (
    CollectionYearsView,
)
from collections_api.api.views.collections_by_id_view import CollectionsByIdView
from collections_api.api.views.collections_view import CollectionsView

base_url = ""

urlpatterns = [
    path(base_url, CollectionsView.as_view(), name="collections"),
    path(base_url + '<int:pk>', CollectionsByIdView.as_view(), name="collection_by_id"),
    path(
        base_url + '<int:pk>/issues/',
        CollectionIssuesView.as_view(),
        name="collection_issues",
    ),
    path(
        base_url + '<int:pk>/issues/<int:issue_pk>/',
        CollectionIssueDetailView.as_view(),
        name="collection_issue_detail",
    ),
    path(
        base_url + '<int:pk>/catalogue/issues/',
        CollectionCatalogueIssuesView.as_view(),
        name="collection_catalogue",
    ),
    path(
        base_url + '<int:pk>/catalogue/issues/<int:issue_pk>/',
        CollectionCatalogueIssueDetailView.as_view(),
        name="collection_catalogue_issue_detail",
    ),
    path(
        base_url + '<int:pk>/catalogue/years/<int:year>/',
        CollectionCatalogueYearView.as_view(),
        name="collection_catalogue_year",
    ),
    path(
        base_url + '<int:pk>/years/',
        CollectionYearsView.as_view(),
        name="collection_years",
    ),
    path(
        base_url + '<int:pk>/items/',
        CollectionIssueItemsView.as_view(),
        name="collection_item_add",
    ),
    path(
        base_url + '<int:pk>/items/bulk/',
        CollectionItemsBulkView.as_view(),
        name="collection_items_bulk_add",
    ),
    path(
        base_url + '<int:pk>/valuation/',
        CollectionValuationView.as_view(),
        name="collection_valuation",
    ),
    path(
        base_url + '<int:pk>/valuation/series/',
        CollectionValuationSeriesView.as_view(),
        name="collection_valuation_series",
    ),
    path(
        base_url + '<int:pk>/valuation/stamps/',
        CollectionValuationStampsView.as_view(),
        name="collection_valuation_stamps",
    ),
]