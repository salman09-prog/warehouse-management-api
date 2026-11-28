
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase

from accounts.models import User

from warehouse.models import (
    Location,
    Pallet,
    StockMovement,
    Shuttle,
)


class WarehouseReadAPITests(APITestCase):

    def setUp(self):

        self.admin = User.objects.create_user(
            username="test_admin",
            password="test-password-123",
            role=User.Role.ADMIN,
        )

        self.auditor = User.objects.create_user(
            username="test_auditor",
            password="test-password-123",
            role=User.Role.AUDITOR,
        )

        self.technician = User.objects.create_user(
            username="test_technician",
            password="test-password-123",
            role=User.Role.TECHNICIAN,
        )

        # Initialize all 25 warehouse locations.

        self.locations = {}

        for row in range(1, 6):

            for column in "ABCDE":

                code = f"{column}{row}"

                kind = (
                    Location.Kind.TRANSFER
                    if code == "A1"
                    else Location.Kind.STORAGE
                )

                location = Location.objects.create(
                    code=code,
                    row=row,
                    column=column,
                    kind=kind,
                )

                self.locations[code] = location

        # Create one active pallet in B2.

        self.active_pallet = Pallet.objects.create(
            pallet_number="TEST-PAL-001",
            barcode="TEST-BC-001",
            product_name="Industrial Components",
            quantity=100,
            status=Pallet.Status.IN_STOCK,
            current_location=self.locations["B2"],
        )

        StockMovement.objects.create(
            pallet=self.active_pallet,
            from_location=self.locations["A1"],
            to_location=self.locations["B2"],
            movement_type=StockMovement.MovementType.LOAD,
            actor=self.technician,
        )

        # Create one previously unloaded pallet.

        self.unloaded_pallet = Pallet.objects.create(
            pallet_number="TEST-PAL-002",
            barcode="TEST-BC-002",
            product_name="Packaging Materials",
            quantity=50,
            status=Pallet.Status.UNLOADED,
            current_location=None,
            unloaded_at=timezone.now(),
        )

        StockMovement.objects.create(
            pallet=self.unloaded_pallet,
            from_location=self.locations["C3"],
            to_location=self.locations["A1"],
            movement_type=StockMovement.MovementType.UNLOAD,
            actor=self.technician,
        )

        # Initialize one shuttle.

        self.shuttle = Shuttle.objects.create(
            identifier="SHUTTLE-001",
            status=Shuttle.Status.IDLE,
            battery_percentage=100,
        )

    def test_all_roles_can_view_warehouse_map(self):

        users = (
            self.admin,
            self.auditor,
            self.technician,
        )

        for user in users:

            with self.subTest(role=user.role):

                self.client.force_authenticate(user=user)

                response = self.client.get(
                    "/api/warehouse/map/"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_200_OK,
                )

                self.assertEqual(
                    response.data["capacity"],
                    24,
                )

                self.assertEqual(
                    response.data["occupied_count"],
                    1,
                )

                self.assertEqual(
                    response.data["free_count"],
                    23,
                )

                self.assertEqual(
                    len(response.data["locations"]),
                    25,
                )

    def test_anonymous_user_cannot_view_map(self):

        response = self.client.get(
            "/api/warehouse/map/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_transfer_point_is_distinct_from_storage(self):

        self.client.force_authenticate(
            user=self.technician
        )

        response = self.client.get(
            "/api/warehouse/locations/a1/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["kind"],
            "TRANSFER",
        )

        self.assertEqual(
            response.data["state"],
            "TRANSFER",
        )

        self.assertFalse(
            response.data["is_occupied"]
        )

    def test_occupied_location_returns_pallet_details(self):

        self.client.force_authenticate(
            user=self.auditor
        )

        response = self.client.get(
            "/api/warehouse/locations/B2/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            response.data["state"],
            "OCCUPIED",
        )

        self.assertEqual(
            response.data["pallet"]["pallet_number"],
            "TEST-PAL-001",
        )

    def test_unknown_location_returns_404(self):

        self.client.force_authenticate(
            user=self.admin
        )

        response = self.client.get(
            "/api/warehouse/locations/Z9/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_pallet_list_includes_unloaded_records(self):

        self.client.force_authenticate(
            user=self.auditor
        )

        response = self.client.get(
            "/api/warehouse/pallets/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            len(response.data),
            2,
        )

    def test_pallet_list_can_filter_by_status(self):

        self.client.force_authenticate(
            user=self.admin
        )

        response = self.client.get(
            "/api/warehouse/pallets/?status=IN_STOCK"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            len(response.data),
            1,
        )

        response = self.client.get(
            "/api/warehouse/pallets/?status=UNLOADED"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            len(response.data),
            1,
        )

    def test_invalid_pallet_status_filter_returns_400(self):

        self.client.force_authenticate(
            user=self.admin
        )

        response = self.client.get(
            "/api/warehouse/pallets/?status=INVALID"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_pallet_details_include_movement_history(self):

        self.client.force_authenticate(
            user=self.technician
        )

        response = self.client.get(
            f"/api/warehouse/pallets/{self.active_pallet.id}/"
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_200_OK,
        )

        self.assertEqual(
            len(response.data["movements"]),
            1,
        )

        movement = response.data["movements"][0]

        self.assertEqual(
            movement["movement_type"],
            "LOAD",
        )

        self.assertEqual(
            movement["from_location"],
            "A1",
        )

        self.assertEqual(
            movement["to_location"],
            "B2",
        )

        self.assertEqual(
            movement["actor_username"],
            "test_technician",
        )

    def test_all_roles_can_view_shuttle_status(self):

        users = (
            self.admin,
            self.auditor,
            self.technician,
        )

        for user in users:

            with self.subTest(role=user.role):

                self.client.force_authenticate(user=user)

                response = self.client.get(
                    "/api/warehouse/shuttle/status/"
                )

                self.assertEqual(
                    response.status_code,
                    status.HTTP_200_OK,
                )

                self.assertEqual(
                    response.data["identifier"],
                    "SHUTTLE-001",
                )

                self.assertEqual(
                    response.data["battery_percentage"],
                    100,
                )
