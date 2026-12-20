from django.contrib import admin
from .models import Brand,Category,Firm,Product,Purchase,Sale
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
 search_fields=["name"]
 list_display=["name","total_products","total_stock"]
@admin.register(Brand)
class BrandAdmin(admin.ModelAdmin):
 search_fields=["name"]
@admin.register(Firm)
class FirmAdmin(admin.ModelAdmin):
 search_fields=["name"]
@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
 list_display=["name","category","brand","stock"]
 list_filter=["category","brand"]
 search_fields=["name"]
 readonly_fields=["stock"]
@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
 list_display=["product","firm","quantity","price_total","user","created"]
 readonly_fields=["price_total"]

 def get_readonly_fields(self, request, obj=None):
  if obj and obj.supplier_payments.exists():
   return [field.name for field in self.model._meta.fields]
  return super().get_readonly_fields(request, obj)

 def has_delete_permission(self, request, obj=None):
  if obj and obj.supplier_payments.exists():
   return False
  return super().has_delete_permission(request, obj)
@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
 list_display=["product","quantity","price_total","user","created"]
 readonly_fields=["price_total"]


from .models import Invoice, InvoiceLine

class InvoiceLineInline(admin.TabularInline):
 model = InvoiceLine
 extra = 0
 can_delete = False
 readonly_fields = ["sale", "product_name", "quantity", "unit_price", "line_total"]

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
 list_display = ["invoice_number", "customer_name", "status", "issued_at", "created_by"]
 list_filter = ["status", "issued_at"]
 search_fields = ["invoice_number", "customer_name", "tax_number"]
 readonly_fields = ["invoice_number", "issued_at", "cancelled_at", "created_by"]
 inlines = [InvoiceLineInline]


from .models import Customer, Payment, SalesReturn

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ["name", "phone", "email", "tax_number", "created"]
    search_fields = ["name", "phone", "email", "tax_number"]

@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["invoice", "amount", "method", "received_by", "created"]
    list_filter = ["method", "created"]
    search_fields = ["invoice__invoice_number", "invoice__customer_name", "reference"]
    readonly_fields = ["received_by", "created", "updated"]

@admin.register(SalesReturn)
class SalesReturnAdmin(admin.ModelAdmin):
    list_display = ["product_name", "sale", "quantity", "return_total", "processed_by", "created"]
    search_fields = ["product_name", "sale__id", "reason"]
    readonly_fields = ["sale", "invoice_line", "product_name", "quantity", "unit_price", "return_total", "processed_by", "created", "updated"]


from .models import Expense

@admin.register(Expense)
class ExpenseAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "amount", "expense_date", "payment_method", "recorded_by"]
    list_filter = ["category", "payment_method", "expense_date"]
    search_fields = ["title", "vendor", "reference"]
    readonly_fields = ["recorded_by", "created", "updated"]


from .models import SupplierPayment

@admin.register(SupplierPayment)
class SupplierPaymentAdmin(admin.ModelAdmin):
    list_display = ["purchase", "amount", "method", "reference", "paid_by", "created"]
    list_filter = ["method", "created"]
    search_fields = ["purchase__firm__name", "purchase__product__name", "reference"]
    readonly_fields = ["purchase", "amount", "method", "reference", "paid_by", "created", "updated"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


from .models import Warehouse, WarehouseStock, StockTransfer

@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "is_active", "created"]
    list_filter = ["is_active"]
    search_fields = ["name", "code", "address"]

@admin.register(WarehouseStock)
class WarehouseStockAdmin(admin.ModelAdmin):
    list_display = ["warehouse", "product", "quantity", "updated"]
    list_filter = ["warehouse"]
    search_fields = ["warehouse__name", "product__name"]
    readonly_fields = ["warehouse", "product", "quantity", "created", "updated"]
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(StockTransfer)
class StockTransferAdmin(admin.ModelAdmin):
    list_display = ["product", "source_warehouse", "destination_warehouse", "quantity", "transferred_by", "created"]
    list_filter = ["source_warehouse", "destination_warehouse", "created"]
    search_fields = ["product__name", "note"]
    readonly_fields = ["source_warehouse", "destination_warehouse", "product", "quantity", "note", "transferred_by", "created", "updated"]
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
