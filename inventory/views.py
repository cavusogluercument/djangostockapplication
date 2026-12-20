from django.db import transaction
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.http import HttpResponse
from reportlab.graphics import renderSVG
from reportlab.graphics.barcode import createBarcodeDrawing
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from .permissions import InventoryRolePermission
from rest_framework.exceptions import ValidationError
from .models import Brand,Category,Firm,Product,Purchase,Sale,Customer,Payment,SalesReturn,Invoice,InvoiceLine,Expense,Warehouse,WarehouseStock,StockTransfer,SupplierPayment
from .serializers import BrandSerializer,CategorySerializer,CategoryProductsSerializer,FirmSerializer,ProductSerializer,PurchaseSerializer,SaleSerializer,CustomerSerializer,PaymentSerializer,SalesReturnSerializer,ExpenseSerializer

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
 search_fields=["name","barcode"]
 filterset_fields=["category","brand","barcode"]
 ordering_fields=["name","stock","created"]

 @action(detail=False,methods=["get"],url_path="lookup")
 def lookup(self,request):
  barcode=request.query_params.get("barcode","").strip()
  if not barcode:
   return Response({"detail":"Barkod parametresi zorunludur."},status=400)
  product=self.get_queryset().filter(barcode__iexact=barcode).first()
  if product is None:
   return Response({"detail":"Bu barkoda ait ürün bulunamadı."},status=404)
  return Response(self.get_serializer(product).data)

 @action(detail=True,methods=["get"],url_path="barcode")
 def barcode_svg(self,request,pk=None):
  product=self.get_object()
  drawing=createBarcodeDrawing("Code128",value=product.barcode,barHeight=42,humanReadable=True)
  response=HttpResponse(renderSVG.drawToString(drawing),content_type="image/svg+xml")
  response["Content-Disposition"]=f'inline; filename="product-{product.pk}-barcode.svg"'
  return response

 @action(detail=True,methods=["get"],url_path="qr")
 def qr_svg(self,request,pk=None):
  product=self.get_object()
  widget=QrCodeWidget(product.barcode)
  bounds=widget.getBounds()
  drawing=Drawing(bounds[2]-bounds[0],bounds[3]-bounds[1])
  drawing.add(widget)
  response=HttpResponse(renderSVG.drawToString(drawing),content_type="image/svg+xml")
  response["Content-Disposition"]=f'inline; filename="product-{product.pk}-qr.svg"'
  return response

class PurchaseViewSet(viewsets.ModelViewSet):
 @transaction.atomic
 def perform_update(self,serializer):
  purchase=Purchase.objects.select_for_update().get(pk=serializer.instance.pk)
  if purchase.supplier_payments.exists(): raise ValidationError("Ödeme kaydı bulunan alış değiştirilemez.")
  serializer.save()
 queryset=Purchase.objects.select_related("user","firm","product","product__category","product__brand")
 permission_classes=[InventoryRolePermission]
 serializer_class=PurchaseSerializer
 search_fields=["firm__name"]
 filterset_fields=["firm","product"]
 ordering_fields=["created","price_total","quantity"]
 @transaction.atomic
 def perform_destroy(self,obj):
  obj=Purchase.objects.select_for_update().get(pk=obj.pk)
  if obj.supplier_payments.exists(): raise ValidationError("Ödeme kaydı bulunan alış silinemez.")
  from .models import Product
  p=Product.objects.select_for_update().get(pk=obj.product_id)
  if p.stock<obj.quantity: raise ValidationError("Bu alış silinemez; stok miktarı artık yeterli değil.")
  stock=WarehouseStock.objects.select_for_update().filter(warehouse=obj.warehouse,product=p).first()
  if stock is None or stock.quantity<obj.quantity: raise ValidationError("Bu alış silinemez; depo stok miktarı yeterli değil.")
  stock.quantity-=obj.quantity;stock.save(update_fields=["quantity","updated"])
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
 def perform_update(self,serializer):
  if InvoiceLine.objects.filter(sale=serializer.instance).exists() or SalesReturn.objects.filter(sale=serializer.instance).exists():
   raise ValidationError("Faturalanmış veya iade hareketi bulunan satış değiştirilemez.")
  serializer.save()
 @transaction.atomic
 def perform_destroy(self,obj):
  from .models import Product
  if InvoiceLine.objects.filter(sale=obj).exists() or SalesReturn.objects.filter(sale=obj).exists():
   raise ValidationError("Faturalanmış veya iade hareketi bulunan satış silinemez.")
  p=Product.objects.select_for_update().get(pk=obj.product_id)
  stock,_=WarehouseStock.objects.select_for_update().get_or_create(warehouse=obj.warehouse,product=p,defaults={"quantity":0})
  stock.quantity+=obj.quantity;stock.save(update_fields=["quantity","updated"])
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


from django.utils import timezone
from rest_framework import mixins
from rest_framework.decorators import action
from rest_framework.viewsets import GenericViewSet
from .serializers import InvoiceSerializer, SupplierPaymentSerializer, WarehouseSerializer, WarehouseStockSerializer, StockTransferSerializer, WarehouseSerializer, WarehouseStockSerializer, StockTransferSerializer


class InvoiceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, GenericViewSet):
    queryset = Invoice.objects.prefetch_related("lines").select_related("created_by")
    serializer_class = InvoiceSerializer
    permission_classes = [InventoryRolePermission]
    search_fields = ["invoice_number", "customer_name", "tax_number"]
    filterset_fields = ["status"]
    ordering_fields = ["issued_at", "invoice_number"]

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        invoice = self.get_object()
        if invoice.status == Invoice.Status.CANCELLED:
            raise ValidationError({"status": "Bu fatura zaten iptal edilmiş."})
        if invoice.payments.exists() or SalesReturn.objects.filter(invoice_line__invoice=invoice).exists():
            raise ValidationError({"status": "Tahsilat veya iade hareketi bulunan fatura iptal edilemez. Önce ters kayıt süreci uygulanmalıdır."})
        invoice.status = Invoice.Status.CANCELLED
        invoice.cancelled_at = timezone.now()
        invoice.save(update_fields=["status", "cancelled_at", "updated"])
        return Response(self.get_serializer(invoice).data)


class InvoicePDFView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        from io import BytesIO
        from django.http import HttpResponse
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_RIGHT
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

        try:
            invoice = Invoice.objects.prefetch_related("lines").get(pk=pk)
        except Invoice.DoesNotExist:
            raise ValidationError({"invoice": "Fatura bulunamadı."})

        buffer = BytesIO()
        document = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm,
                                     topMargin=18*mm, bottomMargin=18*mm)
        import os
        import reportlab
        from xml.sax.saxutils import escape
        font_dir = os.path.join(os.path.dirname(reportlab.__file__), "fonts")
        pdfmetrics.registerFont(TTFont("StockPilotVera", os.path.join(font_dir, "Vera.ttf")))
        pdfmetrics.registerFont(TTFont("StockPilotVera-Bold", os.path.join(font_dir, "VeraBd.ttf")))
        styles = getSampleStyleSheet()
        for style_name in ["Normal", "Title", "Heading2"]:
            styles[style_name].fontName = "StockPilotVera-Bold" if style_name in ["Title", "Heading2"] else "StockPilotVera"
        styles.add(ParagraphStyle(name="RightSmall", parent=styles["Normal"], alignment=TA_RIGHT, fontSize=8))
        story = [
            Paragraph("STOCKPILOT", styles["Title"]),
            Paragraph("SATIŞ FATURASI", styles["Heading2"]),
            Spacer(1, 5*mm),
            Paragraph(f"<b>Fatura No:</b> {invoice.invoice_number}", styles["Normal"]),
            Paragraph(f"<b>Tarih:</b> {invoice.issued_at.strftime('%d.%m.%Y %H:%M')}", styles["Normal"]),
            Paragraph(f"<b>Durum:</b> {invoice.get_status_display()}", styles["Normal"]),
            Spacer(1, 4*mm),
            Paragraph(f"<b>Müşteri:</b> {escape(invoice.customer_name)}", styles["Normal"]),
            Paragraph(f"<b>Vergi / T.C. No:</b> {escape(invoice.tax_number or '-')}", styles["Normal"]),
            Paragraph(f"<b>Adres:</b> {escape(invoice.customer_address or '-')}", styles["Normal"]),
            Spacer(1, 7*mm)
        ]
        rows = [["Ürün", "Adet", "Birim Fiyat", "Tutar"]]
        for line in invoice.lines.all():
            rows.append([Paragraph(escape(line.product_name), styles["Normal"]), str(line.quantity), f"{line.unit_price:.2f} TL", f"{line.line_total:.2f} TL"])
        rows.append(["", "", "GENEL TOPLAM", f"{invoice.total_amount:.2f} TL"])
        table = Table(rows, colWidths=[80*mm, 18*mm, 38*mm, 38*mm], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#24324a")),
            ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("FONTNAME", (0,0), (-1,0), "StockPilotVera-Bold"),
            ("ALIGN", (1,1), (-1,-1), "RIGHT"),
            ("GRID", (0,0), (-1,-1), 0.35, colors.HexColor("#d8dee8")),
            ("BACKGROUND", (0,-1), (-1,-1), colors.HexColor("#eef2f7")),
            ("FONTNAME", (2,-1), (-1,-1), "StockPilotVera-Bold"),
            ("FONTNAME", (0,1), (-1,-1), "StockPilotVera"),
            ("PADDING", (0,0), (-1,-1), 7),
        ]))
        story.append(table)
        paid_total = invoice.payments.aggregate(total=Sum("amount"))["total"] or 0
        returned_total = invoice.lines.aggregate(total=Sum("returns__return_total"))["total"] or 0
        outstanding_total = max(0, invoice.total_amount - paid_total - returned_total) if invoice.status == Invoice.Status.ISSUED else 0
        story.extend([
            Spacer(1, 5*mm),
            Paragraph(f"<b>Tahsil edilen:</b> {paid_total:.2f} TL", styles["Normal"]),
            Paragraph(f"<b>İade tutarı:</b> {returned_total:.2f} TL", styles["Normal"]),
            Paragraph(f"<b>Kalan bakiye:</b> {outstanding_total:.2f} TL", styles["Normal"]),
        ])
        if invoice.status == Invoice.Status.CANCELLED:
            story.extend([Spacer(1, 8*mm), Paragraph("<b>İPTAL EDİLMİŞTİR</b>", styles["Heading2"])])
        document.build(story)
        response = HttpResponse(buffer.getvalue(), content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{invoice.invoice_number}.pdf"'
        return response


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all()
    serializer_class = CustomerSerializer
    permission_classes = [InventoryRolePermission]
    search_fields = ["name", "tax_number", "phone", "email"]
    ordering_fields = ["name", "created"]

    @action(detail=True, methods=["get"])
    def statement(self, request, pk=None):
        customer = self.get_object()
        invoices = Invoice.objects.filter(customer=customer).prefetch_related("lines", "payments").order_by("-issued_at")
        payments = Payment.objects.filter(invoice__customer=customer).select_related("invoice").order_by("-created")
        returns = SalesReturn.objects.filter(invoice_line__invoice__customer=customer).select_related("invoice_line__invoice").order_by("-created")
        return Response({
            "customer": self.get_serializer(customer).data,
            "invoices": InvoiceSerializer(invoices, many=True).data,
            "payments": PaymentSerializer(payments, many=True).data,
            "returns": SalesReturnSerializer(returns, many=True).data,
            "balance": self.get_serializer(customer).data["balance"],
        })


class PaymentViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, GenericViewSet):
    queryset = Payment.objects.select_related("invoice", "received_by").all()
    serializer_class = PaymentSerializer
    permission_classes = [InventoryRolePermission]
    filterset_fields = ["invoice", "method"]
    ordering_fields = ["created", "amount"]


class SalesReturnViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, GenericViewSet):
    queryset = SalesReturn.objects.select_related("sale", "sale__product", "processed_by", "invoice_line").all()
    serializer_class = SalesReturnSerializer
    permission_classes = [InventoryRolePermission]
    filterset_fields = ["sale"]
    ordering_fields = ["created", "return_total"]


class ExpenseViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, GenericViewSet):
    queryset = Expense.objects.select_related("recorded_by").all()
    serializer_class = ExpenseSerializer
    permission_classes = [InventoryRolePermission]
    filterset_fields = ["category", "payment_method"]
    ordering_fields = ["expense_date", "amount", "created"]


class FinancialReportView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from decimal import Decimal
        start_date = request.query_params.get("start_date")
        end_date = request.query_params.get("end_date")
        try:
            if start_date:
                date.fromisoformat(start_date)
            if end_date:
                date.fromisoformat(end_date)
        except (TypeError, ValueError):
            raise DRFValidationError({"date": "Tarihleri YYYY-MM-DD biçiminde gönderin."})
        if start_date and end_date and start_date > end_date:
            raise DRFValidationError({"date": "start_date, end_date değerinden sonra olamaz."})

        sales = Sale.objects.all()
        returns = SalesReturn.objects.select_related("sale")
        expenses = Expense.objects.all()
        payments = Payment.objects.all()
        purchases = Purchase.objects.all()
        invoices = Invoice.objects.filter(status=Invoice.Status.ISSUED)

        if start_date:
            sales = sales.filter(created__date__gte=start_date)
            returns = returns.filter(created__date__gte=start_date)
            expenses = expenses.filter(expense_date__gte=start_date)
            payments = payments.filter(created__date__gte=start_date)
            purchases = purchases.filter(created__date__gte=start_date)
        if end_date:
            sales = sales.filter(created__date__lte=end_date)
            returns = returns.filter(created__date__lte=end_date)
            expenses = expenses.filter(expense_date__lte=end_date)
            payments = payments.filter(created__date__lte=end_date)
            purchases = purchases.filter(created__date__lte=end_date)

        gross_sales = sales.aggregate(total=Sum("price_total"))["total"] or Decimal("0.00")
        sales_return_total = returns.aggregate(total=Sum("return_total"))["total"] or Decimal("0.00")
        net_revenue = gross_sales - sales_return_total

        sold_cost = sum((item["unit_cost"] * item["quantity"] for item in sales.values("unit_cost", "quantity")), Decimal("0.00"))
        returned_cost = sum((item["sale__unit_cost"] * item["quantity"] for item in returns.values("sale__unit_cost", "quantity")), Decimal("0.00"))
        net_cogs = sold_cost - returned_cost
        gross_profit = net_revenue - net_cogs

        expense_total = expenses.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        operating_profit = gross_profit - expense_total
        collections = payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        purchase_total = purchases.aggregate(total=Sum("price_total"))["total"] or Decimal("0.00")
        supplier_purchase_total = Purchase.objects.aggregate(total=Sum("price_total"))["total"] or Decimal("0.00")
        supplier_paid_total = SupplierPayment.objects.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        supplier_payables = supplier_purchase_total - supplier_paid_total

        invoice_total = sum((invoice.lines.aggregate(total=Sum("line_total"))["total"] or Decimal("0.00") for invoice in invoices), Decimal("0.00"))
        paid_total = Payment.objects.filter(invoice__status=Invoice.Status.ISSUED).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        return_total = SalesReturn.objects.filter(invoice_line__invoice__status=Invoice.Status.ISSUED).aggregate(total=Sum("return_total"))["total"] or Decimal("0.00")
        accounts_receivable = invoice_total - paid_total - return_total

        expense_breakdown = []
        grouped = expenses.values("category").annotate(total=Sum("amount")).order_by("-total")
        labels = dict(Expense.Category.choices)
        for item in grouped:
            expense_breakdown.append({
                "category": item["category"],
                "label": labels.get(item["category"], item["category"]),
                "total": item["total"],
            })

        return Response({
            "filters": {"start_date": start_date, "end_date": end_date},
            "gross_sales": gross_sales,
            "sales_returns": sales_return_total,
            "net_revenue": net_revenue,
            "cost_of_goods_sold": sold_cost,
            "returned_cost": returned_cost,
            "net_cost_of_goods_sold": net_cogs,
            "gross_profit": gross_profit,
            "operating_expenses": expense_total,
            "operating_profit": operating_profit,
            "cash_collected": collections,
            "purchase_total": purchase_total,
            "supplier_payables": supplier_payables,
            "accounts_receivable": accounts_receivable,
            "expenses_by_category": expense_breakdown,
        })


from .models import SupplierPayment
from rest_framework import serializers
from rest_framework.permissions import BasePermission
from decimal import Decimal

class SupplierFinancePermission(BasePermission):
    def has_permission(self, request, view):
        user = request.user
        return bool(user.is_authenticated and (user.is_staff or user.is_superuser or user.groups.filter(name="InventoryManager").exists()))


class SupplierPaymentViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, GenericViewSet):
    queryset = SupplierPayment.objects.select_related("purchase", "paid_by")
    serializer_class = SupplierPaymentSerializer
    permission_classes = [SupplierFinancePermission]
    filterset_fields = ["purchase", "purchase__firm"]


class SupplierBalanceView(APIView):
    permission_classes = [SupplierFinancePermission]

    def get(self, request):
        rows = []
        for firm in Firm.objects.order_by("name"):
            purchased = firm.purchases.aggregate(total=Sum("price_total"))["total"] or Decimal("0")
            paid = SupplierPayment.objects.filter(purchase__firm=firm).aggregate(total=Sum("amount"))["total"] or Decimal("0")
            purchase_rows = []
            for purchase in firm.purchases.select_related("product").order_by("-created"):
                purchase_paid = purchase.supplier_payments.aggregate(total=Sum("amount"))["total"] or Decimal("0")
                purchase_rows.append({
                    "purchase": purchase.pk, "product": purchase.product.name,
                    "date": purchase.created.date(), "total": purchase.price_total,
                    "paid": purchase_paid, "balance": purchase.price_total-purchase_paid,
                })
            rows.append({"firm": firm.pk, "name": firm.name, "purchased": purchased,
                         "paid": paid, "balance": purchased-paid, "purchases": purchase_rows})
        return Response(rows)


class WarehouseViewSet(viewsets.ModelViewSet):
 queryset=Warehouse.objects.all()
 serializer_class=WarehouseSerializer
 permission_classes=[InventoryRolePermission]
 search_fields=["name","code"]
 filterset_fields=["is_active"]
 ordering_fields=["name","created"]
 @transaction.atomic
 def perform_destroy(self,obj):
  obj=Warehouse.objects.select_for_update().get(pk=obj.pk)
  if obj.code=="MERKEZ":
   raise ValidationError("Merkez Depo silinemez; gerekirse pasif duruma alın.")
  if obj.stocks.exists() or obj.purchases.exists() or obj.sales.exists() or obj.outgoing_transfers.exists() or obj.incoming_transfers.exists():
   raise ValidationError("Hareket veya stok kaydı bulunan depo silinemez; pasif duruma alın.")

class WarehouseStockViewSet(viewsets.ReadOnlyModelViewSet):
 queryset=WarehouseStock.objects.select_related("warehouse","product","product__category","product__brand")
 serializer_class=WarehouseStockSerializer
 permission_classes=[InventoryRolePermission]
 filterset_fields=["warehouse","product"]
 search_fields=["product__name","warehouse__name"]
 ordering_fields=["quantity","updated"]

class StockTransferViewSet(mixins.ListModelMixin,mixins.CreateModelMixin,GenericViewSet):
 queryset=StockTransfer.objects.select_related("source_warehouse","destination_warehouse","product","transferred_by")
 serializer_class=StockTransferSerializer
 permission_classes=[InventoryRolePermission]
 filterset_fields=["source_warehouse","destination_warehouse","product"]
 ordering_fields=["created"]
