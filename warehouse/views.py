
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import (
    BasePermission,
    IsAuthenticated,
)
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import User

from .models import (
    Location,
    Pallet,
    Shuttle,
)

from .serializers import (
    LocationSerializer,
    PalletListSerializer,
    PalletDetailSerializer,
    ShuttleSerializer,
    LoadPalletRequestSerializer,
    UnloadPalletRequestSerializer,
)

from .services import (
    load_pallet,
    unload_pallet,
    WarehouseOperationError,
)

from accounts.permissions import IsAuditorOrAdmin
from .models import OccupancySnapshot
from .serializers import OccupancySnapshotSerializer


# --------------------------------------------------
# Custom permission for warehouse stock operations
# --------------------------------------------------

class IsStockOperator(BasePermission):

    message = "Only admins and technicians can perform stock operations."

    def has_permission(self, request, view):

        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role in (
                User.Role.ADMIN,
                User.Role.TECHNICIAN,
            )
        )


# --------------------------------------------------
# Response helper
# --------------------------------------------------

def build_pallet_response(pallet):

    return {
        "id": pallet.id,
        "pallet_number": pallet.pallet_number,
        "barcode": pallet.barcode,
        "product_name": pallet.product_name,
        "quantity": pallet.quantity,
        "status": pallet.status,
        "current_location": (
            pallet.current_location.code
            if pallet.current_location_id
            else None
        ),
        "loaded_at": (
            pallet.loaded_at.isoformat()
            if pallet.loaded_at
            else None
        ),
        "unloaded_at": (
            pallet.unloaded_at.isoformat()
            if pallet.unloaded_at
            else None
        ),
    }


# --------------------------------------------------
# Warehouse map
# --------------------------------------------------

class WarehouseMapView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        locations = (
            Location.objects
            .select_related("current_pallet")
            .all()
        )

        capacity = Location.objects.filter(
            kind=Location.Kind.STORAGE,
        ).count()

        occupied_count = Location.objects.filter(
            kind=Location.Kind.STORAGE,
            current_pallet__isnull=False,
        ).count()

        free_count = capacity - occupied_count

        occupancy_percentage = (
            round((occupied_count / capacity) * 100, 2)
            if capacity
            else 0
        )

        data = {
            "capacity": capacity,
            "occupied_count": occupied_count,
            "free_count": free_count,
            "occupancy_percentage": occupancy_percentage,
            "locations": LocationSerializer(
                locations,
                many=True,
            ).data,
            "generated_at": timezone.now(),
        }

        return Response(data)


# --------------------------------------------------
# Location details
# --------------------------------------------------

class LocationDetailView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, code):

        location = get_object_or_404(
            Location.objects.select_related("current_pallet"),
            code=code.strip().upper(),
        )

        serializer = LocationSerializer(location)

        return Response(serializer.data)


# --------------------------------------------------
# Pallet list
# --------------------------------------------------

class PalletListView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        pallets = (
            Pallet.objects
            .select_related("current_location")
            .all()
        )

        status_filter = request.query_params.get("status")

        if status_filter:

            status_filter = status_filter.strip().upper()

            valid_statuses = {
                value
                for value, label in Pallet.Status.choices
            }

            if status_filter not in valid_statuses:

                raise ValidationError({
                    "status": (
                        "Invalid status. "
                        "Allowed values: IN_STOCK, UNLOADED."
                    )
                })

            pallets = pallets.filter(
                status=status_filter
            )

        serializer = PalletListSerializer(
            pallets,
            many=True,
        )

        return Response(serializer.data)


# --------------------------------------------------
# Pallet details with movement history
# --------------------------------------------------

class PalletDetailView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, pk):

        pallet = get_object_or_404(
            Pallet.objects
            .select_related("current_location")
            .prefetch_related(
                "movements__from_location",
                "movements__to_location",
                "movements__actor",
            ),
            pk=pk,
        )

        serializer = PalletDetailSerializer(pallet)

        return Response(serializer.data)


# --------------------------------------------------
# Shuttle status
# --------------------------------------------------

class ShuttleStatusView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request):

        shuttle = get_object_or_404(
            Shuttle,
            identifier="SHUTTLE-001",
        )

        serializer = ShuttleSerializer(shuttle)

        return Response(serializer.data)


# --------------------------------------------------
# Load pallet
# --------------------------------------------------

class LoadPalletView(APIView):

    permission_classes = [
        IsAuthenticated,
        IsStockOperator,
    ]

    def post(self, request):

        serializer = LoadPalletRequestSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:

            pallet = load_pallet(
                pallet_number=serializer.validated_data["pallet_number"],
                barcode=serializer.validated_data["barcode"],
                product_name=serializer.validated_data["product_name"],
                quantity=serializer.validated_data["quantity"],
                destination=serializer.validated_data["destination"],
                actor=request.user,
            )

        except WarehouseOperationError as exc:
            return Response(
                {
                    "detail": exc.detail,
                    "code": exc.code
                },
                status=exc.status_code
            )

        return Response(
            {
                "message": "Pallet loaded successfully.",
                "pallet": build_pallet_response(pallet),
            },
            status=status.HTTP_201_CREATED,
        )


# --------------------------------------------------
# Unload pallet
# --------------------------------------------------

class UnloadPalletView(APIView):

    permission_classes = [
        IsAuthenticated,
        IsStockOperator,
    ]

    def post(self, request):

        serializer = UnloadPalletRequestSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:

            pallet = unload_pallet(
                location_code=serializer.validated_data["location_code"],
                actor=request.user,
            )

        except WarehouseOperationError as exc:
            return Response(
                {
                    "detail": exc.detail,
                    "code": exc.code,
                },
                status=exc.status_code
            )

        return Response(
            {
                "message": "Pallet unloaded successfully.",
                "pallet": build_pallet_response(pallet),
            },
            status=status.HTTP_200_OK,
        )

class OccupancyHistoryView(APIView):
    permission_classes = [IsAuditorOrAdmin]

    def get(self, request):
        snapshots = OccupancySnapshot.objects.order_by("snapshot_date")

        serializer = OccupancySnapshotSerializer(
            snapshots,
            many=True,
        )

        return Response(serializer.data)