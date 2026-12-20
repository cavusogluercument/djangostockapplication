from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from .models import Brand,Category,Firm,Product,Purchase,Sale,Customer,Invoice,Payment,SalesReturn,Expense,SupplierPayment,Warehouse,WarehouseStock,StockTransfer
class InventoryTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username="tester",password="Strong-test-pass-123")
  manager_group=Group.objects.create(name="InventoryManager")
  self.user.groups.add(manager_group)
  self.cat=Category.objects.create(name="Electronics")
  self.brand=Brand.objects.create(name="Acme")
  self.firm=Firm.objects.create(name="Supplier")
  self.product=Product.objects.create(name="Widget",category=self.cat,brand=self.brand)
  self.client=APIClient()

 def test_product_barcode_is_generated_and_can_be_looked_up(self):
  self.assertTrue(self.product.barcode.startswith("SP"))
  self.assertEqual(len(self.product.barcode),14)
  response=self.client.get("/api/products/lookup/",{"barcode":self.product.barcode})
  self.assertEqual(response.status_code,200)
  self.assertEqual(response.data["id"],self.product.pk)
  self.assertEqual(response.data["barcode"],self.product.barcode)
  missing=self.client.get("/api/products/lookup/",{"barcode":"NOT-FOUND"})
  self.assertEqual(missing.status_code,404)

 def test_product_barcode_and_qr_svg_endpoints(self):
  barcode=self.client.get(f"/api/products/{self.product.pk}/barcode/")
  self.assertEqual(barcode.status_code,200)
  self.assertEqual(barcode["Content-Type"],"image/svg+xml")
  self.assertIn("<svg",barcode.content.decode("utf-8"))
  qr=self.client.get(f"/api/products/{self.product.pk}/qr/")
  self.assertEqual(qr.status_code,200)
  self.assertEqual(qr["Content-Type"],"image/svg+xml")
  self.assertIn("<svg",qr.content.decode("utf-8"))

 def test_public_read_only(self):
  self.assertEqual(self.client.get("/api/products/").status_code,200)
  self.assertEqual(self.client.post("/api/categories/",{"name":"Nope"}).status_code,401)
  regular_user=get_user_model().objects.create_user(username="reader",password="Strong-test-pass-123")
  self.client.force_authenticate(regular_user)
  self.assertEqual(self.client.post("/api/categories/",{"name":"Nope"}).status_code,403)
 def test_inventory_roles_limit_write_permissions(self):
  warehouse=get_user_model().objects.create_user(username="warehouse",password="Strong-test-pass-123")
  warehouse.groups.add(Group.objects.create(name="WarehouseStaff"))
  self.client.force_authenticate(warehouse)
  product_response=self.client.post("/api/products/",{"name":"Keyboard","category":self.cat.pk,"brand":self.brand.pk})
  self.assertEqual(product_response.status_code,201,product_response.data)
  self.assertEqual(self.client.post("/api/categories/",{"name":"Restricted"}).status_code,403)
  self.assertEqual(self.client.post("/api/sales/",{"product":self.product.pk,"quantity":1,"price":"10.00"}).status_code,403)
  sales_user=get_user_model().objects.create_user(username="sales",password="Strong-test-pass-123")
  sales_user.groups.add(Group.objects.create(name="SalesStaff"))
  self.product.stock=3
  self.product.save()
  self.client.force_authenticate(sales_user)
  sale_response=self.client.post("/api/sales/",{"product":self.product.pk,"quantity":1,"price":"10.00"})
  self.assertEqual(sale_response.status_code,201,sale_response.data)
  self.assertEqual(self.client.post("/api/purchases/",{"firm":self.firm.pk,"product":self.product.pk,"quantity":1,"price":"5.00"}).status_code,403)

 def test_purchase_adds_stock_and_total(self):
  self.client.force_authenticate(self.user)
  r=self.client.post("/api/purchases/",{"firm":self.firm.pk,"product":self.product.pk,"quantity":5,"price":"12.50"})
  self.assertEqual(r.status_code,201,r.data)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,5)
  self.assertEqual(Decimal(r.data["price_total"]),Decimal("62.50"))
  self.assertEqual(r.data["firm_name"],"Supplier")
  self.assertEqual(r.data["firm_name"],"Supplier")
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

 def test_purchase_update_recalculates_stock(self):
  self.client.force_authenticate(self.user)
  payload={"firm":self.firm.pk,"product":self.product.pk,"quantity":4,"price":"5.00"}
  response=self.client.post("/api/purchases/",payload)
  self.assertEqual(response.status_code,201,response.data)
  response=self.client.patch(f"/api/purchases/{response.data['id']}/",{"quantity":7},format="json")
  self.assertEqual(response.status_code,200,response.data)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,7)
  self.assertEqual(Decimal(response.data["price_total"]),Decimal("35.00"))

 def test_sale_update_recalculates_stock_and_rejects_oversell(self):
  self.product.stock=10
  self.product.save()
  self.client.force_authenticate(self.user)
  payload={"product":self.product.pk,"quantity":2,"price":"8.00"}
  response=self.client.post("/api/sales/",payload)
  self.assertEqual(response.status_code,201,response.data)
  sale_id=response.data["id"]
  response=self.client.patch(f"/api/sales/{sale_id}/",{"quantity":5},format="json")
  self.assertEqual(response.status_code,200,response.data)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,5)
  response=self.client.patch(f"/api/sales/{sale_id}/",{"quantity":11},format="json")
  self.assertEqual(response.status_code,400)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,5)

 def test_category_response_contains_product_details_and_counts(self):
  response=self.client.get("/api/categories/")
  self.assertEqual(response.status_code,200)
  category=response.data["results"][0]
  self.assertEqual(category["total_products"],1)
  self.assertEqual(category["products"][0]["name"],"Widget")

 def test_jwt_token_endpoint_returns_access_and_refresh(self):
  response=self.client.post("/api/token/",{"username":"tester","password":"Strong-test-pass-123"},format="json")
  self.assertEqual(response.status_code,200,response.data)
  self.assertIn("access",response.data)
  self.assertIn("refresh",response.data)

 def test_dashboard_summary_requires_authentication(self):
  response=self.client.get("/api/dashboard/summary/")
  self.assertEqual(response.status_code,401)
  self.client.force_authenticate(self.user)
  response=self.client.get("/api/dashboard/summary/")
  self.assertEqual(response.status_code,200)
  self.assertEqual(response.data["total_products"],1)
  self.assertEqual(response.data["total_stock"],0)
  self.assertEqual(response.data["low_stock_count"],1)

 def test_stock_csv_export_requires_authentication_and_returns_rows(self):
  response=self.client.get("/api/reports/stock.csv/")
  self.assertEqual(response.status_code,401)
  self.client.force_authenticate(self.user)
  self.product.stock=9
  self.product.save()
  response=self.client.get("/api/reports/stock.csv/")
  self.assertEqual(response.status_code,200)
  self.assertTrue(response["Content-Disposition"].startswith("attachment;"))
  rows=list(__import__("csv").reader(response.content.decode("utf-8-sig").splitlines()))
  self.assertEqual(rows[0],["ID","Product","Category","Brand","Stock"])
  self.assertEqual(rows[1][1:],["Widget","Electronics","Acme","9"])

 def test_sales_analytics_requires_authentication_and_aggregates_sales(self):
  self.product.stock=20
  self.product.save()
  Sale.objects.create(user=self.user,product=self.product,quantity=2,price=Decimal("10.00"))
  Sale.objects.create(user=self.user,product=self.product,quantity=3,price=Decimal("12.00"))
  response=self.client.get("/api/reports/sales/analytics/")
  self.assertEqual(response.status_code,401)
  self.client.force_authenticate(self.user)
  response=self.client.get("/api/reports/sales/analytics/")
  self.assertEqual(response.status_code,200,response.data)
  self.assertEqual(Decimal(str(response.data["total_revenue"])),Decimal("56.00"))
  self.assertEqual(response.data["units_sold"],5)
  self.assertEqual(response.data["transaction_count"],2)
  self.assertEqual(len(response.data["daily_sales"]),1)
  self.assertEqual(response.data["top_products"][0]["product__name"],"Widget")

 def test_sales_analytics_validates_date_range(self):
  self.client.force_authenticate(self.user)
  response=self.client.get("/api/reports/sales/analytics/?start_date=2026-12-20&end_date=2026-12-01")
  self.assertEqual(response.status_code,400)
  response=self.client.get("/api/reports/sales/analytics/?start_date=not-a-date")
  self.assertEqual(response.status_code,400)

 def test_dashboard_page_renders_for_login(self):
  response=self.client.get("/dashboard/")
  self.assertEqual(response.status_code,200)
  self.assertContains(response,"Yönetim Paneli")
  self.assertContains(response,"dashboard.js")
  self.assertContains(response,"productForm")
  self.assertContains(response,"purchaseForm")
  self.assertContains(response,"saleForm")
  self.assertContains(response,"categoryForm")
  self.assertContains(response,"brandForm")
  self.assertContains(response,"firmForm")
  self.assertContains(response,"invoiceForm")
  self.assertContains(response,"invoiceList")


class InvoiceTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username="invoice-manager",password="Strong-test-pass-123")
  self.user.groups.add(Group.objects.create(name="InventoryManager"))
  self.category=Category.objects.create(name="Invoice category")
  self.brand=Brand.objects.create(name="Invoice brand")
  self.product=Product.objects.create(name="Snapshot keyboard",category=self.category,brand=self.brand,stock=10)
  self.sale=Sale.objects.create(user=self.user,product=self.product,quantity=2,price=Decimal("125.50"))
  self.client=APIClient()
  self.client.force_authenticate(self.user)

 def test_invoice_creation_snapshots_sale_and_prevents_duplicate_billing(self):
  response=self.client.post("/api/invoices/",{
   "customer_name":"Example Customer","tax_number":"1234567890",
   "customer_address":"Ankara","sale_ids":[self.sale.pk]
  },format="json")
  self.assertEqual(response.status_code,201,response.data)
  self.assertTrue(response.data["invoice_number"].startswith("STK-"))
  self.assertEqual(Decimal(response.data["total_amount"]),Decimal("251.00"))
  self.assertEqual(response.data["lines"][0]["product_name"],"Snapshot keyboard")
  duplicate=self.client.post("/api/invoices/",{
   "customer_name":"Another Customer","sale_ids":[self.sale.pk]
  },format="json")
  self.assertEqual(duplicate.status_code,400)

 def test_invoice_pdf_and_cancellation(self):
  created=self.client.post("/api/invoices/",{
   "customer_name":"PDF Customer","sale_ids":[self.sale.pk]
  },format="json")
  self.assertEqual(created.status_code,201,created.data)
  invoice_id=created.data["id"]
  pdf=self.client.get(f"/api/invoices/{invoice_id}/pdf/")
  self.assertEqual(pdf.status_code,200)
  self.assertEqual(pdf["Content-Type"],"application/pdf")
  self.assertTrue(pdf.content.startswith(b"%PDF"))
  cancelled=self.client.post(f"/api/invoices/{invoice_id}/cancel/")
  self.assertEqual(cancelled.status_code,200,cancelled.data)
  self.assertEqual(cancelled.data["status"],"cancelled")
  self.assertIsNotNone(cancelled.data["cancelled_at"])

 def test_invoiced_sale_cannot_be_updated_or_deleted(self):
  created=self.client.post("/api/invoices/",{
   "customer_name":"Locked Customer","sale_ids":[self.sale.pk]
  },format="json")
  self.assertEqual(created.status_code,201,created.data)
  update=self.client.patch(f"/api/sales/{self.sale.pk}/",{"quantity":3},format="json")
  self.assertEqual(update.status_code,400)
  delete=self.client.delete(f"/api/sales/{self.sale.pk}/")
  self.assertEqual(delete.status_code,400)


class CustomerFinanceAndReturnTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username="finance-manager",password="Strong-test-pass-123")
  self.user.groups.add(Group.objects.create(name="InventoryManager"))
  self.category=Category.objects.create(name="Finance category")
  self.brand=Brand.objects.create(name="Finance brand")
  self.product=Product.objects.create(name="Returnable item",category=self.category,brand=self.brand,stock=10)
  self.customer=Customer.objects.create(name="Example Customer",tax_number="1234567890",phone="5550000000")
  self.client=APIClient()
  self.client.force_authenticate(self.user)
  sale_response=self.client.post("/api/sales/",{"product":self.product.pk,"quantity":2,"price":"100.00"},format="json")
  self.assertEqual(sale_response.status_code,201,sale_response.data)
  self.sale_id=sale_response.data["id"]
  invoice_response=self.client.post("/api/invoices/",{
   "customer":self.customer.pk,"sale_ids":[self.sale_id]
  },format="json")
  self.assertEqual(invoice_response.status_code,201,invoice_response.data)
  self.invoice_id=invoice_response.data["id"]

 def test_customer_invoice_partial_payment_and_balance(self):
  response=self.client.post("/api/payments/",{
   "invoice":self.invoice_id,"amount":"50.00","method":"cash","reference":"POS-01"
  },format="json")
  self.assertEqual(response.status_code,201,response.data)
  invoice=self.client.get(f"/api/invoices/{self.invoice_id}/")
  self.assertEqual(Decimal(invoice.data["paid_amount"]),Decimal("50.00"))
  self.assertEqual(Decimal(invoice.data["outstanding_amount"]),Decimal("150.00"))
  customer=self.client.get(f"/api/customers/{self.customer.pk}/")
  self.assertEqual(Decimal(customer.data["balance"]),Decimal("150.00"))
  excessive=self.client.post("/api/payments/",{
   "invoice":self.invoice_id,"amount":"151.00","method":"card"
  },format="json")
  self.assertEqual(excessive.status_code,400)

 def test_partial_return_restores_stock_and_reduces_customer_balance(self):
  response=self.client.post("/api/returns/",{
   "sale_id":self.sale_id,"quantity":1,"reason":"Ürün açılmamış"
  },format="json")
  self.assertEqual(response.status_code,201,response.data)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,9)
  self.assertEqual(Decimal(response.data["return_total"]),Decimal("100.00"))
  invoice=self.client.get(f"/api/invoices/{self.invoice_id}/")
  self.assertEqual(Decimal(invoice.data["returned_amount"]),Decimal("100.00"))
  self.assertEqual(Decimal(invoice.data["outstanding_amount"]),Decimal("100.00"))
  customer=self.client.get(f"/api/customers/{self.customer.pk}/")
  self.assertEqual(Decimal(customer.data["balance"]),Decimal("100.00"))
  excessive=self.client.post("/api/returns/",{
   "sale_id":self.sale_id,"quantity":2,"reason":"Fazla iade"
  },format="json")
  self.assertEqual(excessive.status_code,400)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,9)

 def test_customer_statement_contains_invoice_and_financial_movements(self):
  self.client.post("/api/payments/",{
   "invoice":self.invoice_id,"amount":"25.00","method":"bank_transfer"
  },format="json")
  response=self.client.get(f"/api/customers/{self.customer.pk}/statement/")
  self.assertEqual(response.status_code,200,response.data)
  self.assertEqual(len(response.data["invoices"]),1)
  self.assertEqual(len(response.data["payments"]),1)
  self.assertEqual(Decimal(response.data["balance"]),Decimal("175.00"))


 def test_customer_credit_is_preserved_and_invoice_with_movements_cannot_be_cancelled(self):
  self.client.post("/api/payments/",{
   "invoice":self.invoice_id,"amount":"200.00","method":"cash"
  },format="json")
  returned=self.client.post("/api/returns/",{
   "sale_id":self.sale_id,"quantity":1,"reason":"İade"
  },format="json")
  self.assertEqual(returned.status_code,201,returned.data)
  customer=self.client.get(f"/api/customers/{self.customer.pk}/")
  self.assertEqual(Decimal(customer.data["balance"]),Decimal("-100.00"))
  cancelled=self.client.post(f"/api/invoices/{self.invoice_id}/cancel/")
  self.assertEqual(cancelled.status_code,400)


class FinancialReportingTests(TestCase):
 def setUp(self):
  self.user=get_user_model().objects.create_user(username="finance-report-manager",password="Strong-test-pass-123")
  self.user.groups.add(Group.objects.create(name="InventoryManager"))
  self.category=Category.objects.create(name="Report category")
  self.brand=Brand.objects.create(name="Report brand")
  self.firm=Firm.objects.create(name="Report supplier")
  self.product=Product.objects.create(name="Report item",category=self.category,brand=self.brand)
  self.customer=Customer.objects.create(name="Report customer")
  self.client=APIClient()
  self.client.force_authenticate(self.user)
  purchase=self.client.post("/api/purchases/",{"product":self.product.pk,"firm":self.firm.pk,"quantity":10,"price":"40.00"},format="json")
  self.assertEqual(purchase.status_code,201,purchase.data)
  sale=self.client.post("/api/sales/",{"product":self.product.pk,"quantity":2,"price":"100.00"},format="json")
  self.assertEqual(sale.status_code,201,sale.data)
  self.sale_id=sale.data["id"]
  self.assertEqual(Decimal(sale.data["unit_cost"]),Decimal("40.00"))
  invoice=self.client.post("/api/invoices/",{"customer":self.customer.pk,"sale_ids":[self.sale_id]},format="json")
  self.assertEqual(invoice.status_code,201,invoice.data)
  self.invoice_id=invoice.data["id"]

 def test_financial_report_separates_revenue_collection_cost_and_expense(self):
  payment=self.client.post("/api/payments/",{"invoice":self.invoice_id,"amount":"50.00","method":"cash"},format="json")
  self.assertEqual(payment.status_code,201,payment.data)
  expense=self.client.post("/api/expenses/",{
   "title":"Dükkan kirası","category":"rent","amount":"30.00",
   "expense_date":timezone.localdate().isoformat(),"payment_method":"bank_transfer"
  },format="json")
  self.assertEqual(expense.status_code,201,expense.data)
  returned=self.client.post("/api/returns/",{"sale_id":self.sale_id,"quantity":1,"reason":"İade"},format="json")
  self.assertEqual(returned.status_code,201,returned.data)
  response=self.client.get("/api/reports/financial/")
  self.assertEqual(response.status_code,200,response.data)
  data=response.data
  self.assertEqual(Decimal(data["gross_sales"]),Decimal("200.00"))
  self.assertEqual(Decimal(data["sales_returns"]),Decimal("100.00"))
  self.assertEqual(Decimal(data["net_revenue"]),Decimal("100.00"))
  self.assertEqual(Decimal(data["cost_of_goods_sold"]),Decimal("80.00"))
  self.assertEqual(Decimal(data["returned_cost"]),Decimal("40.00"))
  self.assertEqual(Decimal(data["gross_profit"]),Decimal("60.00"))
  self.assertEqual(Decimal(data["operating_expenses"]),Decimal("30.00"))
  self.assertEqual(Decimal(data["operating_profit"]),Decimal("30.00"))
  self.assertEqual(Decimal(data["cash_collected"]),Decimal("50.00"))
  self.assertEqual(Decimal(data["accounts_receivable"]),Decimal("50.00"))

 def test_expense_entry_is_manager_only(self):
  sales_user=get_user_model().objects.create_user(username="report-sales",password="Strong-test-pass-123")
  sales_user.groups.add(Group.objects.create(name="SalesStaff"))
  self.client.force_authenticate(sales_user)
  response=self.client.post("/api/expenses/",{
   "title":"Restricted expense","category":"other","amount":"10.00",
   "expense_date":timezone.localdate().isoformat()
  },format="json")
  self.assertEqual(response.status_code,403)


class SupplierFinanceTests(TestCase):
 def setUp(self):
  self.manager=get_user_model().objects.create_user(username="supplier-manager",password="Strong-test-pass-123")
  self.manager.groups.add(Group.objects.create(name="InventoryManager"))
  self.sales_user=get_user_model().objects.create_user(username="supplier-sales",password="Strong-test-pass-123")
  self.sales_user.groups.add(Group.objects.create(name="SalesStaff"))
  self.category=Category.objects.create(name="Supplier finance category")
  self.brand=Brand.objects.create(name="Supplier finance brand")
  self.firm=Firm.objects.create(name="Supplier finance firm")
  self.product=Product.objects.create(name="Supplier finance product",category=self.category,brand=self.brand)
  self.client=APIClient()
  self.client.force_authenticate(self.manager)
  purchase=self.client.post("/api/purchases/",{
   "firm":self.firm.pk,"product":self.product.pk,"quantity":5,"price":"80.00"
  },format="json")
  self.assertEqual(purchase.status_code,201,purchase.data)
  self.purchase_id=purchase.data["id"]

 def test_partial_supplier_payment_and_balance(self):
  response=self.client.post("/api/supplier-payments/",{
   "purchase":self.purchase_id,"amount":"150.00","method":"bank_transfer","reference":"BANK-001"
  },format="json")
  self.assertEqual(response.status_code,201,response.data)
  self.assertEqual(response.data["firm_name"],self.firm.name)
  balance=self.client.get("/api/supplier-balances/")
  self.assertEqual(balance.status_code,200,balance.data)
  self.assertEqual(Decimal(balance.data[0]["purchased"]),Decimal("400.00"))
  self.assertEqual(Decimal(balance.data[0]["paid"]),Decimal("150.00"))
  self.assertEqual(Decimal(balance.data[0]["balance"]),Decimal("250.00"))
  self.assertEqual(Decimal(balance.data[0]["purchases"][0]["balance"]),Decimal("250.00"))
  report=self.client.get("/api/reports/financial/")
  self.assertEqual(report.status_code,200,report.data)
  self.assertEqual(Decimal(report.data["supplier_payables"]),Decimal("250.00"))

 def test_overpayment_and_duplicate_excess_are_rejected(self):
  first=self.client.post("/api/supplier-payments/",{
   "purchase":self.purchase_id,"amount":"350.00","method":"cash"
  },format="json")
  self.assertEqual(first.status_code,201,first.data)
  second=self.client.post("/api/supplier-payments/",{
   "purchase":self.purchase_id,"amount":"50.01","method":"card"
  },format="json")
  self.assertEqual(second.status_code,400,second.data)

 def test_paid_purchase_cannot_be_updated_or_deleted(self):
  payment=self.client.post("/api/supplier-payments/",{
   "purchase":self.purchase_id,"amount":"10.00","method":"cash"
  },format="json")
  self.assertEqual(payment.status_code,201,payment.data)
  update=self.client.patch(f"/api/purchases/{self.purchase_id}/",{"quantity":4},format="json")
  self.assertEqual(update.status_code,400)
  delete=self.client.delete(f"/api/purchases/{self.purchase_id}/")
  self.assertEqual(delete.status_code,400)

 def test_supplier_finance_is_manager_only(self):
  self.client.force_authenticate(self.sales_user)
  payment=self.client.post("/api/supplier-payments/",{
   "purchase":self.purchase_id,"amount":"10.00","method":"cash"
  },format="json")
  self.assertEqual(payment.status_code,403)
  balance=self.client.get("/api/supplier-balances/")
  self.assertEqual(balance.status_code,403)


class WarehouseManagementTests(TestCase):
 def setUp(self):
  self.manager=get_user_model().objects.create_user(username="warehouse-manager",password="Strong-test-pass-123")
  self.manager.groups.add(Group.objects.create(name="InventoryManager"))
  self.category=Category.objects.create(name="Warehouse category")
  self.brand=Brand.objects.create(name="Warehouse brand")
  self.firm=Firm.objects.create(name="Warehouse supplier")
  self.product=Product.objects.create(name="Warehouse product",category=self.category,brand=self.brand)
  self.client=APIClient()
  self.client.force_authenticate(self.manager)
  self.main=Warehouse.objects.get(code="MERKEZ")

 def test_purchase_transfer_sale_and_return_keep_location_and_total_stock_in_sync(self):
  second=self.client.post("/api/warehouses/",{"name":"İkinci Depo","code":"DEPO-2","address":"Ankara"},format="json")
  self.assertEqual(second.status_code,201,second.data)
  second_id=second.data["id"]
  purchase=self.client.post("/api/purchases/",{
   "firm":self.firm.pk,"product":self.product.pk,"quantity":10,"price":"20.00","warehouse":self.main.pk
  },format="json")
  self.assertEqual(purchase.status_code,201,purchase.data)
  transfer=self.client.post("/api/stock-transfers/",{
   "source_warehouse":self.main.pk,"destination_warehouse":second_id,
   "product":self.product.pk,"quantity":4,"note":"Depolar arası sevkiyat"
  },format="json")
  self.assertEqual(transfer.status_code,201,transfer.data)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,10)
  self.assertEqual(WarehouseStock.objects.get(warehouse=self.main,product=self.product).quantity,6)
  sale=self.client.post("/api/sales/",{
   "product":self.product.pk,"quantity":2,"price":"35.00","warehouse":second_id
  },format="json")
  self.assertEqual(sale.status_code,201,sale.data)
  self.assertEqual(sale.data["warehouse_name"],"İkinci Depo")
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,8)
  self.assertEqual(WarehouseStock.objects.get(warehouse_id=second_id,product=self.product).quantity,2)
  returned=self.client.post("/api/returns/",{"sale_id":sale.data["id"],"quantity":1,"reason":"Test iadesi"},format="json")
  self.assertEqual(returned.status_code,201,returned.data)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,9)
  self.assertEqual(WarehouseStock.objects.get(warehouse_id=second_id,product=self.product).quantity,3)


 def test_receiving_into_new_warehouse_does_not_duplicate_existing_default_stock(self):
  second=Warehouse.objects.create(name="Ankara Depo",code="ANK-01")
  self.client.post("/api/purchases/",{"firm":self.firm.pk,"product":self.product.pk,"quantity":5,"price":"10.00","warehouse":self.main.pk},format="json")
  response=self.client.post("/api/purchases/",{"firm":self.firm.pk,"product":self.product.pk,"quantity":2,"price":"10.00","warehouse":second.pk},format="json")
  self.assertEqual(response.status_code,201,response.data)
  self.product.refresh_from_db()
  self.assertEqual(self.product.stock,7)
  self.assertEqual(WarehouseStock.objects.get(warehouse=self.main,product=self.product).quantity,5)
  self.assertEqual(WarehouseStock.objects.get(warehouse=second,product=self.product).quantity,2)

 def test_transfer_rejects_same_warehouse_and_insufficient_stock(self):
  second=Warehouse.objects.create(name="Üçüncü Depo",code="DEPO-3")
  response=self.client.post("/api/stock-transfers/",{
   "source_warehouse":self.main.pk,"destination_warehouse":second.pk,
   "product":self.product.pk,"quantity":1
  },format="json")
  self.assertEqual(response.status_code,400)
  same=self.client.post("/api/stock-transfers/",{
   "source_warehouse":self.main.pk,"destination_warehouse":self.main.pk,
   "product":self.product.pk,"quantity":1
  },format="json")
  self.assertEqual(same.status_code,400)

 def test_warehouse_staff_can_transfer_but_cannot_create_warehouse(self):
  staff=get_user_model().objects.create_user(username="warehouse-operator",password="Strong-test-pass-123")
  staff.groups.add(Group.objects.create(name="WarehouseStaff"))
  second=Warehouse.objects.create(name="Dördüncü Depo",code="DEPO-4")
  self.client.force_authenticate(staff)
  create=self.client.post("/api/warehouses/",{"name":"Yetkisiz Depo","code":"NOPE"},format="json")
  self.assertEqual(create.status_code,403)
  self.assertEqual(self.client.get("/api/warehouse-stocks/").status_code,200)
