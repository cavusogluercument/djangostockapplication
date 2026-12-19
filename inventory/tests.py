from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import Brand,Category,Firm,Product,Purchase,Sale
class InventoryTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username="tester",password="Strong-test-pass-123")
  self.cat=Category.objects.create(name="Electronics")
  self.brand=Brand.objects.create(name="Acme")
  self.firm=Firm.objects.create(name="Supplier")
  self.product=Product.objects.create(name="Widget",category=self.cat,brand=self.brand)
  self.client=APIClient()
 def test_public_read_only(self):
  self.assertEqual(self.client.get("/api/products/").status_code,200)
  self.assertEqual(self.client.post("/api/categories/",{"name":"Nope"}).status_code,403)
 def test_purchase_adds_stock_and_total(self):
  self.client.force_authenticate(self.user)
  r=self.client.post("/api/purchases/",{"firm":self.firm.pk,"product":self.product.pk,"quantity":5,"price":"12.50"})
  self.assertEqual(r.status_code,201,r.data)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,5)
  self.assertEqual(Decimal(r.data["price_total"]),Decimal("62.50"))
 def test_sale_stock_and_oversell(self):
  self.product.stock=4; self.product.save()
  self.client.force_authenticate(self.user)
  data={"product":self.product.pk,"quantity":3,"price":"10.00"}
  self.assertEqual(self.client.post("/api/sales/",data).status_code,201)
  self.product.refresh_from_db(); self.assertEqual(self.product.stock,1)
  data["quantity"]=2
  self.assertEqual(self.client.post("/api/sales/",data).status_code,400)
 def test_sale_delete_restores_stock(self):
  self.product.stock=4; self.product.save()
  sale=Sale.objects.create(user=self.user,product=self.product,quantity=2,price=Decimal("3"))
  self.product.stock=2; self.product.save()
  self.client.force_authenticate(self.user)
  self.assertEqual(self.client.delete(f"/api/sales/{sale.pk}/").status_code,204)
  self.product.refresh_from_db(); self.assertEqual(self.product.stock,4)
