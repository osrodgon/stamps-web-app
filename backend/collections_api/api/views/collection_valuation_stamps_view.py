"""The paginated stamps of a collection's valuation (plan V3).

The expanded card lists the copies one by one, with the condition, the quantity and
the value of each; this endpoint answers one page of them, by value.
"""

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import OpenApiParameter, OpenApiTypes, extend_schema

from collections_api.api.serializers.collection_valuation_stamp_serializer import (
    CollectionValuationStampPageSerializer,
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


class CollectionValuationStampsView(Logger, APIView):
    """Lists the copies of a collection's valuation, by value, one page at a time."""

    serializer_class = CollectionValuationStampPageSerializer

    @extend_schema(
        operation_id="list_collection_valuation_stamps",
        tags=["Collection Management"],
        summary="List the stamps of a collection valuation",
        description="Returns one page of the copies the collection owns, with the "
        "condition, the quantity, the unit catalogue price and the value of each. "
        "A copy without a new/used condition or without its price has null unit and "
        "value and goes after the valued ones.",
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
                description="Stamps per page (default 25). A value of 0 means all.",
                required=False,
            ),
        ],
        responses={
            status.HTTP_200_OK: standardized_response(
                CollectionValuationStampPageSerializer,
                name="CollectionValuationStampList",
                description="One page of the stamps and the pagination block.",
            ),
            status.HTTP_403_FORBIDDEN: standardized_response(
                GenericResponseSerializer,
                name="CollectionValuationStampsForbidden",
                success=False,
                description="Permission denied.",
            ),
            status.HTTP_404_NOT_FOUND: standardized_response(
                GenericResponseSerializer,
                name="CollectionValuationStampsNotFound",
                success=False,
                description="The collection is not the caller's.",
            ),
        },
    )
    def get(self, request: Request, pk: int, *args, **kwargs) -> Response:
        """Answer one page of the stamp valuation.

        Args:
            request: the incoming request, with the user's JWT.
            pk: the collection's id.

        Returns:
            The page, or a 404 when the collection is not the caller's.
        """
        self.log.debug(
            Messages.Get.retrieve_all(f"valuation stamps of collection {pk}")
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

        page = CollectionValuationService().stamps_page(
            collection,
            page=Query.int_param(request.query_params.get("page"), 1),
            page_size=Query.int_param(request.query_params.get("pageSize"), 25),
        )
        return Response(
            data=CollectionValuationStampPageSerializer(page).data,
            status=status.HTTP_200_OK,
        )
