"""URLs for DataDesk, mounted at ``/datadesk/`` when the feature flag is on.

The JSON endpoints carry no trailing slash, like ``grid/issues``: they are
fetched by the page scripts, never typed by a human.
"""

from django.urls import path

from datadesk.views.activity import ActivityView, CommitRevertView
from datadesk.views.auth import (
    DataDeskLoginView,
    DataDeskLogoutView,
    DataDeskSsoLoginView,
    DataDeskSsoTicketView,
)
from datadesk.views.dashboard import DashboardView
from datadesk.views.images import StampImageView
from datadesk.views.language import set_datadesk_language
from datadesk.views.prices import PricesView
from datadesk.views.research import ResearchView
from datadesk.views.research_api import ResearchOneJsonView
from datadesk.views.transfer import TransferPageView
from datadesk.views.users import (
    UserDeleteView,
    UserEditView,
    UserNewView,
    UserPasswordView,
    UsersView,
    UserToggleView,
)
from datadesk.views.lookups import (
    LookupDeleteJsonView,
    LookupIndexView,
    LookupMergeJsonView,
    LookupNextYearsJsonView,
    LookupRenameJsonView,
    LookupRowsJsonView,
    LookupTableView,
)
from datadesk.views.workbench import WorkbenchView
from datadesk.views.workbench_api import IssueGridJsonView
from datadesk.views.workspace import IssueNewView, IssueWorkspaceView
from datadesk.views.write_api import (
    ApplyJsonView,
    BackupJsonView,
    IssueCloneJsonView,
    IssueCreateJsonView,
    IssueDeleteJsonView,
    IssueDependenciesJsonView,
    LookupCreateJsonView,
    LookupSearchJsonView,
    StampDeleteJsonView,
    StampDependenciesJsonView,
    SeriesSearchJsonView,
    TransferJsonView,
    TransferPreviewJsonView,
    TransferStampsJsonView,
)

app_name = "datadesk"

urlpatterns = [
    path("", DashboardView.as_view(), name="dashboard"),
    path("issues/", WorkbenchView.as_view(), name="issues"),
    path("issues/new/", IssueNewView.as_view(), name="issue_new"),
    path("issues/<int:pk>/", IssueWorkspaceView.as_view(), name="issue_workspace"),
    path("transfer/", TransferPageView.as_view(), name="transfer_page"),
    path("prices/", PricesView.as_view(), name="prices_start"),
    path("prices/<int:pk>/", PricesView.as_view(), name="prices"),
    path("research/", ResearchView.as_view(), name="research"),
    path("research/one", ResearchOneJsonView.as_view(), name="research_one"),
    path("stamps/<int:pk>/image", StampImageView.as_view(), name="stamp_image"),
    path(
        "stamps/<int:pk>/dependencies",
        StampDependenciesJsonView.as_view(),
        name="stamp_dependencies",
    ),
    path(
        "stamps/<int:pk>/delete",
        StampDeleteJsonView.as_view(),
        name="stamp_delete",
    ),
    path("activity/", ActivityView.as_view(), name="activity"),
    path(
        "activity/<uuid:commit_id>/revert",
        CommitRevertView.as_view(),
        name="activity_revert",
    ),
    path("users/", UsersView.as_view(), name="users"),
    path("users/new/", UserNewView.as_view(), name="user_new"),
    path("users/<int:pk>/", UserEditView.as_view(), name="user_edit"),
    path(
        "users/<int:pk>/password/",
        UserPasswordView.as_view(),
        name="user_password",
    ),
    path("users/<int:pk>/toggle/", UserToggleView.as_view(), name="user_toggle"),
    path("users/<int:pk>/delete/", UserDeleteView.as_view(), name="user_delete"),
    path("lookups/", LookupIndexView.as_view(), name="lookups"),
    path("lookups/merge", LookupMergeJsonView.as_view(), name="lookup_merge"),
    path(
        "lookups/years/next",
        LookupNextYearsJsonView.as_view(),
        name="lookup_next_years",
    ),
    path("lookups/<str:key>/", LookupTableView.as_view(), name="lookups_table"),
    path("lookups/<str:key>/rows", LookupRowsJsonView.as_view(), name="lookup_rows"),
    path(
        "lookups/<str:key>/rename",
        LookupRenameJsonView.as_view(),
        name="lookup_rename",
    ),
    path(
        "lookups/<str:key>/delete",
        LookupDeleteJsonView.as_view(),
        name="lookup_delete",
    ),
    path("grid/issues", IssueGridJsonView.as_view(), name="issue_grid"),
    path("series/search", SeriesSearchJsonView.as_view(), name="series_search"),
    path(
        "transfer/stamps",
        TransferStampsJsonView.as_view(),
        name="transfer_stamps",
    ),
    path(
        "transfer/preview",
        TransferPreviewJsonView.as_view(),
        name="transfer_preview",
    ),
    path("transfer", TransferJsonView.as_view(), name="transfer_apply"),
    path("issues/create", IssueCreateJsonView.as_view(), name="issue_create"),
    path("issues/<int:pk>/clone", IssueCloneJsonView.as_view(), name="issue_clone"),
    path(
        "issues/<int:pk>/dependencies",
        IssueDependenciesJsonView.as_view(),
        name="issue_dependencies",
    ),
    path("issues/<int:pk>/delete", IssueDeleteJsonView.as_view(), name="issue_delete"),
    path("apply", ApplyJsonView.as_view(), name="apply"),
    path("backup", BackupJsonView.as_view(), name="backup"),
    path(
        "lookups/<str:key>/create",
        LookupCreateJsonView.as_view(),
        name="lookup_create",
    ),
    path(
        "lookups/<str:key>/search",
        LookupSearchJsonView.as_view(),
        name="lookup_search",
    ),
    path("login/", DataDeskLoginView.as_view(), name="login"),
    path("logout/", DataDeskLogoutView.as_view(), name="logout"),
    path(
        "sso/ticket",
        DataDeskSsoTicketView.as_view(),
        name="sso_ticket",
    ),
    path(
        "sso/<str:ticket>/",
        DataDeskSsoLoginView.as_view(),
        name="sso_login",
    ),
    path("language/", set_datadesk_language, name="language"),
]
