"""The years of a collection, with how many of their series it holds.

The series screen shows the years the collection touches and marks the ones that
are still missing series, so the collector knows at a glance whether a year is
complete without reading the catalogue. The year is complete **for the
collection**: every series of that year has at least one copy in it.
"""

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from collections_api.api.serializers.collection_years_serializer import (
    CollectionYearsSerializer,
)
from collections_api.models import Collection
from collections_api.services.collection_years_service import (
    CollectionYearsService,
)
from common.api.messages import Messages
from common.api.serializers.generic_response import (
    GenericResponse,
    GenericResponseSerializer,
)
from common.core.current_user import CurrentUser
from common.core.schemas import standardized_response
from common.log.logger import Logger


class CollectionYearsView(Logger, APIView):
    """Lists the years a collection touches, with the series of each it holds."""

    serializer_class = CollectionYearsSerializer

    @extend_schema(
        operation_id="list_collection_years",
        tags=["Collection Management"],
        summary="List the years of one collection",
        description="Returns the years the collection touches, oldest first, "
        "with how many series the year's catalogue has and how many of them the "
        "collection holds at least one copy of. `series - owned` is how many "
        "series of the year the collection is missing.",
        responses={
            status.HTTP_200_OK: standardized_response(
                CollectionYearsSerializer,
                name="CollectionYearsRetrieved",
                description="The years were retrieved.",
            ),
            status.HTTP_403_FORBIDDEN: standardized_response(
                GenericResponseSerializer,
                name="CollectionYearsForbidden",
                success=False,
                description="Permission denied.",
            ),
            status.HTTP_404_NOT_FOUND: standardized_response(
                GenericResponseSerializer,
                name="CollectionYearsNotFound",
                success=False,
                description="The collection does not exist or is not the caller's.",
            ),
        },
    )
    def get(self, request: Request, pk: int, *args, **kwargs) -> Response:
        """Return the years of the collection.

        Args:
            request: the incoming request, with the user's JWT.
            pk: the collection's id.

        Returns:
            `{"years": [...]}`, or a 404 when the collection is not the caller's.
        """
        self.log.debug(f"Retrieving the years of collection {pk}.")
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

        rows = CollectionYearsService().for_collection(collection)
        return Response(
            data=CollectionYearsSerializer({"years": rows}).data,
            status=status.HTTP_200_OK,
        )
