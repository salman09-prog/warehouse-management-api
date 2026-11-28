
from django.db import IntegrityError, OperationalError, connection, transaction
from django.utils import timezone

from .models import (
    Location,
    OccupancySnapshot,
    Pallet,
    StockMovement,
)


class WarehouseOperationError(Exception):
    """
    Exception for expected warehouse business-rule failures.
    """

    def __init__(
        self,
        detail,
        code,
        status_code=400,
    ):
        self.detail = detail
        self.code = code
        self.status_code = status_code

        super().__init__(detail)


def _update_occupancy_snapshot():
    """
    Recalculate today's live warehouse occupancy.

    Capacity is fixed at 24 storage locations.
    The transfer location A1 is not included.
    """

    today = timezone.localdate()

    occupied_count = Pallet.objects.filter(
        status=Pallet.Status.IN_STOCK,
        current_location__kind=Location.Kind.STORAGE,
    ).count()

    free_count = 24 - occupied_count

    OccupancySnapshot.objects.update_or_create(
        snapshot_date=today,
        defaults={
            "occupied_count": occupied_count,
            "free_count": free_count,
            "source": OccupancySnapshot.Source.LIVE,
        },
    )


def load_pallet(
    *,
    pallet_number,
    barcode,
    product_name,
    quantity,
    destination,
    actor,
):
    """
    Create a pallet and load it into a storage location.

    A1 is the transfer point.
    Storage locations are B1 through E5, excluding A1.
    """

    try:
        with transaction.atomic():

            # Lock the destination location while processing the load.
            try:
                destination_location = (
                    Location.objects
                    .select_for_update()
                    .get(
                        code=destination,
                        kind=Location.Kind.STORAGE,
                    )
                )

            except Location.DoesNotExist:
                raise WarehouseOperationError(
                    detail="Destination must be a valid storage location.",
                    code="INVALID_DESTINATION",
                    status_code=400,
                )

            # A location can contain only one current pallet.
            if Pallet.objects.filter(
                current_location=destination_location,
            ).exists():
                raise WarehouseOperationError(
                    detail=(
                        f"Location {destination} is already occupied."
                    ),
                    code="LOCATION_OCCUPIED",
                    status_code=409,
                )

            # Reject duplicate pallet numbers.
            if Pallet.objects.filter(
                pallet_number=pallet_number,
            ).exists():
                raise WarehouseOperationError(
                    detail="Pallet number already exists.",
                    code="DUPLICATE_PALLET_NUMBER",
                    status_code=409,
                )

            # Reject duplicate barcodes.
            if Pallet.objects.filter(
                barcode=barcode,
            ).exists():
                raise WarehouseOperationError(
                    detail="Barcode already exists.",
                    code="DUPLICATE_BARCODE",
                    status_code=409,
                )

            # Create the pallet directly at its destination.
            pallet = Pallet.objects.create(
                pallet_number=pallet_number,
                barcode=barcode,
                product_name=product_name,
                quantity=quantity,
                status=Pallet.Status.IN_STOCK,
                current_location=destination_location,
                is_demo=False,
            )

            # Record the corresponding stock movement.
            transfer_location = Location.objects.get(
                code="A1",
                kind=Location.Kind.TRANSFER,
            )

            StockMovement.objects.create(
                pallet=pallet,
                from_location=transfer_location,
                to_location=destination_location,
                movement_type=StockMovement.MovementType.LOAD,
                actor=actor,
            )

            # Refresh today's occupancy snapshot.
            _update_occupancy_snapshot()

            return pallet

    except WarehouseOperationError:
        raise

    except IntegrityError as exc:
        raise WarehouseOperationError(
            detail=(
                "The operation conflicts with existing warehouse data. "
                "Refresh and retry."
            ),
            code="WAREHOUSE_CONFLICT",
            status_code=409,
        ) from exc

    except OperationalError as exc:
        if (
            connection.vendor == "sqlite"
            and "locked" in str(exc).lower()
        ):
            raise WarehouseOperationError(
                detail=(
                    "The warehouse database is busy processing "
                    "another operation. Please refresh and retry."
                ),
                code="DATABASE_BUSY",
                status_code=409,
            ) from exc

        raise


def unload_pallet(
    *,
    location_code,
    actor,
):
    """
    Unload the pallet currently occupying a storage location.

    The pallet record is preserved.
    Its current location is cleared, and an unload movement
    is appended to its history.
    """

    try:
        with transaction.atomic():

            # Lock the location being unloaded.
            try:
                location = (
                    Location.objects
                    .select_for_update()
                    .get(
                        code=location_code,
                        kind=Location.Kind.STORAGE,
                    )
                )

            except Location.DoesNotExist:
                raise WarehouseOperationError(
                    detail="Invalid storage location.",
                    code="INVALID_LOCATION",
                    status_code=400,
                )

            # Lock and retrieve the pallet occupying this location.
            try:
                pallet = (
                    Pallet.objects
                    .select_for_update()
                    .get(
                        current_location=location,
                        status=Pallet.Status.IN_STOCK,
                    )
                )

            except Pallet.DoesNotExist:
                raise WarehouseOperationError(
                    detail=(
                        f"No pallet is currently stored at "
                        f"location {location_code}."
                    ),
                    code="LOCATION_EMPTY",
                    status_code=404,
                )

            # Retrieve the transfer point.
            transfer_location = Location.objects.get(
                code="A1",
                kind=Location.Kind.TRANSFER,
            )

            # Preserve the pallet but mark it as unloaded.
            pallet.status = Pallet.Status.UNLOADED
            pallet.current_location = None
            pallet.unloaded_at = timezone.now()

            pallet.save(
                update_fields=[
                    "status",
                    "current_location",
                    "unloaded_at",
                ]
            )

            # Append the unload movement.
            StockMovement.objects.create(
                pallet=pallet,
                from_location=location,
                to_location=transfer_location,
                movement_type=StockMovement.MovementType.UNLOAD,
                actor=actor,
            )

            # Refresh today's occupancy snapshot.
            _update_occupancy_snapshot()

            return pallet

    except WarehouseOperationError:
        raise

    except IntegrityError as exc:
        raise WarehouseOperationError(
            detail=(
                "The operation conflicts with existing warehouse data. "
                "Refresh and retry."
            ),
            code="WAREHOUSE_CONFLICT",
            status_code=409,
        ) from exc

    except OperationalError as exc:
        if (
            connection.vendor == "sqlite"
            and "locked" in str(exc).lower()
        ):
            raise WarehouseOperationError(
                detail=(
                    "The warehouse database is busy processing "
                    "another operation. Please refresh and retry."
                ),
                code="DATABASE_BUSY",
                status_code=409,
            ) from exc

        raise
