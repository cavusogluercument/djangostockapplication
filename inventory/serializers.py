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
 is_invoiced=serializers.SerializerMethodField()
 def get_is_invoiced(self,obj): return InvoiceLine.objects.filter(sale=obj).exists()
 class Meta(StockSerializer.Meta):
  model=Sale
  fields=StockSerializer.Meta.fields+["is_invoiced"]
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


from .models import Invoice, InvoiceLine

class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["id", "sale", "product_name", "quantity", "unit_price", "line_total"]
        read_only_fields = fields


class InvoiceSerializer(serializers.ModelSerializer):
    sale_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), write_only=True, allow_empty=False)
    lines = InvoiceLineSerializer(many=True, read_only=True)
    total_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    created_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Invoice
        fields = ["id", "invoice_number", "customer_name", "tax_number", "customer_address",
                  "status", "issued_at", "cancelled_at", "created_by", "sale_ids", "lines", "total_amount"]
        read_only_fields = ["invoice_number", "status", "issued_at", "cancelled_at", "created_by"]

    def validate_sale_ids(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError("Aynı satış faturaya birden fazla eklenemez.")
        sales = list(Sale.objects.filter(pk__in=value).select_related("product", "product__category", "product__brand"))
        if len(sales) != len(value):
            raise serializers.ValidationError("Satış kayıtlarından biri bulunamadı.")
        existing = set(InvoiceLine.objects.filter(sale_id__in=value).values_list("sale_id", flat=True))
        if existing:
            raise serializers.ValidationError(f"Bu satışlar daha önce faturalanmış: {sorted(existing)}")
        return value

    @transaction.atomic
    def create(self, validated_data):
        sale_ids = validated_data.pop("sale_ids")
        locked_sales = list(Sale.objects.select_for_update().filter(pk__in=sale_ids).select_related("product").order_by("pk"))
        if len(locked_sales) != len(sale_ids):
            raise serializers.ValidationError({"sale_ids": "Satış kayıtlarından biri artık mevcut değil."})
        already_invoiced = set(InvoiceLine.objects.filter(sale_id__in=sale_ids).values_list("sale_id", flat=True))
        if already_invoiced:
            raise serializers.ValidationError({"sale_ids": f"Bu satışlar daha önce faturalanmış: {sorted(already_invoiced)}"})
        invoice = Invoice.objects.create(created_by=self.context["request"].user, **validated_data)
        InvoiceLine.objects.bulk_create([
            InvoiceLine(invoice=invoice, sale=sale, product_name=sale.product.name,
                        quantity=sale.quantity, unit_price=sale.price, line_total=sale.price_total)
            for sale in locked_sales
        ])
        return invoice
