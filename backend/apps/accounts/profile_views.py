from django.db import transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.permissions import IsCustomer

from .models import Address, CustomerProfile
from .serializers import AddressSerializer, CustomerProfileSerializer


class CustomerProfileView(APIView):
    permission_classes = [IsCustomer]

    def _profile(self, request):
        profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
        return profile

    def get(self, request):
        return Response(
            {
                "success": True,
                "message": "OK",
                "data": CustomerProfileSerializer(self._profile(request)).data,
            }
        )

    def patch(self, request):
        serializer = CustomerProfileSerializer(
            self._profile(request), data=request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {
                "success": True,
                "message": "Profile updated successfully.",
                "data": serializer.data,
            }
        )


class AddressViewSet(viewsets.ModelViewSet):
    permission_classes = [IsCustomer]
    serializer_class = AddressSerializer

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        with transaction.atomic():
            is_default = serializer.validated_data.get("is_default", False) or not (
                Address.objects.filter(user=self.request.user).exists()
            )
            if is_default:
                Address.objects.filter(user=self.request.user).update(
                    is_default=False
                )
            serializer.save(user=self.request.user, is_default=is_default)

    def perform_update(self, serializer):
        with transaction.atomic():
            if serializer.validated_data.get("is_default"):
                Address.objects.filter(user=self.request.user).exclude(
                    pk=self.get_object().pk
                ).update(is_default=False)
            serializer.save()

    @action(detail=True, methods=["post"], url_path="set-default")
    def set_default(self, request, pk=None):
        address = self.get_object()
        with transaction.atomic():
            Address.objects.filter(user=request.user).update(is_default=False)
            address.is_default = True
            address.save(update_fields=["is_default", "updated_at"])
            CustomerProfile.objects.filter(user=request.user).update(
                default_address=address
            )
        return Response(
            {
                "success": True,
                "message": "Default address updated.",
                "data": AddressSerializer(address).data,
            }
        )
