from rest_framework import serializers

from common.api.messages import Messages
from common.api.serializers.generic_serializer import GenericSerializer


class SeriesExtractionRequestSerializer(GenericSerializer, serializers.Serializer):
    """
    Serializer for AI series extraction request data.

    This serializer handles validation and deserialization of incoming
    data for AI-powered stamp series extraction requests.
    """
    name = serializers.CharField(
        max_length=200,
        required=False,
        allow_blank=True,
        help_text="Name of the stamp series to research or the motive of one of the stamps in the serie.",
    )
    code = serializers.CharField(
        max_length=32,
        required=False,
        allow_blank=True,
        help_text="Fesofi code of one of its stamps. It identifies the series by itself.",
    )
    date = serializers.CharField(
        required=False,
        allow_blank=True,
        help_text="Publication date of the stamp series. Any date format is accepted.",
    )

    class Meta:
        fields = [
            'name',
            'code',
            'date'
        ]

    def validate(self, data):
        """One of `name` or `code`, and never both.

        Two ways of naming a series at once is an ambiguous request, and picking
        one silently is how the wrong series gets written.
        """
        data = super().validate(data)
        name = (data.get("name") or "").strip()
        code = (data.get("code") or "").strip()
        if name and code:
            raise serializers.ValidationError(
                {"code": "Send a name or a code, not both."}
            )
        if not name and not code:
            raise serializers.ValidationError(
                {
                    "name": serializers.ErrorDetail(
                        Messages.field_required(), code="required"
                    )
                }
            )
        return data
