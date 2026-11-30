
from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse

def api_root(request):
    return HttpResponse(
        """
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Warehouse Management API</title>
            <style>
                * { box-sizing: border-box; }

                body {
                    margin: 0;
                    min-height: 100vh;
                    display: grid;
                    place-items: center;
                    padding: 24px;
                    background: #0f172a;
                    color: #e2e8f0;
                    font-family: Arial, sans-serif;
                }

                main {
                    width: 100%;
                    max-width: 680px;
                    padding: 40px;
                    background: #1e293b;
                    border: 1px solid #334155;
                    border-radius: 16px;
                }

                .status {
                    display: inline-block;
                    padding: 7px 12px;
                    border-radius: 20px;
                    background: #064e3b;
                    color: #a7f3d0;
                    font-size: 13px;
                }

                h1 {
                    margin: 24px 0 12px;
                    color: #fff;
                    font-size: 30px;
                }

                p {
                    color: #94a3b8;
                    line-height: 1.6;
                }

                h2 {
                    margin-top: 32px;
                    font-size: 16px;
                }

                a {
                    color: #38bdf8;
                    text-decoration: none;
                }

                a:hover { text-decoration: underline; }

                code {
                    color: #cbd5e1;
                    background: #0f172a;
                    padding: 3px 7px;
                    border-radius: 5px;
                }

                .routes {
                    display: grid;
                    gap: 14px;
                    margin-top: 16px;
                }

                footer {
                    margin-top: 32px;
                    padding-top: 20px;
                    border-top: 1px solid #334155;
                    font-size: 13px;
                    color: #64748b;
                }

                @media (max-width: 500px) {
                    main { padding: 26px 20px; }
                    h1 { font-size: 24px; }
                }
            </style>
        </head>
        <body>
            <main>
                <span class="status">● API server responding</span>

                <h1>Warehouse Management API</h1>

                <p>
                    Backend service powering the Warehouse Management System.
                    Provides authentication, role-based access, warehouse
                    operations, pallet management and occupancy analytics.
                </p>

                <h2>Service Health</h2>
                <p>
                    <a href="/health/">Check API health →</a>
                </p>
                <footer>
                    Warehouse Management System · Backend API
                </footer>
            </main>
        </body>
        </html>
        """,
        content_type="text/html; charset=utf-8",
    )


urlpatterns = [
    path("", api_root, name="api-root"),

    path(
        "admin/",
        admin.site.urls,
    ),

    path(
        "api/auth/",
        include("accounts.urls"),
    ),

    path(
        "api/warehouse/",
        include("warehouse.urls"),
    ),
    path(
    "api/admin/",
    include("accounts.admin_urls"),
    ),

    path(
    "health/",
    lambda request: HttpResponse("OK", status=200),
    name="health-check",
    ),

]
