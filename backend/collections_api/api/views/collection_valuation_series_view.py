"""The paginated series of a collection's valuation (plan V2).

The expanded valuation card lists the series by value; this endpoint answers one
page with the complete copies, the loose copies and the paid price of each.
"""

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema

from collections_api.api.serializers.collection_valuation_series_serializer import (
    CollectionValuationSeriesPageSerializer,
)
from collections_api.models import Collection
from collections_api.services.collection_valuation_service import (
    CollectionValuationService,
)
from common.api.messages import Messages
from common.api.serializers.generic_response import (
    GenericResponse,
    GenericResponseSerializer,
)
from common.core.current_user import CurrentUser
from common.core.query import Query
from common.core.schemas import standardized_response
from common.log.logger import Logger


class CollectionValuationSeriesView(Logger, APIView):
    """Lists the series of a collection's valuation, by value, one page at a time."""

    serializer_class = CollectionValuationSeriesPageSerializer

    @extend_schema(
        operation_id="list_collection_valuation_series",
        tags=["Collection Management"],
        summary="List the series of a collection valuation",
        description="Returns one page of the series the collection holds something "
        "of, with its complete copies (the series' minimum), its physical and loose "
        "copies, and the value of all its copies compared with what was paid. The "
        "rows are ordered by value descending, nulls last.",
        parameters=[
            OpenApiParameter(
                name="page",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                description="Page number, 1-based.",
                required=False,
            ),
            OpenApiParameter(
                name="pageSize",
                type=OpenApiTypes.INT,
                location=OpenApiParameter.QUERY,
                description="Series per page (default 10). A value of 0 means all.",
                required=False,
            ),
        ],
        responses={
            status.HTTP_200_OK: standardized_response(
                CollectionValuationSeriesPageSerializer,
                name="CollectionValuationSeriesList",
                description="One page of the series and the pagination block.",
            ),
            status.HTTP_403_FORBIDDEN: standardized_response(
                GenericResponseSerializer,
                name="CollectionValuationSeriesForbidden",
                success=False,
                description="Permission denied.",
            ),
            status.HTTP_404_NOT_FOUND: standardized_response(
                GenericResponseSerializer,
                name="CollectionValuationSeriesNotFound",
                success=False,
                description="The collection is not the caller's.",
            ),
        },
    )
    def get(self, request: Request, pk: int, *args, **kwargs) -> Response:
        """Answer one page of the series valuation.

        Args:
            request: the incoming request, with the user's JWT.
            pk: the collection's id.

        Returns:
            The page, or a 404 when the collection is not the caller's.
        """
        self.log.debug(
            Messages.Get.retrieve_all(f"valuation series of collection {pk}")
        )
        user = CurrentUser(request).get()

        try:
            collection = Collection.objects.get(pk=pk, user=user)
        except Collection.DoesNotExist:
            message = Messages.Get.not_found("collection", pk)
            self.log.warning(message)
            return Response(
                data=GenericResponseSerializer(GenericResponse(message)).data,
                status=status.HTTP_404_NOT_FOUND,
            )

        page = CollectionValuationService().series_page(
            collection,
            page=Query.int_param(request.query_params.get("page"), 1),
            page_size=Query.int_param(request.query_params.get("pageSize"), 10),
        )
        return Response(
            data=CollectionValuationSeriesPageSerializer(page).data,
            status=status.HTTP_200_OK,
        )
