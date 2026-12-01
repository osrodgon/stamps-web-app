"""The endpoint that researches a series.

The pipeline itself lives in `ai_api.services.research` so the screen that
maintains the catalogue can call it too; this view does what only a view can:
validate the payload, call the service, map its errors to status codes and answer.
"""

from rest_framework.views import APIView
from rest_framework.request import Request
from rest_framework.response import Response
from typing import Any
from urllib.parse import urlparse

from rest_framework import status
from drf_spectacular.utils import extend_schema

from common.api.messages import Messages
from common.api.serializers.generic_response import GenericResponseSerializer, GenericResponse
from common.log.logger import Logger
from common.core.schemas import standardized_response
from ai_api.services.research import ResearchContractError, SeriesResearch
from ai_api.sources.errors import (
    SourceConfigurationError,
    SourceNotAllowed,
    SourceNotFound,
    SourceUnavailable,
)
from ai_api.api.serializers.series_extraction_request_serializer import SeriesExtractionRequestSerializer
from ai_api.api.serializers.series_extraction_response_serializer import SeriesExtractionResponseSerializer


class SeriesExtractionView(Logger, APIView):
    """
    API view for AI-powered series extraction.

    This view handles POST requests to extract information for series with the LLM provider.
    It validates input data, calls the AI service, and returns structured research results.
    """
    serializer_class = SeriesExtractionResponseSerializer
    
    @extend_schema(
        operation_id="series_extraction_post",
        tags=['AI Services'],
        summary="Research a series from its name and date",
        description="Identifies the series in the Fesofi catalogue, reads its facts from "
                    "the catalogue API, prices its stamps with a shop and an allowed-site "
                    "search, and has the LLM write the text from those facts. Prices travel "
                    "with the page that supports them; a value nobody can back is null and "
                    "reported in `gaps`. `partial` is true when the request ran out of budget.",
        request=SeriesExtractionRequestSerializer,
        responses={
            status.HTTP_200_OK: standardized_response(
                SeriesExtractionResponseSerializer, 
                name="SeriesExtractionCompleted",
                description="Series extraction completed successfully.",
                ),
            status.HTTP_400_BAD_REQUEST: standardized_response(
                GenericResponseSerializer,
                name="SeriesExtractionInvalidPayload",
                success=False,
                description="Invalid request payload (e.g., missing required fields)."
                ),
            status.HTTP_401_UNAUTHORIZED: standardized_response(
                GenericResponseSerializer,
                name="SeriesExtractionUnauthorized",
                success=False,
                description="Authentication required."
            ),
            status.HTTP_403_FORBIDDEN: standardized_response(
                GenericResponseSerializer,
                name="SeriesExtractionPermissionDenied",
                success=False,
                description="Permission denied."
            ),
            status.HTTP_404_NOT_FOUND: standardized_response(
                GenericResponseSerializer,
                name="SeriesExtractionNotFound",
                success=False,
                description="Series not found."
            ),
            status.HTTP_422_UNPROCESSABLE_ENTITY: standardized_response(
                GenericResponseSerializer,
                name="SeriesExtractionValidationError",
                success=False,
                description="AI returned invalid or unparseable data."
            ),
            status.HTTP_500_INTERNAL_SERVER_ERROR: standardized_response(
                GenericResponseSerializer,
                name="SeriesExtractionServiceError",
                success=False,
                description="AI service unavailable or internal error."
            )
        }
    )
    def post(self, request: Request, *args, **kwargs) -> Response:
        """
        Handles POST requests to perform AI series extraction.

        Args:
            request: The incoming HTTP request containing series extraction parameters.
            *args: Variable length argument list.
            **kwargs: Arbitrary keyword arguments.

        Returns:
            A Response object with extraction results and appropriate HTTP status.
        """
        self.log.debug(Messages.Post.create_one("research request", request.data))

        payload = SeriesExtractionRequestSerializer(data=request.data)

        if not payload.is_valid():
            self.log.warning(Messages.Post.validation_failed("research request", payload.errors))
            return Response(
                data=GenericResponseSerializer(GenericResponse(payload.errors)).data,
                status=status.HTTP_400_BAD_REQUEST
            )

        name = payload.validated_data.get("name") or ""
        date = payload.validated_data.get("date") or ""
        code = payload.validated_data.get("code") or ""

        try:
            answer: dict[str, Any] = SeriesResearch().research(name, date, code)
        except SourceConfigurationError as error:
            # A missing URL or key is a deployment problem: it is not "not found".
            self.log.error(f"AI series extraction is not configured: {error}")
            return Response(
                data=GenericResponseSerializer(GenericResponse({
                    "error": Messages.AI.error(),
                    "message": str(error)
                })).data,
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        except SourceNotAllowed as error:
            self.log.error(f"AI series extraction refused a host: {error}")
            return Response(
                data=GenericResponseSerializer(GenericResponse({
                    "error": Messages.AI.validation_error(),
                    "message": str(error)
                })).data,
                status=status.HTTP_400_BAD_REQUEST
            )
        except SourceNotFound as error:
            self.log.warning(f"AI series extraction found nothing: {error}")
            return Response(
                data=GenericResponseSerializer(GenericResponse({
                    "error": None,
                    "message": str(error) or Messages.AI.error()
                })).data,
                status=status.HTTP_404_NOT_FOUND
            )
        except SourceUnavailable as error:
            self.log.error(f"AI series extraction source unavailable: {error}")
            return Response(
                data=GenericResponseSerializer(GenericResponse({
                    "error": Messages.AI.unavailable(),
                    "message": str(error)
                })).data,
                status=status.HTTP_502_BAD_GATEWAY
            )
        except ResearchContractError as error:
            # The model wrote something the contract cannot hold: the field errors
            # are what the caller needs to see, not a generic 500.
            self.log.error(f"AI response validation failed: {error.errors}")
            return Response(
                data=GenericResponseSerializer(GenericResponse({
                    "error": error.errors,
                    "message": Messages.AI.response_format_error()
                })).data,
                status=status.HTTP_422_UNPROCESSABLE_ENTITY
            )
        except ValueError as error:
            self.log.error(f"AI series extraction validation error: {error}")
            return Response(
                data=GenericResponseSerializer(GenericResponse({
                    "error": Messages.AI.validation_error(),
                    "message": str(error)
                })).data,
                status=status.HTTP_422_UNPROCESSABLE_ENTITY
            )
        except Exception as error:
            self.log.error(f"AI series extraction failed for series: {name}: {error}")
            return Response(
                data=GenericResponseSerializer(GenericResponse({
                    "error": Messages.AI.error(),
                    "message": Messages.AI.unavailable()
                })).data,
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        self.log.debug(
            f"AI series extraction completed successfully for series: {name}"
        )
        return Response(data=answer, status=status.HTTP_200_OK)
