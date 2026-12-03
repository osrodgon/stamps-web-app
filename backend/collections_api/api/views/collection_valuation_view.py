"""The catalogue value of a collection, condition-aware (plan V1).

The band of the collection needs a value that is not the old MNH-only sum: this
endpoint answers it with the copies that can be valued, what was paid, and how many
copies are outside the value because their condition or their price is missing.
"""

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from collections_api.api.serializers.collection_valuation_summary_serializer import (
    CollectionValuationSummarySerializer,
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
from common.core.schemas import standardized_response
from common.log.logger import Logger


class CollectionValuationView(Logger, APIView):
    """Returns the summary of what the caller's collection is worth."""

    serializer_class = CollectionValuationSummarySerializer

    @extend_schema(
        operation_id="get_collection_valuation",
        tags=["Collection Management"],
        summary="Value a collection",
        description="Values the copies of a collection with the catalogue price of "
        "their condition (new → MNH, used → used), multiplied by the quantity, and "
        "compares it with what was paid. Copies without a new/used condition or "
        "without a price are counted, not treated as zero. A collection of another "
        "user answers 404.",
        responses={
            status.HTTP_200_OK: standardized_response(
                CollectionValuationSummarySerializer,
                name="CollectionValuation",
                description="The collection's value, paid, difference and coverage.",
            ),
            status.HTTP_403_FORBIDDEN: standardized_response(
                GenericResponseSerializer,
                name="CollectionValuationForbidden",
                success=False,
                description="Permission denied.",
            ),
            status.HTTP_404_NOT_FOUND: standardized_response(
                GenericResponseSerializer,
                name="CollectionValuationNotFound",
                success=False,
                description="The collection is not the caller's.",
            ),
        },
    )
    def get(self, request: Request, pk: int, *args, **kwargs) -> Response:
        """Answer the summary of the collection with that id.

        Args:
            request: the incoming request, with the user's JWT.
            pk: the collection's id.

        Returns:
            The summary, or a 404 when the collection is not the caller's.
        """
        self.log.debug(Messages.Get.retrieve_one("collection valuation", pk))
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

        summary = CollectionValuationService().summary(collection)
        self.log.debug(Messages.Get.retrieved_one("collection valuation", pk))
        return Response(
            data=CollectionValuationSummarySerializer(summary).data,
            status=status.HTTP_200_OK,
        )
