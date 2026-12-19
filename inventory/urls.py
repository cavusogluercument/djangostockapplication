from rest_framework.routers import DefaultRouter
from .views import BrandViewSet,CategoryViewSet,FirmViewSet,ProductViewSet,PurchaseViewSet,SaleViewSet,InvoiceViewSet
router=DefaultRouter()
router.register("categories",CategoryViewSet)
router.register("brands",BrandViewSet)
router.register("firms",FirmViewSet)
router.register("products",ProductViewSet)
router.register("purchases",PurchaseViewSet)
router.register("sales",SaleViewSet)
router.register("invoices",InvoiceViewSet)
urlpatterns=router.urls
