from rest_framework.routers import DefaultRouter
from .views import BrandViewSet,CategoryViewSet,FirmViewSet,ProductViewSet,PurchaseViewSet,SaleViewSet,InvoiceViewSet,CustomerViewSet,PaymentViewSet,SalesReturnViewSet,ExpenseViewSet
router=DefaultRouter()
router.register("categories",CategoryViewSet)
router.register("brands",BrandViewSet)
router.register("firms",FirmViewSet)
router.register("products",ProductViewSet)
router.register("purchases",PurchaseViewSet)
router.register("sales",SaleViewSet)
router.register("invoices",InvoiceViewSet)
router.register("customers",CustomerViewSet)
router.register("payments",PaymentViewSet)
router.register("returns",SalesReturnViewSet)
router.register("expenses",ExpenseViewSet)
urlpatterns=router.urls
