from django.db import transaction
from rest_framework import viewsets
from rest_framework.exceptions import ValidationError
from .models import Brand,Category,Firm,Product,Purchase,Sale
from .serializers import BrandSerializer,CategorySerializer,CategoryProductsSerializer,FirmSerializer,ProductSerializer,PurchaseSerializer,SaleSerializer

class CategoryViewSet(viewsets.ModelViewSet):
 queryset=Category.objects.all().prefetch_related("products")
 serializer_class=CategorySerializer
 search_fields=["name"]
 filterset_fields=["name"]
 ordering_fields=["name","created"]
 def get_serializer_class(self):
  return CategoryProductsSerializer if self.action=="list" else super().get_serializer_class()

class BrandViewSet(viewsets.ModelViewSet):
 queryset=Brand.objects.all()
 serializer_class=BrandSerializer
 search_fields=["name"]
 filterset_fields=["name"]
 ordering_fields=["name","created"]

class FirmViewSet(viewsets.ModelViewSet):
 queryset=Firm.objects.all()
 serializer_class=FirmSerializer
 search_fields=["name"]
 filterset_fields=["name"]
 ordering_fields=["name","created"]

class ProductViewSet(viewsets.ModelViewSet):
 queryset=Product.objects.select_related("category","brand")
 serializer_class=ProductSerializer
 search_fields=["name"]
 filterset_fields=["category","brand"]
 ordering_fields=["name","stock","created"]

class PurchaseViewSet(viewsets.ModelViewSet):
 queryset=Purchase.objects.select_related("user","firm","product","product__category","product__brand")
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
