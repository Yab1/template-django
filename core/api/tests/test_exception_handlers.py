from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import exceptions

from core.api.exception_handlers import (
    _format_validation_message,
    drf_default_with_modifications_exception_handler,
)


class TestFormatValidationMessage:
    def test_field_error_with_field_name_in_message(self):
        errors = {"registration_number": ["Registration number already registered."]}
        assert _format_validation_message(errors) == "Registration number already registered."

    def test_field_error_without_field_name_in_message(self):
        errors = {"expires_at": ["Must be after start date."]}
        assert _format_validation_message(errors) == "Expires at: Must be after start date."

    def test_non_field_errors_takes_priority(self):
        errors = {
            "expires_at": ["Must be after start date."],
            "non_field_errors": ["Policy cannot be renewed in this state."],
        }
        assert _format_validation_message(errors) == "Policy cannot be renewed in this state."

    def test_all_key_takes_priority(self):
        errors = {
            "phone": ["Invalid format."],
            "__all__": ["Total allocation must equal 100%."],
        }
        assert _format_validation_message(errors) == "Total allocation must equal 100%."

    def test_nested_serializer_errors(self):
        errors = {
            "applicant": {
                "first_name": ["This field is required."],
            },
        }
        assert _format_validation_message(errors) == "Applicant: First name: This field is required."

    def test_list_errors(self):
        errors = ["Invalid JSON payload."]
        assert _format_validation_message(errors) == "Invalid JSON payload."

    def test_empty_fallback(self):
        assert _format_validation_message({}) == "One or more fields are invalid."


class TestDrfDefaultWithModificationsExceptionHandler:
    def test_drf_validation_error_envelope(self):
        exc = exceptions.ValidationError({"chassis_number": ["Chassis number is required."]})
        ctx = {}
        response = drf_default_with_modifications_exception_handler(exc, ctx)

        assert response is not None
        assert response.status_code == 400
        assert response.data["status"] == "error"
        assert response.data["message"] == "Chassis number is required."
        assert response.data["result"]["detail"] == "Chassis number is required."
        assert response.data["result"]["errors"]["chassis_number"] == ["Chassis number is required."]

    def test_django_validation_error_envelope(self):
        exc = DjangoValidationError({"national_id": "Must be exactly 16 digits."})
        ctx = {}
        response = drf_default_with_modifications_exception_handler(exc, ctx)

        assert response is not None
        assert response.status_code == 400
        assert response.data["status"] == "error"
        assert response.data["message"] == "National id: Must be exactly 16 digits."
        assert response.data["result"]["detail"] == "National id: Must be exactly 16 digits."
