
from django.urls import path

from .views import (
    WarehouseMapView,
    LocationDetailView,
    PalletListView,
    PalletDetailView,
    ShuttleStatusView,
    LoadPalletView,
    UnloadPalletView,
    OccupancyHistoryView
)


urlpatterns = [

    # Warehouse map
    path(
        "map/",
        WarehouseMapView.as_view(),
        name="warehouse-map",
    ),

    # Individual locations
    path(
        "locations/<str:code>/",
        LocationDetailView.as_view(),
        name="location-detail",
    ),

    # Pallets
    path(
        "pallets/",
        PalletListView.as_view(),
        name="pallet-list",
    ),

    path(
        "pallets/<int:pk>/",
        PalletDetailView.as_view(),
        name="pallet-detail",
    ),

    # Stock operations
    path(
        "pallets/load/",
        LoadPalletView.as_view(),
        name="load-pallet",
    ),

    path(
        "pallets/unload/",
        UnloadPalletView.as_view(),
        name="unload-pallet",
    ),

    # Shuttle
    path(
        "shuttle/status/",
        ShuttleStatusView.as_view(),
        name="shuttle-status",
    ),

    path(
    "analytics/occupancy/",
    OccupancyHistoryView.as_view(),
    name="occupancy-history",
),

]
