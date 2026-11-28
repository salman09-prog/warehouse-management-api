import os
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import User

from warehouse.models import (
    Location,
    OccupancySnapshot,
    Pallet,
    Shuttle,
    StockMovement,
)


class Command(BaseCommand):
    help = "Initialize the warehouse with reproducible evaluation data."

    SHUTTLE_IDENTIFIER = "SHUTTLE-001"

    SYNTHETIC_OCCUPANCY = (5, 7, 6, 9, 8, 10)

    DEMO_USERS = (
        (
            "ADMIN",
            "EVAL_ADMIN_USERNAME",
            "EVAL_ADMIN_PASSWORD",
            User.Role.ADMIN,
        ),
        (
            "AUDITOR",
            "EVAL_AUDITOR_USERNAME",
            "EVAL_AUDITOR_PASSWORD",
            User.Role.AUDITOR,
        ),
        (
            "TECHNICIAN",
            "EVAL_TECHNICIAN_USERNAME",
            "EVAL_TECHNICIAN_PASSWORD",
            User.Role.TECHNICIAN,
        ),
    )

    SAMPLE_PALLETS = (
        {
            "pallet_number": "DEMO-PAL-001",
            "barcode": "DEMO-BC-001",
            "product_name": "Industrial Components",
            "quantity": 100,
            "location_code": "B2",
        },
        {
            "pallet_number": "DEMO-PAL-002",
            "barcode": "DEMO-BC-002",
            "product_name": "Electronic Components",
            "quantity": 75,
            "location_code": "C3",
        },
        {
            "pallet_number": "DEMO-PAL-003",
            "barcode": "DEMO-BC-003",
            "product_name": "Packaging Materials",
            "quantity": 150,
            "location_code": "D4",
        },
    )

    def handle(self, *args, **options):

        demo_users = self._read_demo_users()

        try:
            with transaction.atomic():

                users = self._seed_users(demo_users)

                locations = self._seed_locations()

                self._seed_shuttle()

                pallets_created = self._seed_pallets(
                    locations=locations,
                    technician=users["TECHNICIAN"],
                )

                snapshots_created = self._seed_history()

        except IntegrityError as exc:
            raise CommandError(
                "Database integrity conflict while seeding. "
                "The transaction was rolled back. "
                "Inspect existing records before retrying."
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                "Warehouse demo data initialized successfully."
            )
        )

        self.stdout.write("Demo accounts: 3 created or updated")
        self.stdout.write(f"Warehouse locations: {len(locations)}")
        self.stdout.write(f"New sample pallets: {pallets_created}")
        self.stdout.write(f"New occupancy snapshots: {snapshots_created}")
        self.stdout.write(f"Shuttle: {self.SHUTTLE_IDENTIFIER}")

    def _read_demo_users(self):

        configs = {}
        passwords = []

        for key, username_env, password_env, role in self.DEMO_USERS:

            username = os.environ.get(username_env, "")
            password = os.environ.get(password_env, "")

            if not username or not password:
                raise CommandError(
                    f"Missing required environment variables: "
                    f"{username_env}, {password_env}"
                )

            if username != username.strip():
                raise CommandError(
                    f"{username_env} must not contain surrounding spaces."
                )

            try:
                User._meta.get_field("username").clean(
                    username,
                    None,
                )
            except ValidationError as exc:
                raise CommandError(
                    f"Invalid username supplied through {username_env}."
                ) from exc

            if not 12 <= len(password) <= 128:
                raise CommandError(
                    f"{password_env} must contain 12 to 128 characters."
                )

            if any(character.isspace() for character in password):
                raise CommandError(
                    f"{password_env} must not contain whitespace."
                )

            configs[key] = {
                "username": username,
                "password": password,
                "role": role,
            }

            passwords.append(password)

        usernames = [
            config["username"]
            for config in configs.values()
        ]

        if len(set(usernames)) != 3:
            raise CommandError(
                "Admin, auditor and technician usernames must be different."
            )

        if len(set(passwords)) != 3:
            raise CommandError(
                "Demo account passwords must be different."
            )

        return configs

    def _seed_users(self, configs):

        users = {}

        for key, config in configs.items():

            username = config["username"]
            password = config["password"]
            role = config["role"]

            user = User.objects.filter(
                username=username
            ).first()

            if user is not None:

                if not user.is_demo:
                    raise CommandError(
                        f"Username '{username}' already belongs "
                        "to a non-demo account. No changes made to it."
                    )

                user.role = role
                user.is_active = True
                user.is_demo = True

                # Demo accounts use application roles,
                # not Django admin-site or superuser privileges.
                user.is_staff = False
                user.is_superuser = False

                user.set_password(password)

                user.save(
                    update_fields=[
                        "role",
                        "is_active",
                        "is_demo",
                        "is_staff",
                        "is_superuser",
                        "password",
                    ]
                )

            else:

                user = User.objects.create_user(
                    username=username,
                    password=password,
                    role=role,
                    is_active=True,
                    is_demo=True,
                    is_staff=False,
                    is_superuser=False,
                )

            users[key] = user

        return users

    def _seed_locations(self):

        expected_locations = {}

        for row in range(1, 6):

            for column in "ABCDE":

                code = f"{column}{row}"

                kind = (
                    Location.Kind.TRANSFER
                    if code == "A1"
                    else Location.Kind.STORAGE
                )

                expected_locations[code] = {
                    "row": row,
                    "column": column,
                    "kind": kind,
                }

        existing_locations = {
            location.code: location
            for location in Location.objects.all()
        }

        unexpected_codes = (
            set(existing_locations) - set(expected_locations)
        )

        if unexpected_codes:
            raise CommandError(
                "Unexpected warehouse locations already exist: "
                f"{sorted(unexpected_codes)}. "
                "Existing records were not deleted."
            )

        for code, expected in expected_locations.items():

            existing = existing_locations.get(code)

            if existing is not None:

                actual = {
                    "row": existing.row,
                    "column": existing.column,
                    "kind": existing.kind,
                }

                if actual != expected:
                    raise CommandError(
                        f"Existing location {code} has incorrect "
                        "coordinates or type. It was not modified."
                    )

                continue

            Location.objects.create(
                code=code,
                **expected,
            )

        locations = {
            location.code: location
            for location in Location.objects.all()
        }

        if len(locations) != 25:
            raise CommandError(
                "Warehouse initialization must result in "
                "exactly 25 expected locations."
            )

        return locations

    def _seed_shuttle(self):

        existing_shuttles = list(
            Shuttle.objects.all()
        )

        if len(existing_shuttles) > 1:
            raise CommandError(
                "Multiple shuttle records already exist. "
                "No records were deleted."
            )

        if existing_shuttles:

            shuttle = existing_shuttles[0]

            if shuttle.identifier != self.SHUTTLE_IDENTIFIER:
                raise CommandError(
                    "An existing shuttle has a different identifier. "
                    "It was not modified."
                )

            # Preserve existing status and battery values.
            return shuttle

        return Shuttle.objects.create(
            identifier=self.SHUTTLE_IDENTIFIER,
            status=Shuttle.Status.IDLE,
            battery_percentage=100,
        )

    def _seed_pallets(self, locations, technician):

        transfer_point = locations["A1"]

        pallets_created = 0

        for sample in self.SAMPLE_PALLETS:

            pallet_number = sample["pallet_number"]

            existing = Pallet.objects.filter(
                pallet_number=pallet_number
            ).first()

            if existing is not None:

                if not existing.is_demo:
                    raise CommandError(
                        f"Pallet {pallet_number} already belongs "
                        "to non-demo data. It was not modified."
                    )

                if existing.barcode != sample["barcode"]:
                    raise CommandError(
                        f"Existing demo pallet {pallet_number} "
                        "has a different barcode."
                    )

                if not StockMovement.objects.filter(
                    pallet=existing
                ).exists():
                    raise CommandError(
                        f"Existing demo pallet {pallet_number} "
                        "has no movement history. Inspect it manually."
                    )

                # Preserve its current stock state.
                # It might already have been unloaded.
                continue

            if Pallet.objects.filter(
                barcode=sample["barcode"]
            ).exists():
                raise CommandError(
                    f"Barcode {sample['barcode']} already exists."
                )

            destination = locations[
                sample["location_code"]
            ]

            if destination.kind != Location.Kind.STORAGE:
                raise CommandError(
                    f"{destination.code} is not a storage location."
                )

            if Pallet.objects.filter(
                current_location=destination
            ).exists():
                raise CommandError(
                    f"Destination {destination.code} is already occupied."
                )

            pallet = Pallet.objects.create(
                pallet_number=pallet_number,
                barcode=sample["barcode"],
                product_name=sample["product_name"],
                quantity=sample["quantity"],
                status=Pallet.Status.IN_STOCK,
                current_location=destination,
                is_demo=True,
            )

            StockMovement.objects.create(
                pallet=pallet,
                from_location=transfer_point,
                to_location=destination,
                movement_type=StockMovement.MovementType.LOAD,
                actor=technician,
            )

            pallets_created += 1

        return pallets_created

    def _seed_history(self):

        today = timezone.localdate()

        snapshots_created = 0

        # Six preceding days contain synthetic history.
        for days_ago, occupied in zip(
            range(6, 0, -1),
            self.SYNTHETIC_OCCUPANCY,
        ):

            snapshot_date = today - timedelta(
                days=days_ago
            )

            _, created = OccupancySnapshot.objects.get_or_create(
                snapshot_date=snapshot_date,
                defaults={
                    "occupied_count": occupied,
                    "free_count": 24 - occupied,
                    "source": OccupancySnapshot.Source.SYNTHETIC,
                },
            )

            if created:
                snapshots_created += 1

        # Today's count comes from actual current warehouse stock.
        invalid_active_pallets = Pallet.objects.filter(
            status=Pallet.Status.IN_STOCK,
        ).exclude(
            current_location__kind=Location.Kind.STORAGE,
        ).count()

        if invalid_active_pallets:
            raise CommandError(
                "Found active pallets without valid storage locations."
            )

        occupied = Pallet.objects.filter(
            status=Pallet.Status.IN_STOCK,
            current_location__kind=Location.Kind.STORAGE,
        ).count()

        if occupied > 24:
            raise CommandError(
                "Current warehouse occupancy exceeds capacity."
            )

        _, created = OccupancySnapshot.objects.update_or_create(
            snapshot_date=today,
            defaults={
                "occupied_count": occupied,
                "free_count": 24 - occupied,
                "source": OccupancySnapshot.Source.LIVE,
            },
        )

        if created:
            snapshots_created += 1

        return snapshots_created