from rest_framework import status

from apps.common.exceptions import APIError


class PaymentNotConfigured(APIError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "PAYMENT_NOT_CONFIGURED"
    default_detail = "Online payments are not configured on this environment."


class PaymentGatewayError(APIError):
    status_code = status.HTTP_502_BAD_GATEWAY
    code = "GATEWAY_ERROR"
    default_detail = "The payment gateway could not be reached. Please try again."


class PaymentFailed(APIError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "PAYMENT_FAILED"
    default_detail = "The payment was not completed."
