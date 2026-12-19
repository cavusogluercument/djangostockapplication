from django.db import transaction
from rest_framework import serializers
from .models import Brand,Category,Firm,Product,Purchase,Sale

class CategorySerializer(serializers.ModelSerializer):
 total_products=serializers.IntegerField(read_only=True)
 total_stock=serializers.IntegerField(read_only=True)
 class Meta:
  model=Category
  fields=["id","name","total_products","total_stock","created","updated"]
  read_only_fields=["created","updated"]

class BrandSerializer(serializers.ModelSerializer):
 class Meta:
  model=Brand
  fields=["id","name","image","created","updated"]
  read_only_fields=["created","updated"]

class FirmSerializer(serializers.ModelSerializer):
 class Meta:
  model=Firm
  fields=["id","name","phone","address","image","created","updated"]
  read_only_fields=["created","updated"]

class ProductSerializer(serializers.ModelSerializer):
 category_name=serializers.CharField(source="category.name",read_only=True)
 brand_name=serializers.CharField(source="brand.name",read_only=True)
 class Meta:
  model=Product
  fields=["id","name","category","category_name","brand","brand_name","stock","created","updated"]
  read_only_fields=["stock","created","updated"]

class CategoryProductsSerializer(CategorySerializer):
 products=ProductSerializer(many=True,read_only=True)
 class Meta(CategorySerializer.Meta):
  fields=CategorySerializer.Meta.fields+["products"]

class StockSerializer(serializers.ModelSerializer):
 user=serializers.StringRelatedField(read_only=True)
 product_name=serializers.CharField(source="product.name",read_only=True)
 category=serializers.CharField(source="product.category.name",read_only=True)
 brand=serializers.CharField(source="product.brand.name",read_only=True)
 price_total=serializers.DecimalField(max_digits=14,decimal_places=2,read_only=True)
 class Meta:
  fields=["id","user","product","product_name","category","brand","quantity","price","price_total","note","created","updated"]
  read_only_fields=["created","updated"]

class PurchaseSerializer(StockSerializer):
 firm_name=serializers.CharField(source="firm.name",read_only=True)
 class Meta(StockSerializer.Meta):
  model=Purchase
  fields=StockSerializer.Meta.fields+["firm","firm_name"]
 @transaction.atomic
 def create(self,data):
  from .models import Product
  p=Product.objects.select_for_update().get(pk=data["product"].pk)
  obj=Purchase.objects.create(user=self.context["request"].user,**data)
  p.stock+=obj.quantity
  p.save(update_fields=["stock","updated"])
  return obj
 @transaction.atomic
 def update(self,obj,data):
  from .models import Product
  old_id,old_qty=obj.product_id,obj.quantity
  new_id=data.get("product",obj.product).pk
  locked={p.pk:p for p in Product.objects.select_for_update().filter(pk__in=sorted({old_id,new_id})).order_by("pk")}
  locked[old_id].stock-=old_qty
  if locked[old_id].stock<0: raise serializers.ValidationError("Stok tutarsız; alış kaydı güncellenemiyor.")
  for k,v in data.items(): setattr(obj,k,v)
  obj.save()
  locked[obj.product_id].stock+=obj.quantity
  for p in locked.values(): p.save(update_fields=["stock","updated"])
  return obj

class SaleSerializer(StockSerializer):
 class Meta(StockSerializer.Meta):
  model=Sale
 @transaction.atomic
 def create(self,data):
  from .models import Product
  p=Product.objects.select_for_update().get(pk=data["product"].pk)
  if p.stock<data["quantity"]: raise serializers.ValidationError({"quantity":f"Yetersiz stok. Mevcut: {p.stock}"})
  obj=Sale.objects.create(user=self.context["request"].user,**data)
  p.stock-=obj.quantity
  p.save(update_fields=["stock","updated"])
  return obj
 @transaction.atomic
 def update(self,obj,data):
  from .models import Product
  old_id,old_qty=obj.product_id,obj.quantity
  new_id=data.get("product",obj.product).pk
  locked={p.pk:p for p in Product.objects.select_for_update().filter(pk__in=sorted({old_id,new_id})).order_by("pk")}
  locked[old_id].stock+=old_qty
  for k,v in data.items(): setattr(obj,k,v)
  if locked[obj.product_id].stock<obj.quantity: raise serializers.ValidationError({"quantity":"Güncelleme için yeterli stok yok."})
  obj.save()
  locked[obj.product_id].stock-=obj.quantity
  for p in locked.values(): p.save(update_fields=["stock","updated"])
  return obj
