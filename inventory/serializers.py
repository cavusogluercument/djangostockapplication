from decimal import Decimal
from django.db import transaction
from rest_framework import serializers
from .models import Brand,Category,Firm,Product,Purchase,Sale,Customer,Payment,SalesReturn,Expense,SupplierPayment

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
 returned_quantity=serializers.SerializerMethodField()
 def get_is_invoiced(self,obj): return InvoiceLine.objects.filter(sale=obj).exists()
 def get_returned_quantity(self,obj): return SalesReturn.objects.filter(sale=obj).aggregate(total=Sum("quantity"))["total"] or 0
 class Meta(StockSerializer.Meta):
  model=Sale
  fields=StockSerializer.Meta.fields+["is_invoiced","returned_quantity","unit_cost"]
  read_only_fields=StockSerializer.Meta.read_only_fields+["unit_cost","is_invoiced","returned_quantity"]
 @transaction.atomic
 def create(self,data):
  from .models import Product
  p=Product.objects.select_for_update().get(pk=data["product"].pk)
  if p.stock<data["quantity"]: raise serializers.ValidationError({"quantity":f"Yetersiz stok. Mevcut: {p.stock}"})
  cost=Purchase.objects.filter(product=p).aggregate(quantity=Sum("quantity"),value=Sum("price_total"))
  unit_cost=(cost["value"] / cost["quantity"]).quantize(Decimal("0.01")) if cost["quantity"] else Decimal("0.00")
  obj=Sale.objects.create(user=self.context["request"].user,unit_cost=unit_cost,**data)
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
from django.db.models import Sum

class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["id", "sale", "product_name", "quantity", "unit_price", "line_total"]
        read_only_fields = fields


class InvoiceSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(required=False, allow_blank=True, max_length=180)
    sale_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), write_only=True, allow_empty=False)
    lines = InvoiceLineSerializer(many=True, read_only=True)
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.all(), allow_null=True, required=False)
    total_amount = serializers.DecimalField(max_digits=14, decimal_places=2, read_only=True)
    paid_amount = serializers.SerializerMethodField()
    returned_amount = serializers.SerializerMethodField()
    outstanding_amount = serializers.SerializerMethodField()

    def get_paid_amount(self, obj):
        return obj.payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    def get_returned_amount(self, obj):
        return obj.lines.aggregate(total=Sum("returns__return_total"))["total"] or Decimal("0.00")

    def get_outstanding_amount(self, obj):
        if obj.status == Invoice.Status.CANCELLED:
            return Decimal("0.00")
        return max(Decimal("0.00"), obj.total_amount - self.get_paid_amount(obj) - self.get_returned_amount(obj))
    created_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Invoice
        fields = ["id", "invoice_number", "customer", "customer_name", "tax_number", "customer_address",
                  "status", "issued_at", "cancelled_at", "created_by", "sale_ids", "lines", "total_amount",
                  "paid_amount", "returned_amount", "outstanding_amount"]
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
        customer = validated_data.get("customer")
        if customer:
            validated_data["customer_name"] = customer.name
            validated_data["tax_number"] = validated_data.get("tax_number") or customer.tax_number
            validated_data["customer_address"] = validated_data.get("customer_address") or customer.address
        if not validated_data.get("customer_name"):
            raise serializers.ValidationError({"customer_name": "Müşteri adı zorunludur."})
        invoice = Invoice.objects.create(created_by=self.context["request"].user, **validated_data)
        InvoiceLine.objects.bulk_create([
            InvoiceLine(invoice=invoice, sale=sale, product_name=sale.product.name,
                        quantity=sale.quantity, unit_price=sale.price, line_total=sale.price_total)
            for sale in locked_sales
        ])
        return invoice


class CustomerSerializer(serializers.ModelSerializer):
    invoice_count = serializers.SerializerMethodField()
    balance = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = ["id", "name", "tax_number", "phone", "email", "address", "notes",
                  "invoice_count", "balance", "created", "updated"]
        read_only_fields = ["created", "updated", "invoice_count", "balance"]

    def get_invoice_count(self, obj):
        return obj.invoices.filter(status=Invoice.Status.ISSUED).count()

    def get_balance(self, obj):
        total_invoiced = sum((invoice.total_amount for invoice in obj.invoices.filter(status=Invoice.Status.ISSUED)), Decimal("0.00"))
        total_paid = Payment.objects.filter(invoice__customer=obj, invoice__status=Invoice.Status.ISSUED).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        total_returned = SalesReturn.objects.filter(invoice_line__invoice__customer=obj, invoice_line__invoice__status=Invoice.Status.ISSUED).aggregate(total=Sum("return_total"))["total"] or Decimal("0.00")
        return total_invoiced - total_paid - total_returned


class PaymentSerializer(serializers.ModelSerializer):
    invoice_number = serializers.CharField(source="invoice.invoice_number", read_only=True)
    customer_name = serializers.CharField(source="invoice.customer_name", read_only=True)
    received_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "invoice", "invoice_number", "customer_name", "amount", "method",
                  "reference", "note", "received_by", "created"]
        read_only_fields = ["received_by", "created"]

    @transaction.atomic
    def create(self, validated_data):
        invoice = Invoice.objects.select_for_update().get(pk=validated_data["invoice"].pk)
        if invoice.status != Invoice.Status.ISSUED:
            raise serializers.ValidationError({"invoice": "İptal edilmiş faturaya tahsilat girilemez."})
        paid = Payment.objects.filter(invoice=invoice).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        returned = SalesReturn.objects.filter(invoice_line__invoice=invoice).aggregate(total=Sum("return_total"))["total"] or Decimal("0.00")
        outstanding = invoice.total_amount - paid - returned
        if validated_data["amount"] > outstanding:
            raise serializers.ValidationError({"amount": f"Tahsilat kalan borcu aşamaz. Kalan: {outstanding:.2f}"})
        return Payment.objects.create(received_by=self.context["request"].user, **validated_data)


class SalesReturnSerializer(serializers.ModelSerializer):
    sale_id = serializers.PrimaryKeyRelatedField(source="sale", queryset=Sale.objects.all(), write_only=True)
    product = serializers.CharField(source="sale.product.name", read_only=True)
    sale_quantity = serializers.IntegerField(source="sale.quantity", read_only=True)
    processed_by = serializers.StringRelatedField(read_only=True)

    class Meta:
        model = SalesReturn
        fields = ["id", "sale_id", "product", "sale_quantity", "product_name", "quantity",
                  "unit_price", "return_total", "reason", "processed_by", "created"]
        read_only_fields = ["product_name", "unit_price", "return_total", "processed_by", "created"]

    @transaction.atomic
    def create(self, validated_data):
        from .models import Product
        sale = Sale.objects.select_for_update().select_related("product").get(pk=validated_data["sale"].pk)
        already_returned = SalesReturn.objects.filter(sale=sale).aggregate(total=Sum("quantity"))["total"] or 0
        quantity = validated_data["quantity"]
        if already_returned + quantity > sale.quantity:
            raise serializers.ValidationError({"quantity": f"İade edilebilir miktar: {sale.quantity - already_returned}"})
        invoice_line = InvoiceLine.objects.filter(sale=sale).select_related("invoice").first()
        if invoice_line and invoice_line.invoice.status == Invoice.Status.CANCELLED:
            raise serializers.ValidationError({"sale_id": "İptal edilmiş faturaya bağlı satış için iade kaydı açılamaz."})
        unit_price = invoice_line.unit_price if invoice_line else sale.price
        product = Product.objects.select_for_update().get(pk=sale.product_id)
        product.stock += quantity
        product.save(update_fields=["stock", "updated"])
        validated_data.pop("sale", None)
        validated_data.pop("quantity", None)
        return SalesReturn.objects.create(
            sale=sale, invoice_line=invoice_line, product_name=sale.product.name,
            quantity=quantity, unit_price=unit_price, return_total=unit_price * quantity,
            processed_by=self.context["request"].user, **validated_data
        )


class ExpenseSerializer(serializers.ModelSerializer):
    recorded_by = serializers.StringRelatedField(read_only=True)
    category_label = serializers.CharField(source="get_category_display", read_only=True)
    payment_method_label = serializers.CharField(source="get_payment_method_display", read_only=True)

    class Meta:
        model = Expense
        fields = ["id", "title", "category", "category_label", "amount", "expense_date",
                  "vendor", "payment_method", "payment_method_label", "reference", "note",
                  "recorded_by", "created", "updated"]
        read_only_fields = ["recorded_by", "created", "updated"]

    def create(self, validated_data):
        return Expense.objects.create(recorded_by=self.context["request"].user, **validated_data)


class SupplierPaymentSerializer(serializers.ModelSerializer):
    firm_name = serializers.CharField(source="purchase.firm.name", read_only=True)
    product_name = serializers.CharField(source="purchase.product.name", read_only=True)
    purchase_total = serializers.DecimalField(source="purchase.price_total", max_digits=14, decimal_places=2, read_only=True)
    paid_by = serializers.StringRelatedField(read_only=True)
    method_label = serializers.CharField(source="get_method_display", read_only=True)

    class Meta:
        model = SupplierPayment
        fields = ["id", "purchase", "firm_name", "product_name", "purchase_total",
                  "amount", "method", "method_label", "reference", "paid_by", "created"]
        read_only_fields = ["paid_by", "created"]

    @transaction.atomic
    def create(self, validated_data):
        purchase = Purchase.objects.select_for_update().get(pk=validated_data["purchase"].pk)
        paid = purchase.supplier_payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        outstanding = purchase.price_total - paid
        if validated_data["amount"] > outstanding:
            raise serializers.ValidationError({"amount": f"Ödeme kalan borcu aşamaz. Kalan: {outstanding:.2f}"})
        return SupplierPayment.objects.create(paid_by=self.context["request"].user, **validated_data)
