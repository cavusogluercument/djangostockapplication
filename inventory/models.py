from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
import uuid

class Stamp(models.Model):
 created=models.DateTimeField(auto_now_add=True)
 updated=models.DateTimeField(auto_now=True)
 class Meta: abstract=True

class Category(Stamp):
 name=models.CharField(max_length=120,unique=True)
 class Meta: ordering=["name"]
 def __str__(self): return self.name
 @property
 def total_products(self): return self.products.count()
 @property
 def total_stock(self): return self.products.aggregate(n=Sum("stock"))["n"] or 0

class Brand(Stamp):
 name=models.CharField(max_length=120,unique=True)
 image=models.ImageField(upload_to="brands/",blank=True,null=True)
 def __str__(self): return self.name

class Firm(Stamp):
 name=models.CharField(max_length=180,unique=True)
 phone=models.CharField(max_length=40,blank=True)
 address=models.TextField(blank=True)
 image=models.ImageField(upload_to="firms/",blank=True,null=True)
 def __str__(self): return self.name

class Product(Stamp):
 name=models.CharField(max_length=180)
 category=models.ForeignKey(Category,related_name="products",on_delete=models.PROTECT)
 brand=models.ForeignKey(Brand,related_name="products",on_delete=models.PROTECT)
 barcode=models.CharField(max_length=32,unique=True,blank=True)
 stock=models.PositiveIntegerField(default=0,editable=False)
 class Meta:
  ordering=["name"]
  constraints=[models.UniqueConstraint(fields=["name","brand"],name="unique_product_name_per_brand")]
 def save(self,*args,**kwargs):
  if not self.barcode:
   self.barcode="SP"+uuid.uuid4().hex[:12].upper()
  super().save(*args,**kwargs)
 def __str__(self): return f"{self.name} ({self.brand})"


class Warehouse(Stamp):
 name=models.CharField(max_length=160,unique=True)
 code=models.CharField(max_length=30,unique=True)
 address=models.TextField(blank=True)
 is_active=models.BooleanField(default=True)
 class Meta: ordering=["name"]
 def __str__(self): return f"{self.name} ({self.code})"

def default_warehouse():
 warehouse,_=Warehouse.objects.get_or_create(name="Merkez Depo",defaults={"code":"MERKEZ"})
 return warehouse.pk

class WarehouseStock(Stamp):
 warehouse=models.ForeignKey(Warehouse,related_name="stocks",on_delete=models.PROTECT)
 product=models.ForeignKey(Product,related_name="warehouse_stocks",on_delete=models.PROTECT)
 quantity=models.PositiveIntegerField(default=0)
 class Meta:
  ordering=["warehouse__name","product__name"]
  constraints=[models.UniqueConstraint(fields=["warehouse","product"],name="unique_product_stock_per_warehouse")]
 def __str__(self): return f"{self.product} · {self.warehouse}: {self.quantity}"

class Purchase(Stamp):
 user=models.ForeignKey(settings.AUTH_USER_MODEL,related_name="purchases",on_delete=models.PROTECT)
 firm=models.ForeignKey(Firm,related_name="purchases",on_delete=models.PROTECT)
 warehouse=models.ForeignKey(Warehouse,related_name="purchases",on_delete=models.PROTECT,default=default_warehouse)
 product=models.ForeignKey(Product,related_name="purchases",on_delete=models.PROTECT)
 quantity=models.PositiveIntegerField(validators=[MinValueValidator(1)])
 price=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal("0.01"))])
 price_total=models.DecimalField(max_digits=14,decimal_places=2,editable=False)
 note=models.CharField(max_length=500,blank=True)
 class Meta: ordering=["-created"]
 def save(self,*args,**kwargs):
  self.price_total=self.price*self.quantity
  super().save(*args,**kwargs)

class Sale(Stamp):
 user=models.ForeignKey(settings.AUTH_USER_MODEL,related_name="sales",on_delete=models.PROTECT)
 product=models.ForeignKey(Product,related_name="sales",on_delete=models.PROTECT)
 warehouse=models.ForeignKey(Warehouse,related_name="sales",on_delete=models.PROTECT,default=default_warehouse)
 quantity=models.PositiveIntegerField(validators=[MinValueValidator(1)])
 price=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal("0.01"))])
 price_total=models.DecimalField(max_digits=14,decimal_places=2,editable=False)
 unit_cost=models.DecimalField(max_digits=12,decimal_places=2,default=Decimal("0.00"),editable=False)
 note=models.CharField(max_length=500,blank=True)
 class Meta: ordering=["-created"]
 def save(self,*args,**kwargs):
  self.price_total=self.price*self.quantity
  super().save(*args,**kwargs)


import uuid
from django.utils import timezone

def generate_invoice_number():
    return f"STK-{timezone.localdate():%Y%m%d}-{uuid.uuid4().hex[:8].upper()}"

class Invoice(Stamp):
    class Status(models.TextChoices):
        ISSUED = "issued", "Düzenlendi"
        CANCELLED = "cancelled", "İptal edildi"

    invoice_number = models.CharField(max_length=32, unique=True, default=generate_invoice_number, editable=False)
    customer = models.ForeignKey("Customer", related_name="invoices", null=True, blank=True, on_delete=models.PROTECT)
    customer_name = models.CharField(max_length=180)
    tax_number = models.CharField(max_length=40, blank=True)
    customer_address = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ISSUED)
    issued_at = models.DateTimeField(default=timezone.now)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="invoices", on_delete=models.PROTECT)

    class Meta:
        ordering = ["-issued_at", "-id"]

    def __str__(self):
        return self.invoice_number

    @property
    def total_amount(self):
        return self.lines.aggregate(total=Sum("line_total"))["total"] or Decimal("0.00")


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(Invoice, related_name="lines", on_delete=models.CASCADE)
    sale = models.OneToOneField(Sale, related_name="invoice_line", on_delete=models.PROTECT)
    product_name = models.CharField(max_length=180)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.product_name} x {self.quantity}"


class Customer(Stamp):
    name = models.CharField(max_length=180)
    tax_number = models.CharField(max_length=40, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    notes = models.CharField(max_length=500, blank=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name


class Payment(Stamp):
    class Method(models.TextChoices):
        CASH = "cash", "Nakit"
        BANK_TRANSFER = "bank_transfer", "Havale / EFT"
        CARD = "card", "Kredi kartı"
        OTHER = "other", "Diğer"

    invoice = models.ForeignKey(Invoice, related_name="payments", on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    method = models.CharField(max_length=20, choices=Method.choices, default=Method.CASH)
    reference = models.CharField(max_length=120, blank=True)
    note = models.CharField(max_length=500, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="received_payments", on_delete=models.PROTECT)

    class Meta:
        ordering = ["-created", "-id"]

    def __str__(self):
        return f"{self.invoice.invoice_number} · {self.amount}"


class SalesReturn(Stamp):
    sale = models.ForeignKey(Sale, related_name="returns", on_delete=models.PROTECT)
    invoice_line = models.ForeignKey(InvoiceLine, related_name="returns", null=True, blank=True, on_delete=models.PROTECT)
    product_name = models.CharField(max_length=180)
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    return_total = models.DecimalField(max_digits=14, decimal_places=2)
    reason = models.CharField(max_length=500, blank=True)
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="processed_returns", on_delete=models.PROTECT)

    class Meta:
        ordering = ["-created", "-id"]

    def __str__(self):
        return f"{self.product_name} · {self.quantity} adet"


class Expense(Stamp):
    class Category(models.TextChoices):
        RENT = "rent", "Kira"
        UTILITIES = "utilities", "Elektrik / Su / İnternet"
        PAYROLL = "payroll", "Personel"
        TRANSPORT = "transport", "Nakliye"
        MARKETING = "marketing", "Pazarlama"
        MAINTENANCE = "maintenance", "Bakım / Onarım"
        TAX = "tax", "Vergi / Harç"
        OFFICE = "office", "Ofis / Sarf"
        OTHER = "other", "Diğer"

    class PaymentMethod(models.TextChoices):
        CASH = "cash", "Nakit"
        BANK_TRANSFER = "bank_transfer", "Havale / EFT"
        CARD = "card", "Kredi kartı"
        OTHER = "other", "Diğer"

    title = models.CharField(max_length=180)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.OTHER)
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    expense_date = models.DateField()
    vendor = models.CharField(max_length=180, blank=True)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices, default=PaymentMethod.CASH)
    reference = models.CharField(max_length=120, blank=True)
    note = models.CharField(max_length=500, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="recorded_expenses", on_delete=models.PROTECT)

    class Meta:
        ordering = ["-expense_date", "-created"]

    def __str__(self):
        return f"{self.title} · {self.amount}"



class StockTransfer(Stamp):
 source_warehouse=models.ForeignKey(Warehouse,related_name="outgoing_transfers",on_delete=models.PROTECT)
 destination_warehouse=models.ForeignKey(Warehouse,related_name="incoming_transfers",on_delete=models.PROTECT)
 product=models.ForeignKey(Product,related_name="stock_transfers",on_delete=models.PROTECT)
 quantity=models.PositiveIntegerField(validators=[MinValueValidator(1)])
 note=models.CharField(max_length=500,blank=True)
 transferred_by=models.ForeignKey(settings.AUTH_USER_MODEL,related_name="stock_transfers",on_delete=models.PROTECT)
 class Meta: ordering=["-created"]
 def __str__(self): return f"{self.product}: {self.source_warehouse} → {self.destination_warehouse}"

class SupplierPayment(Stamp):
    class Method(models.TextChoices):
        CASH = "cash", "Nakit"
        BANK_TRANSFER = "bank_transfer", "Havale / EFT"
        CARD = "card", "Kredi kartı"
        OTHER = "other", "Diğer"

    purchase = models.ForeignKey(Purchase, related_name="supplier_payments", on_delete=models.PROTECT)
    method = models.CharField(max_length=20, choices=Method.choices, default=Method.BANK_TRANSFER)
    amount = models.DecimalField(max_digits=14, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))])
    reference = models.CharField(max_length=120, blank=True)
    paid_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="supplier_payments")

    class Meta:
        ordering = ["-created"]
