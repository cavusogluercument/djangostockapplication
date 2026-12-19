from django.contrib import admin
from django.urls import include,path
from rest_framework_simplejwt.views import TokenObtainPairView,TokenRefreshView
from inventory.views import DashboardSummaryView,StockCSVExportView,SalesAnalyticsView,DashboardPageView,InvoicePDFView
urlpatterns=[path("api/invoices/<int:pk>/pdf/",InvoicePDFView.as_view(),name="invoice-pdf"),path("dashboard/",DashboardPageView.as_view(),name="dashboard-page"),path("api/reports/sales/analytics/",SalesAnalyticsView.as_view(),name="sales-analytics"),path("api/reports/stock.csv/",StockCSVExportView.as_view(),name="stock-csv-export"),path("api/dashboard/summary/",DashboardSummaryView.as_view(),name="dashboard-summary"),path("api/token/",TokenObtainPairView.as_view(),name="token_obtain_pair"),path("api/token/refresh/",TokenRefreshView.as_view(),name="token_refresh"),path("admin/",admin.site.urls),path("api/",include("inventory.urls")),path("api-auth/",include("rest_framework.urls"))]
