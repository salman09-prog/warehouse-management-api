
from rest_framework import serializers

from .models import (
    Location,
    Pallet,
    StockMovement,
    Shuttle,
    OccupancySnapshot
)


class PalletSummarySerializer(serializers.ModelSerializer):

    class Meta:
        model = Pallet

        fields = [
            "id",
            "pallet_number",
            "barcode",
            "product_name",
            "quantity",
            "status",
        ]

        read_only_fields = fields


class LocationSerializer(serializers.ModelSerializer):

    is_occupied = serializers.SerializerMethodField()

    state = serializers.SerializerMethodField()

    pallet = serializers.SerializerMethodField()

    class Meta:
        model = Location

        fields = [
            "code",
            "row",
            "column",
            "kind",
            "state",
            "is_occupied",
            "pallet",
        ]

        read_only_fields = fields

    def get_current_pallet(self, obj):

        try:
            return obj.current_pallet

        except Pallet.DoesNotExist:
            return None

    def get_is_occupied(self, obj):

        return self.get_current_pallet(obj) is not None

    def get_state(self, obj):

        if obj.kind == Location.Kind.TRANSFER:
            return "TRANSFER"

        if self.get_is_occupied(obj):
            return "OCCUPIED"

        return "FREE"

    def get_pallet(self, obj):

        pallet = self.get_current_pallet(obj)

        if pallet is None:
            return None

        return PalletSummarySerializer(pallet).data


class PalletListSerializer(serializers.ModelSerializer):

    current_location_code = serializers.CharField(
        source="current_location.code",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Pallet

        fields = [
            "id",
            "pallet_number",
            "barcode",
            "product_name",
            "quantity",
            "status",
            "current_location_code",
            "created_at",
            "loaded_at",
            "unloaded_at",
        ]

        read_only_fields = fields


class StockMovementSerializer(serializers.ModelSerializer):

    from_location = serializers.CharField(
        source="from_location.code",
        read_only=True,
    )

    to_location = serializers.CharField(
        source="to_location.code",
        read_only=True,
    )

    actor_username = serializers.CharField(
        source="actor.username",
        read_only=True,
    )

    class Meta:
        model = StockMovement

        fields = [
            "id",
            "movement_type",
            "from_location",
            "to_location",
            "actor_username",
            "occurred_at",
        ]

        read_only_fields = fields


class PalletDetailSerializer(PalletListSerializer):

    movements = StockMovementSerializer(
        many=True,
        read_only=True,
    )

    class Meta(PalletListSerializer.Meta):

        fields = PalletListSerializer.Meta.fields + [
            "movements",
        ]


class ShuttleSerializer(serializers.ModelSerializer):

    class Meta:
        model = Shuttle

        fields = [
            "identifier",
            "status",
            "battery_percentage",
            "updated_at",
        ]

        read_only_fields = fields

class LoadPalletRequestSerializer(serializers.Serializer):

    pallet_number = serializers.CharField(
        max_length=50,
        trim_whitespace=True,
    )

    barcode = serializers.CharField(
        max_length=100,
        trim_whitespace=True,
    )

    product_name = serializers.CharField(
        max_length=200,
        trim_whitespace=True,
    )

    quantity = serializers.IntegerField(
        min_value=1,
    )

    destination = serializers.CharField(
        max_length=2,
        trim_whitespace=True,
    )

    def validate_pallet_number(self, value):
        return value.strip().upper()

    def validate_barcode(self, value):
        return value.strip().upper()

    def validate_product_name(self, value):
        return value.strip()

    def validate_destination(self, value):

        code = value.strip().upper()

        if (
            len(code) != 2
            or code[0] not in "ABCDE"
            or code[1] not in "12345"
        ):
            raise serializers.ValidationError(
                "Invalid location code. Use A1 to E5."
            )

        return code

class UnloadPalletRequestSerializer(serializers.Serializer):

    location_code = serializers.CharField(
        max_length=2,
        trim_whitespace=True,
    )

    def validate_location_code(self, value):

        code = value.strip().upper()

        if (
            len(code) != 2
            or code[0] not in "ABCDE"
            or code[1] not in "12345"
        ):
            raise serializers.ValidationError(
                "Invalid location code. Use A1 to E5."
            )

        return code

class OccupancySnapshotSerializer(serializers.ModelSerializer):
    class Meta:
        model = OccupancySnapshot
        fields = [
            "snapshot_date",
            "occupied_count",
            "free_count",
            "source",
            "captured_at",
        ]
        read_only_fields = fields