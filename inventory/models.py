from decimal import Decimal
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum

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
 stock=models.PositiveIntegerField(default=0,editable=False)
 class Meta:
  ordering=["name"]
  constraints=[models.UniqueConstraint(fields=["name","brand"],name="unique_product_name_per_brand")]
 def __str__(self): return f"{self.name} ({self.brand})"

class Purchase(Stamp):
 user=models.ForeignKey(settings.AUTH_USER_MODEL,related_name="purchases",on_delete=models.PROTECT)
 firm=models.ForeignKey(Firm,related_name="purchases",on_delete=models.PROTECT)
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
 quantity=models.PositiveIntegerField(validators=[MinValueValidator(1)])
 price=models.DecimalField(max_digits=12,decimal_places=2,validators=[MinValueValidator(Decimal("0.01"))])
 price_total=models.DecimalField(max_digits=14,decimal_places=2,editable=False)
 note=models.CharField(max_length=500,blank=True)
 class Meta: ordering=["-created"]
 def save(self,*args,**kwargs):
  self.price_total=self.price*self.quantity
  super().save(*args,**kwargs)
