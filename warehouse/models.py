
from django.conf import settings
from django.db import models
from django.db.models import F, Q


class Location(models.Model):

    class Kind(models.TextChoices):
        TRANSFER = "TRANSFER", "Transfer"
        STORAGE = "STORAGE", "Storage"

    code = models.CharField(max_length=2, unique=True)

    row = models.PositiveSmallIntegerField()

    column = models.CharField(max_length=1)

    kind = models.CharField(
        max_length=10,
        choices=Kind.choices,
    )

    class Meta:
        ordering = ["row", "column"]

        constraints = [
            models.UniqueConstraint(
                fields=["row", "column"],
                name="unique_location_coordinates",
            ),
            models.UniqueConstraint(
                fields=["kind"],
                condition=Q(kind="TRANSFER"),
                name="one_transfer_location",
            ),
            models.CheckConstraint(
                condition=Q(row__gte=1, row__lte=5),
                name="location_row_1_to_5",
            ),
            models.CheckConstraint(
                condition=Q(column__in=["A", "B", "C", "D", "E"]),
                name="location_column_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        kind="TRANSFER",
                        code="A1",
                        row=1,
                        column="A",
                    )
                    |
                    (
                        Q(kind="STORAGE")
                        & ~Q(code="A1")
                    )
                ),
                name="location_transfer_must_be_a1",
            ),
        ]

    def __str__(self):
        return self.code


class Pallet(models.Model):

    class Status(models.TextChoices):
        IN_STOCK = "IN_STOCK", "In Stock"
        UNLOADED = "UNLOADED", "Unloaded"

    pallet_number = models.CharField(
        max_length=50,
        unique=True,
    )

    barcode = models.CharField(
        max_length=100,
        unique=True,
    )

    product_name = models.CharField(
        max_length=200,
    )

    quantity = models.PositiveIntegerField()

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IN_STOCK,
        db_index=True,
    )

    current_location = models.OneToOneField(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="current_pallet",
    )

    is_demo = models.BooleanField(
        default=False,
        db_index=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    loaded_at = models.DateTimeField(auto_now_add=True)

    unloaded_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="pallet_quantity_positive",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="IN_STOCK",
                        current_location__isnull=False,
                        unloaded_at__isnull=True,
                    )
                    |
                    Q(
                        status="UNLOADED",
                        current_location__isnull=True,
                        unloaded_at__isnull=False,
                    )
                ),
                name="pallet_status_location_consistent",
            ),
        ]

    def __str__(self):
        return self.pallet_number


class StockMovement(models.Model):

    class MovementType(models.TextChoices):
        LOAD = "LOAD", "Load"
        UNLOAD = "UNLOAD", "Unload"

    pallet = models.ForeignKey(
        Pallet,
        on_delete=models.PROTECT,
        related_name="movements",
    )

    from_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="outgoing_movements",
    )

    to_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="incoming_movements",
    )

    movement_type = models.CharField(
        max_length=10,
        choices=MovementType.choices,
    )

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )

    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-occurred_at"]

        indexes = [
            models.Index(
                fields=["-occurred_at"],
                name="movement_time_idx",
            ),
            models.Index(
                fields=["pallet", "-occurred_at"],
                name="movement_pallet_idx",
            ),
        ]

        constraints = [
            models.CheckConstraint(
                condition=~Q(
                    from_location=F("to_location")
                ),
                name="movement_locations_differ",
            ),
        ]

    def __str__(self):
        return (
            f"{self.movement_type}: "
            f"{self.pallet.pallet_number}"
        )


class Shuttle(models.Model):

    class Status(models.TextChoices):
        IDLE = "IDLE", "Idle"
        BUSY = "BUSY", "Busy"
        MAINTENANCE = "MAINTENANCE", "Maintenance"
        OFFLINE = "OFFLINE", "Offline"

    identifier = models.CharField(
        max_length=50,
        unique=True,
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.IDLE,
    )

    battery_percentage = models.PositiveSmallIntegerField(
        default=100,
    )

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(battery_percentage__gte=0)
                & Q(battery_percentage__lte=100),
                name="shuttle_battery_0_to_100",
            ),
        ]

    def __str__(self):
        return self.identifier


class OccupancySnapshot(models.Model):

    class Source(models.TextChoices):
        SYNTHETIC = "SYNTHETIC", "Synthetic"
        LIVE = "LIVE", "Live"

    snapshot_date = models.DateField(unique=True)

    occupied_count = models.PositiveSmallIntegerField()

    free_count = models.PositiveSmallIntegerField()

    source = models.CharField(
        max_length=10,
        choices=Source.choices,
    )

    captured_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["snapshot_date"]

        constraints = [
            models.CheckConstraint(
                condition=Q(occupied_count__lte=24),
                name="snapshot_occupied_max_24",
            ),
            models.CheckConstraint(
                condition=Q(free_count__lte=24),
                name="snapshot_free_max_24",
            ),
            models.CheckConstraint(
                condition=Q(
                    free_count=24 - F("occupied_count")
                ),
                name="snapshot_capacity_equals_24",
            ),
        ]

    def __str__(self):
        return (
            f"{self.snapshot_date}: "
            f"{self.occupied_count}/24 occupied"
        )
