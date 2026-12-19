from django.db import transaction
from rest_framework import viewsets
from .permissions import InventoryRolePermission
from rest_framework.exceptions import ValidationError
from .models import Brand,Category,Firm,Product,Purchase,Sale
from .serializers import BrandSerializer,CategorySerializer,CategoryProductsSerializer,FirmSerializer,ProductSerializer,PurchaseSerializer,SaleSerializer

class CategoryViewSet(viewsets.ModelViewSet):
 queryset=Category.objects.all().prefetch_related("products")
 permission_classes=[InventoryRolePermission]
 serializer_class=CategorySerializer
 search_fields=["name"]
 filterset_fields=["name"]
 ordering_fields=["name","created"]
 def get_serializer_class(self):
  return CategoryProductsSerializer if self.action=="list" else super().get_serializer_class()

class BrandViewSet(viewsets.ModelViewSet):
 queryset=Brand.objects.all()
 permission_classes=[InventoryRolePermission]
 serializer_class=BrandSerializer
 search_fields=["name"]
 filterset_fields=["name"]
 ordering_fields=["name","created"]

class FirmViewSet(viewsets.ModelViewSet):
 queryset=Firm.objects.all()
 permission_classes=[InventoryRolePermission]
 serializer_class=FirmSerializer
 search_fields=["name"]
 filterset_fields=["name"]
 ordering_fields=["name","created"]

class ProductViewSet(viewsets.ModelViewSet):
 queryset=Product.objects.select_related("category","brand")
 permission_classes=[InventoryRolePermission]
 serializer_class=ProductSerializer
 search_fields=["name"]
 filterset_fields=["category","brand"]
 ordering_fields=["name","stock","created"]

class PurchaseViewSet(viewsets.ModelViewSet):
 queryset=Purchase.objects.select_related("user","firm","product","product__category","product__brand")
 permission_classes=[InventoryRolePermission]
 serializer_class=PurchaseSerializer
 search_fields=["firm__name"]
 filterset_fields=["firm","product"]
 ordering_fields=["created","price_total","quantity"]
 @transaction.atomic
 def perform_destroy(self,obj):
  from .models import Product
  p=Product.objects.select_for_update().get(pk=obj.product_id)
  if p.stock<obj.quantity: raise ValidationError("Bu alış silinemez; stok miktarı artık yeterli değil.")
  p.stock-=obj.quantity
  p.save(update_fields=["stock","updated"])
  obj.delete()

class SaleViewSet(viewsets.ModelViewSet):
 queryset=Sale.objects.select_related("user","product","product__category","product__brand")
 permission_classes=[InventoryRolePermission]
 serializer_class=SaleSerializer
 search_fields=["product__brand__name"]
 filterset_fields={"product":["exact"],"product__brand":["exact"]}
 ordering_fields=["created","price_total","quantity"]
 @transaction.atomic
 def perform_destroy(self,obj):
  from .models import Product
  p=Product.objects.select_for_update().get(pk=obj.product_id)
  p.stock+=obj.quantity
  p.save(update_fields=["stock","updated"])
  obj.delete()

from django.db.models import Sum, Count
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

class DashboardSummaryView(APIView):
 permission_classes=[IsAuthenticated]

 def get(self,request):
  low_stock_threshold=5
  low_stock=Product.objects.filter(stock__lte=low_stock_threshold).select_related("category","brand").order_by("stock","name")
  return Response({
   "total_products":Product.objects.count(),
   "total_stock":Product.objects.aggregate(total=Sum("stock"))["total"] or 0,
   "total_categories":Category.objects.count(),
   "total_brands":Brand.objects.count(),
   "total_firms":Firm.objects.count(),
   "purchase_count":Purchase.objects.count(),
   "sale_count":Sale.objects.count(),
   "purchase_total":Purchase.objects.aggregate(total=Sum("price_total"))["total"] or 0,
   "sales_total":Sale.objects.aggregate(total=Sum("price_total"))["total"] or 0,
   "low_stock_threshold":low_stock_threshold,
   "low_stock_count":low_stock.count(),
   "low_stock_products":[{"id":p.pk,"name":p.name,"stock":p.stock,"category":p.category.name,"brand":p.brand.name} for p in low_stock[:10]]
  })

import csv
from django.http import HttpResponse

class StockCSVExportView(APIView):
 permission_classes=[IsAuthenticated]

 def get(self,request):
  response=HttpResponse(content_type="text/csv; charset=utf-8")
  response["Content-Disposition"]='attachment; filename="stock-report.csv"'
  response.write("\ufeff")
  writer=csv.writer(response)
  writer.writerow(["ID","Product","Category","Brand","Stock"])
  products=Product.objects.select_related("category","brand").order_by("name")
  for product in products:
   writer.writerow([product.pk,product.name,product.category.name,product.brand.name,product.stock])
  return response


from datetime import date
from django.db.models import Count, Sum, Avg
from django.db.models.functions import TruncDate
from rest_framework.exceptions import ValidationError as DRFValidationError

class SalesAnalyticsView(APIView):
 permission_classes=[IsAuthenticated]

 def get(self,request):
  sales=Sale.objects.select_related("product","product__category","product__brand")
  start_date=request.query_params.get("start_date")
  end_date=request.query_params.get("end_date")
  try:
   if start_date:
    date.fromisoformat(start_date)
   if end_date:
    date.fromisoformat(end_date)
  except (TypeError,ValueError):
   raise DRFValidationError({"date":"Tarihleri YYYY-MM-DD biçiminde gönderin."})
  if start_date and end_date and start_date>end_date:
   raise DRFValidationError({"date":"start_date, end_date değerinden sonra olamaz."})
  if start_date:
   sales=sales.filter(created__date__gte=start_date)
  if end_date:
   sales=sales.filter(created__date__lte=end_date)
  daily=list(sales.annotate(day=TruncDate("created")).values("day").annotate(revenue=Sum("price_total"),units=Sum("quantity"),transactions=Count("id")).order_by("day"))
  top_products=list(sales.values("product_id","product__name","product__brand__name").annotate(units_sold=Sum("quantity"),revenue=Sum("price_total"),transaction_count=Count("id")).order_by("-revenue","product__name")[:10])
  summary=sales.aggregate(revenue=Sum("price_total"),units=Sum("quantity"),transactions=Count("id"),average_sale=Avg("price_total"))
  return Response({
   "filters":{"start_date":start_date,"end_date":end_date},
   "total_revenue":summary["revenue"] or 0,
   "units_sold":summary["units"] or 0,
   "transaction_count":summary["transactions"] or 0,
   "average_sale_total":summary["average_sale"] or 0,
   "daily_sales":daily,
   "top_products":top_products
  })


from django.views.generic import TemplateView

class DashboardPageView(TemplateView):
 template_name="inventory/dashboard.html"
