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
