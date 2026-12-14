"""Every stamp of a year of the catalogue, for a collection that may own some.

Adding a whole year used to be one click that kept no values. The dialog asks the
condition, the location and the quantity once, and works out each stamp's paid price
from its face value, so it needs the year's stamps with the caller's copies in one
read instead of the detail of every series.
"""

from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from collections_api.api.serializers.collection_catalogue_year_serializer import (
    CollectionCatalogueYearSerializer,
)
from collections_api.models import Collection
from collections_api.services.collection_catalogue_year_service import (
    CollectionCatalogueYearService,
)
from common.api.messages import Messages
from common.api.serializers.generic_response import (
    GenericResponse,
    GenericResponseSerializer,
)
from common.core.current_user import CurrentUser
from common.core.schemas import standardized_response
from common.log.logger import Logger


class CollectionCatalogueYearView(Logger, APIView):
    """Reads a year of the catalogue, with the caller's copies where they exist."""

    serializer_class = CollectionCatalogueYearSerializer

    @extend_schema(
        operation_id="get_collection_catalogue_year",
        tags=["Collection Management"],
        summary="Read one year of the catalogue for a collection",
        description="Returns the stamps of a year of the catalogue — every one "
        "with the caller's `item` or `null` — in catalogue order, with how many "
        "the collection already holds. The catalogue is read-only: the copies are "
        "written through the bulk endpoint.",
        responses={
            status.HTTP_200_OK: standardized_response(
                CollectionCatalogueYearSerializer,
                name="CollectionCatalogueYearRetrieved",
                description="The year was retrieved with the caller's copies.",
            ),
            status.HTTP_403_FORBIDDEN: standardized_response(
                GenericResponseSerializer,
                name="CollectionCatalogueYearForbidden",
                success=False,
                description="Permission denied.",
            ),
            status.HTTP_404_NOT_FOUND: standardized_response(
                GenericResponseSerializer,
                name="CollectionCatalogueYearNotFound",
                success=False,
                description="The collection is not the caller's, or the year "
                "has no stamps.",
            ),
        },
    )
    def get(
        self, request: Request, pk: int, year: int, *args, **kwargs
    ) -> Response:
        """Return the year, its stamps and the counts.

        Args:
            request: the incoming request, with the user's JWT.
            pk: the collection's id.
            year: the emission year to read.

        Returns:
            The year, or a 404 when the collection is not the caller's or the
            year has no stamp.
        """
        self.log.debug(Messages.Get.retrieve_one("catalogue year", year))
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

        detail = CollectionCatalogueYearService().for_collection(collection, year)
        if detail is None:
            message = Messages.Get.not_found("year", year)
            self.log.warning(message)
            return Response(
                data=GenericResponseSerializer(GenericResponse(message)).data,
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(
            data=CollectionCatalogueYearSerializer(detail).data,
            status=status.HTTP_200_OK,
        )
