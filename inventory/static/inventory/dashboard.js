(() => {
  const $ = (id) => document.getElementById(id);
  let access = sessionStorage.getItem("stock_access") || "";
  let refresh = sessionStorage.getItem("stock_refresh") || "";
  let productUrl = null;
  let searchTimer = null;
  const money = (value) => new Intl.NumberFormat("tr-TR", {style:"currency",currency:"TRY",maximumFractionDigits:2}).format(Number(value || 0));
  const number = (value) => new Intl.NumberFormat("tr-TR").format(Number(value || 0));
  const today = new Date();
  $("todayLabel").textContent = new Intl.DateTimeFormat("tr-TR",{day:"numeric",month:"long",year:"numeric"}).format(today);

  function showLogin(message="") {
    $("loginPanel").classList.remove("hidden");
    $("dashboardPanel").classList.add("hidden");
    $("logoutBtn").classList.add("hidden");
    $("loginError").textContent = message;
  }
  function showDashboard() {
    $("loginPanel").classList.add("hidden");
    $("dashboardPanel").classList.remove("hidden");
    $("logoutBtn").classList.remove("hidden");
  }
  function clearSession() {
    access = ""; refresh = "";
    sessionStorage.removeItem("stock_access");
    sessionStorage.removeItem("stock_refresh");
    showLogin();
  }
  async function api(path, options={}, retry=true) {
    const headers = new Headers(options.headers || {});
    if (access) headers.set("Authorization", "Bearer " + access);
    if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type","application/json");
    const response = await fetch(path,{...options,headers});
    if (response.status === 401 && retry && refresh && path !== "/api/token/refresh/") {
      const renewed = await fetch("/api/token/refresh/",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({refresh})});
      if (renewed.ok) {
        const tokens = await renewed.json(); access = tokens.access;
        sessionStorage.setItem("stock_access",access);
        return api(path,options,false);
      }
      clearSession();
    }
    if (!response.ok) {
      let detail = "İstek tamamlanamadı ("+response.status+").";
      try { const data=await response.json(); detail=data.detail || JSON.stringify(data); } catch (_) {}
      throw new Error(detail);
    }
    return response;
  }
  async function login(event) {
    event.preventDefault();
    $("loginError").textContent = "";
    const button = $("loginForm").querySelector("button");
    button.disabled = true; button.textContent = "Giriş yapılıyor…";
    try {
      const response=await fetch("/api/token/",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username:$("username").value,password:$("password").value})});
      const data=await response.json();
      if (!response.ok) throw new Error(data.detail || "Kullanıcı adı veya şifre hatalı.");
      access=data.access; refresh=data.refresh;
      sessionStorage.setItem("stock_access",access); sessionStorage.setItem("stock_refresh",refresh);
      $("password").value="";
      showDashboard(); await Promise.all([loadAll(),loadOptions(),loadActivity(),loadInvoices(),loadCustomers(),loadFinancialReport(),loadExpenses(),loadSupplierSection(),loadWarehouseSection()]);
    } catch(error) { $("loginError").textContent=error.message; }
    finally { button.disabled=false; button.innerHTML='Giriş Yap <span>→</span>'; }
  }
  async function loadSummary() {
    const response=await api("/api/dashboard/summary/");
    const data=await response.json();
    $("totalProducts").textContent=number(data.total_products);
    $("totalStock").textContent=number(data.total_stock);
    $("lowStockCount").textContent=number(data.low_stock_count);
    $("lowStockList").replaceChildren();
    if (!data.low_stock_products.length) {
      const empty=document.createElement("div"); empty.className="muted"; empty.textContent="Düşük stoklu ürün bulunmuyor."; $("lowStockList").append(empty);
    }
    data.low_stock_products.forEach(product=>{
      const row=document.createElement("div"); row.className="stock-row";
      const left=document.createElement("div"); const name=document.createElement("span"); name.className="stock-name"; name.textContent=product.name;
      const meta=document.createElement("span"); meta.className="stock-meta"; meta.textContent=product.brand+" · "+product.category;
      left.append(name,meta); const qty=document.createElement("span"); qty.className="stock-number"; qty.textContent=number(product.stock)+" adet";
      row.append(left,qty); $("lowStockList").append(row);
    });
  }
  function drawChart(rows) {
    const canvas=$("salesChart"), ctx=canvas.getContext("2d"), rect=canvas.getBoundingClientRect(), dpr=window.devicePixelRatio||1;
    canvas.width=Math.max(1,rect.width*dpr); canvas.height=Math.max(1,rect.height*dpr); ctx.scale(dpr,dpr);
    const w=rect.width,h=rect.height,p={l:48,r:15,t:15,b:32}, values=rows.map(x=>Number(x.revenue||0));
    $("chartEmpty").classList.toggle("hidden",rows.length>0);
    if (!rows.length) { ctx.clearRect(0,0,w,h); return; }
    const max=Math.max(...values,1), plotW=w-p.l-p.r, plotH=h-p.t-p.b;
    ctx.font="10px system-ui"; ctx.textAlign="right"; ctx.textBaseline="middle";
    for(let i=0;i<=4;i++){const y=p.t+plotH*i/4;ctx.strokeStyle="#edf0f5";ctx.beginPath();ctx.moveTo(p.l,y);ctx.lineTo(w-p.r,y);ctx.stroke();ctx.fillStyle="#9aa3b2";ctx.fillText(money(max*(4-i)/4).replace("₺","").trim(),p.l-8,y);}
    const points=values.map((v,i)=>({x:p.l+(rows.length===1?plotW/2:plotW*i/(rows.length-1)),y:p.t+plotH-(v/max)*plotH}));
    if(points.length>1){ctx.beginPath();points.forEach((pt,i)=>i?ctx.lineTo(pt.x,pt.y):ctx.moveTo(pt.x,pt.y));ctx.lineTo(points[points.length-1].x,p.t+plotH);ctx.lineTo(points[0].x,p.t+plotH);ctx.closePath();ctx.fillStyle="rgba(111,96,235,.10)";ctx.fill();}
    ctx.beginPath();points.forEach((pt,i)=>i?ctx.lineTo(pt.x,pt.y):ctx.moveTo(pt.x,pt.y));ctx.strokeStyle="#7566ed";ctx.lineWidth=2.5;ctx.stroke();
    points.forEach(pt=>{ctx.beginPath();ctx.arc(pt.x,pt.y,3.5,0,Math.PI*2);ctx.fillStyle="#7566ed";ctx.fill();});
    ctx.textAlign="center";ctx.textBaseline="top";ctx.fillStyle="#9aa3b2";
    const step=Math.max(1,Math.ceil(rows.length/6));rows.forEach((row,i)=>{if(i%step===0||i===rows.length-1){const d=new Date(row.day+"T00:00:00");ctx.fillText(new Intl.DateTimeFormat("tr-TR",{day:"2-digit",month:"short"}).format(d),points[i].x,h-p.b+9);}});
  }
  async function loadAnalytics() {
    const params=new URLSearchParams();
    if($("startDate").value)params.set("start_date",$("startDate").value);
    if($("endDate").value)params.set("end_date",$("endDate").value);
    const response=await api("/api/reports/sales/analytics/?"+params.toString());
    const data=await response.json();
    $("totalRevenue").textContent=money(data.total_revenue);
    $("saleCount").textContent=number(data.transaction_count);
    drawChart(data.daily_sales||[]);
  }
  async function loadProducts(url="/api/products/") {
    const response=await api(url); const data=await response.json(); productUrl=data.next;
    const rows=$("productRows"); rows.replaceChildren();
    (data.results||[]).forEach(product=>{
      const tr=document.createElement("tr");
      [product.name,product.category_name,product.brand_name].forEach(value=>{const td=document.createElement("td");td.textContent=value;tr.append(td);});
      const barcode=document.createElement("td");barcode.className="barcode-cell";barcode.textContent=product.barcode||"—";tr.append(barcode);
      const stock=document.createElement("td");stock.textContent=number(product.stock);tr.append(stock);
      const status=document.createElement("td"),badge=document.createElement("span");badge.className="stock-badge "+(product.stock<=5?"stock-low":"stock-ok");badge.textContent=product.stock<=5?"Düşük stok":"Normal";status.append(badge);tr.append(status);const actions=document.createElement("td");const edit=document.createElement("button");edit.className="table-action";edit.textContent="Düzenle";edit.addEventListener("click",()=>editProductName(product.id,product.name));const barcodeBtn=document.createElement("button");barcodeBtn.className="table-action";barcodeBtn.textContent="Barkod";barcodeBtn.addEventListener("click",()=>downloadProductLabel(product.id,"barcode",product.barcode));const qrBtn=document.createElement("button");qrBtn.className="table-action";qrBtn.textContent="QR";qrBtn.addEventListener("click",()=>downloadProductLabel(product.id,"qr",product.barcode));const printBtn=document.createElement("button");printBtn.className="table-action";printBtn.textContent="Yazdır";printBtn.addEventListener("click",()=>printProductLabels(product.id,product.name,product.barcode));const del=document.createElement("button");del.className="table-action danger";del.textContent="Sil";del.addEventListener("click",()=>deleteProduct(product.id,product.name));actions.append(edit,barcodeBtn,qrBtn,printBtn,del);tr.append(actions);rows.append(tr);
    });
    if(!data.results?.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=7;td.className="muted";td.textContent="Ürün bulunamadı.";tr.append(td);rows.append(tr);}
    $("productCount").textContent=number(data.count||0)+" ürün";
    $("prevPage").disabled=!data.previous;
    $("nextPage").disabled=!data.next;
    $("prevPage").dataset.url=data.previous||"";
    $("nextPage").dataset.url=data.next||"";
  }



  let barcodeStream = null;
  let barcodeDetector = null;
  let scannerFrame = null;
  let scannerBusy = false;

  async function stopBarcodeScanner(){
    if(scannerFrame!==null){cancelAnimationFrame(scannerFrame);scannerFrame=null;}
    if(barcodeStream){barcodeStream.getTracks().forEach(track=>track.stop());barcodeStream=null;}
    const video=$("barcodeVideo");
    if(video){video.pause();video.srcObject=null;}
    $("barcodeScanner").classList.add("hidden");
    scannerBusy=false;
  }

  async function scanBarcodeFrame(){
    if(!barcodeStream || scannerBusy)return;
    const video=$("barcodeVideo");
    if(video.readyState>=HTMLMediaElement.HAVE_CURRENT_DATA){
      try{
        const codes=await barcodeDetector.detect(video);
        if(codes.length){
          const value=(codes.find(code=>code.rawValue)?.rawValue||"").trim();
          if(value){
            scannerBusy=true;
            $("productSearch").value=value;
            $("productSearch").dispatchEvent(new Event("input",{bubbles:true}));
            $("scannerStatus").textContent="Okundu: "+value+" · Ürün listesi filtreleniyor…";
            await stopBarcodeScanner();
            return;
          }
        }
      }catch(error){
        $("scannerStatus").textContent="Okuma sırasında hata: "+error.message;
      }
    }
    if(barcodeStream)scannerFrame=requestAnimationFrame(scanBarcodeFrame);
  }

  async function startBarcodeScanner(){
    if(!("mediaDevices" in navigator) || !navigator.mediaDevices.getUserMedia){
      $("scannerStatus").textContent="Kamera erişimi için HTTPS veya localhost bağlantısı gereklidir.";
      $("barcodeScanner").classList.remove("hidden");
      return;
    }
    if(!("BarcodeDetector" in window)){
      $("scannerStatus").textContent="Bu tarayıcı yerel barkod algılamayı desteklemiyor. USB barkod okuyucu veya barkod numarasıyla aramayı kullanın.";
      $("barcodeScanner").classList.remove("hidden");
      return;
    }
    try{
      const supported=await BarcodeDetector.getSupportedFormats();
      const formats=["qr_code","code_128","code_39","code_93","ean_13","ean_8","upc_a","upc_e","itf","codabar"];
      const usable=formats.filter(format=>supported.includes(format));
      if(!usable.length)throw new Error("Tarayıcı desteklenen bir barkod biçimi sunmuyor.");
      barcodeDetector=new BarcodeDetector({formats:usable});
      $("barcodeScanner").classList.remove("hidden");
      $("scannerStatus").textContent="Kamera izni bekleniyor…";
      barcodeStream=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:"environment"}},audio:false});
      const video=$("barcodeVideo");
      video.srcObject=barcodeStream;
      await video.play();
      $("scannerStatus").textContent="Barkod veya QR kodu kameranın önünde tutun.";
      scanBarcodeFrame();
    }catch(error){
      await stopBarcodeScanner();
      $("barcodeScanner").classList.remove("hidden");
      $("scannerStatus").textContent=error.name==="NotAllowedError"?"Kamera izni verilmedi. Tarayıcı ayarlarından kamera iznini açın.":error.message;
    }
  }


  async function printProductLabels(id,name,barcode){
    const printWindow=window.open("","_blank","width=620,height=760");
    if(!printWindow){$("pageError").textContent="Yazdırma penceresi engellendi. Açılır pencere izni verin."; $("pageError").classList.remove("hidden");return;}
    try{
      const [barcodeResponse,qrResponse]=await Promise.all([
        api("/api/products/"+id+"/barcode/"),api("/api/products/"+id+"/qr/")
      ]);
      const [barcodeBlob,qrBlob]=await Promise.all([barcodeResponse.blob(),qrResponse.blob()]);
      const barcodeUrl=URL.createObjectURL(barcodeBlob),qrUrl=URL.createObjectURL(qrBlob);
      const safeName=String(name).replace(/[&<>"']/g,char=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
      printWindow.document.open();
      printWindow.document.write(`<!doctype html><html lang="tr"><head><meta charset="utf-8"><title>Ürün Etiketleri</title><style>
        @page{size:50mm 30mm;margin:0}*{box-sizing:border-box}body{margin:0;font-family:Arial,sans-serif;color:#111}
        .label{width:50mm;height:30mm;padding:1.5mm;display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden;page-break-after:always}
        .name{font-size:8pt;font-weight:700;max-width:47mm;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;margin-bottom:1mm}
        .code{width:46mm;height:15mm;object-fit:contain}.value{font-family:monospace;font-size:7pt;letter-spacing:.4pt;margin-top:.5mm}
        .qr{width:19mm;height:19mm;object-fit:contain}.qrname{font-size:7pt;margin-top:.5mm}
        @media screen{body{background:#e9edf3;padding:15px}.label{background:white;margin:0 auto 14px;box-shadow:0 2px 12px #0002}}
      </style></head><body>
        <section class="label"><div class="name">${safeName}</div><img class="code" src="${barcodeUrl}"><div class="value">${barcode}</div></section>
        <section class="label"><div class="name">${safeName}</div><img class="qr" src="${qrUrl}"><div class="value">${barcode}</div></section>
      </body></html>`);
      printWindow.document.close();
      const images=[...printWindow.document.images];
      await Promise.all(images.map(img=>img.decode().catch(()=>{})));
      printWindow.focus();printWindow.print();
      setTimeout(()=>{URL.revokeObjectURL(barcodeUrl);URL.revokeObjectURL(qrUrl);},5000);
    }catch(error){
      printWindow.close();
      $("pageError").textContent="Etiket hazırlanamadı: "+error.message;
      $("pageError").classList.remove("hidden");
    }
  }

  async function downloadProductLabel(id,kind,barcode){
    try{
      const response=await api("/api/products/"+id+"/"+kind+"/");
      const blob=await response.blob();const url=URL.createObjectURL(blob);
      const link=document.createElement("a");link.href=url;link.download="stockpilot-"+kind+"-"+barcode+".svg";link.click();
      setTimeout(()=>URL.revokeObjectURL(url),1200);
    }catch(error){$("pageError").textContent=error.message;$("pageError").classList.remove("hidden");}
  }

  async function fetchAllPages(path) {
    let next=path;
    const items=[];
    while(next) {
      const response=await api(next);
      const data=await response.json();
      items.push(...(data.results || data));
      next=data.next || null;
    }
    return items;
  }
  async function loadOptions() {
    const [categories,brands,firms,products,sales,customers,invoices,warehouses]=await Promise.all([
      fetchAllPages("/api/categories/"),fetchAllPages("/api/brands/"),
      fetchAllPages("/api/firms/"),fetchAllPages("/api/products/"),fetchAllPages("/api/sales/"),fetchAllPages("/api/customers/"),fetchAllPages("/api/invoices/"),fetchAllPages("/api/warehouses/")
    ]);
    const fill=(id,items,label)=>{const select=$(id);select.replaceChildren();const first=document.createElement("option");first.value="";first.textContent=label;select.append(first);items.forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=item.name;select.append(option);});};
    fill("newProductCategory",categories,"Kategori seçin");
    fill("newProductBrand",brands,"Marka seçin");
    fill("purchaseFirm",firms,"Tedarikçi seçin");
    fill("purchaseProduct",products,"Ürün seçin");
    fill("saleProduct",products,"Ürün seçin");
    fill("transferProduct",products,"Ürün seçin");
    fill("purchaseWarehouse",warehouses.filter(item=>item.is_active),"Depo seçin");
    fill("saleWarehouse",warehouses.filter(item=>item.is_active),"Depo seçin");
    fill("transferSource",warehouses.filter(item=>item.is_active),"Kaynak depo seçin");
    fill("transferDestination",warehouses.filter(item=>item.is_active),"Hedef depo seçin");
    const invoiceSales=$("invoiceSales");invoiceSales.replaceChildren();
    sales.filter(item=>!item.is_invoiced).forEach(item=>{const option=document.createElement("option");option.value=item.id;option.textContent=`#${item.id} · ${item.product_name} · ${number(item.quantity)} adet · ${money(item.price_total)}`;invoiceSales.append(option);});
    const customerSelect=$("invoiceCustomerSelect");customerSelect.replaceChildren();const customerPlaceholder=document.createElement("option");customerPlaceholder.value="";customerPlaceholder.textContent="Müşteri seçin (isteğe bağlı)";customerSelect.append(customerPlaceholder);customers.forEach(customer=>{const option=document.createElement("option");option.value=customer.id;option.textContent=customer.name;customerSelect.append(option);});
    const paymentSelect=$("paymentInvoice");paymentSelect.replaceChildren();const paymentPlaceholder=document.createElement("option");paymentPlaceholder.value="";paymentPlaceholder.textContent="Açık fatura seçin";paymentSelect.append(paymentPlaceholder);invoices.filter(invoice=>invoice.status==="issued" && Number(invoice.outstanding_amount)>0).forEach(invoice=>{const option=document.createElement("option");option.value=invoice.id;option.textContent=invoice.invoice_number+" · "+invoice.customer_name+" · Kalan "+money(invoice.outstanding_amount);paymentSelect.append(option);});
    const returnSelect=$("returnSale");returnSelect.replaceChildren();const returnPlaceholder=document.createElement("option");returnPlaceholder.value="";returnPlaceholder.textContent="İade edilecek satışı seçin";returnSelect.append(returnPlaceholder);sales.filter(item=>Number(item.quantity)>Number(item.returned_quantity||0)).forEach(item=>{const remaining=Number(item.quantity)-Number(item.returned_quantity||0);const option=document.createElement("option");option.value=item.id;option.dataset.remaining=remaining;option.textContent="#"+item.id+" · "+item.product_name+" · İade edilebilir "+remaining+" adet";returnSelect.append(option);});
  }
  function formMessage(id,message,isError=false) {
    const el=$(id);el.textContent=message;el.classList.toggle("is-error",isError);el.classList.toggle("is-success",!isError);
  }
  async function submitJsonForm(event,endpoint,payload,messageId,successText) {
    event.preventDefault();
    const form=event.currentTarget;
    const button=form.querySelector('button[type="submit"]');
    button.disabled=true;
    try {
      const response=await api(endpoint,{method:"POST",body:JSON.stringify(payload)});
      await response.json();
      form.reset();
      formMessage(messageId,successText);
      await Promise.all([loadAll(),loadOptions()]);
    } catch(error) { formMessage(messageId,error.message,true); }
    finally { button.disabled=false; }
  }
  async function deleteProduct(id,name) {
    if(!window.confirm(name+" ürününü silmek istiyor musunuz?"))return;
    try {
      await api("/api/products/"+id+"/",{method:"DELETE"});
      await Promise.all([loadAll(),loadOptions()]);
    } catch(error) { $("pageError").textContent=error.message; $("pageError").classList.remove("hidden"); }
  }
  async function editProductName(id,currentName) {
    const name=window.prompt("Yeni ürün adı:",currentName);
    if(name===null || !name.trim() || name.trim()===currentName)return;
    try {
      await api("/api/products/"+id+"/",{method:"PATCH",body:JSON.stringify({name:name.trim()})});
      await loadAll();
    } catch(error) { $("pageError").textContent=error.message; $("pageError").classList.remove("hidden"); }
  }



  async function loadFinancialReport() {
    const params=new URLSearchParams();
    if($("startDate").value)params.set("start_date",$("startDate").value);
    if($("endDate").value)params.set("end_date",$("endDate").value);
    const response=await api("/api/reports/financial/?"+params.toString());
    const data=await response.json();
    const fields={reportGrossSales:data.gross_sales,reportReturns:data.sales_returns,reportNetRevenue:data.net_revenue,reportCogs:data.net_cost_of_goods_sold,reportGrossProfit:data.gross_profit,reportExpenses:data.operating_expenses,reportOperatingProfit:data.operating_profit,reportCollections:data.cash_collected,reportReceivable:data.accounts_receivable,reportSupplierPayables:data.supplier_payables};
    Object.entries(fields).forEach(([id,value])=>$(id).textContent=money(value));
    const breakdown=$("expenseBreakdown");breakdown.replaceChildren();
    if(!data.expenses_by_category.length){breakdown.textContent="Bu tarih aralığında gider kaydı yok.";breakdown.className="muted";}
    else {breakdown.className="expense-breakdown-list";data.expenses_by_category.forEach(item=>{const row=document.createElement("div");row.className="expense-breakdown-row";const label=document.createElement("span");label.textContent=item.label;const amount=document.createElement("strong");amount.textContent=money(item.total);row.append(label,amount);breakdown.append(row);});}
  }
  async function loadExpenses() {
    const response=await api("/api/expenses/");const data=await response.json();const expenses=data.results||data;const body=$("expenseRows");body.replaceChildren();
    if(!expenses.length){const row=document.createElement("tr");const cell=document.createElement("td");cell.colSpan=6;cell.className="muted";cell.textContent="Henüz gider kaydı yok.";row.append(cell);body.append(row);return;}
    expenses.slice(0,12).forEach(item=>{const row=document.createElement("tr");[item.title,item.category_label,item.vendor||"—",money(item.amount),new Date(item.expense_date+"T00:00:00").toLocaleDateString("tr-TR"),item.payment_method_label].forEach(value=>{const cell=document.createElement("td");cell.textContent=value;row.append(cell);});body.append(row);});
  }
  async function loadSupplierFinance() {
    const [balanceResponse,purchaseItems]=await Promise.all([api("/api/supplier-balances/"),fetchAllPages("/api/purchases/")]);
    const balances=await balanceResponse.json();
    const balanceList=$("supplierBalanceList");balanceList.replaceChildren();
    if(!balances.length){const empty=document.createElement("div");empty.className="muted";empty.textContent="Henüz tedarikçi veya alış kaydı bulunmuyor.";balanceList.append(empty);}
    balances.forEach(firm=>{
      const card=document.createElement("div");card.className="supplier-balance-card";
      const heading=document.createElement("div");heading.className="supplier-balance-heading";
      const name=document.createElement("strong");name.textContent=firm.name;
      const debt=document.createElement("strong");debt.className="supplier-debt";debt.textContent=money(firm.balance);heading.append(name,debt);card.append(heading);
      const meta=document.createElement("div");meta.className="supplier-balance-meta";meta.textContent="Alış: "+money(firm.purchased)+" · Ödenen: "+money(firm.paid);card.append(meta);
      const purchases=document.createElement("div");purchases.className="supplier-purchase-lines";
      (firm.purchases||[]).slice(0,4).forEach(item=>{const line=document.createElement("div");line.className="supplier-purchase-line";const label=document.createElement("span");label.textContent="#"+item.purchase+" · "+item.product;const amount=document.createElement("span");amount.textContent="Kalan "+money(item.balance);line.append(label,amount);purchases.append(line);});
      if(purchases.childElementCount)card.append(purchases);balanceList.append(card);
    });
    const select=$("supplierPaymentPurchase");const selected=select.value;select.replaceChildren();const placeholder=document.createElement("option");placeholder.value="";placeholder.textContent="Ödeme yapılacak alış kaydı";select.append(placeholder);
    const balanceByPurchase=new Map();balances.forEach(firm=>(firm.purchases||[]).forEach(item=>balanceByPurchase.set(Number(item.purchase),{...item,firm:firm.name})));
    purchaseItems.forEach(purchase=>{const info=balanceByPurchase.get(Number(purchase.id));if(!info||Number(info.balance)<=0)return;const option=document.createElement("option");option.value=purchase.id;option.dataset.balance=info.balance;option.textContent="#"+purchase.id+" · "+info.firm+" · "+purchase.product_name+" · Kalan "+money(info.balance);select.append(option);});
    if([...select.options].some(option=>option.value===selected))select.value=selected;
    const current=select.selectedOptions[0];$("supplierPaymentAmount").max=current?.dataset.balance||"";
  }
  async function loadSupplierPayments() {
    const items=await fetchAllPages("/api/supplier-payments/");const body=$("supplierPaymentRows");body.replaceChildren();
    if(!items.length){const row=document.createElement("tr");const cell=document.createElement("td");cell.colSpan=6;cell.className="muted";cell.textContent="Henüz tedarikçi ödemesi yok.";row.append(cell);body.append(row);return;}
    items.slice(0,12).forEach(item=>{const row=document.createElement("tr");[item.firm_name,"#"+item.purchase+" · "+item.product_name,money(item.amount),item.method_label,item.reference||"—",new Date(item.created).toLocaleDateString("tr-TR")].forEach(value=>{const cell=document.createElement("td");cell.textContent=value;row.append(cell);});body.append(row);});
  }
  async function loadSupplierSection(){
    try{
      await Promise.all([loadSupplierFinance(),loadSupplierPayments()]);
      $("supplierPaymentForm").querySelectorAll("input,select,button").forEach(control=>control.disabled=false);
    }catch(error){
      $("supplierBalanceList").textContent="Tedarikçi finans bilgileri için InventoryManager yetkisi gerekir.";
      const row=document.createElement("tr"),cell=document.createElement("td");cell.colSpan=6;cell.className="muted";cell.textContent="Bu bölümü görüntüleme yetkiniz bulunmuyor.";row.append(cell);$("supplierPaymentRows").replaceChildren(row);
      $("supplierPaymentForm").querySelectorAll("input,select,button").forEach(control=>control.disabled=true);
      formMessage("supplierPaymentMessage","Bu bölüm yalnızca InventoryManager yetkisine açıktır.",true);
    }
  }
  async function loadInvoices() {
    const response=await api("/api/invoices/");
    const data=await response.json();
    const list=$("invoiceList");list.replaceChildren();
    const invoices=data.results||data;
    if(!invoices.length){const empty=document.createElement("div");empty.className="muted";empty.textContent="Henüz fatura oluşturulmadı.";list.append(empty);return;}
    invoices.forEach(invoice=>{
      const card=document.createElement("div");card.className="invoice-item";
      const details=document.createElement("div");
      const title=document.createElement("strong");title.textContent=invoice.invoice_number+" · "+invoice.customer_name;
      const meta=document.createElement("small");meta.textContent=new Date(invoice.issued_at).toLocaleString("tr-TR")+" · "+invoice.lines.length+" kalem · Toplam "+money(invoice.total_amount)+" · Kalan "+money(invoice.outstanding_amount);
      const status=document.createElement("span");status.className="invoice-status "+(invoice.status==="cancelled"?"is-cancelled":"");status.textContent=invoice.status==="cancelled"?"İptal edildi":"Düzenlendi";
      details.append(title,meta,status);card.append(details);
      const actions=document.createElement("div");actions.className="invoice-actions";
      const pdf=document.createElement("button");pdf.type="button";pdf.className="btn btn-light btn-small";pdf.textContent="PDF İndir";
      pdf.addEventListener("click",()=>downloadInvoice(invoice.id,invoice.invoice_number));
      actions.append(pdf);
      if(invoice.status==="issued"){
        const cancel=document.createElement("button");cancel.type="button";cancel.className="btn btn-light btn-small";cancel.textContent="İptal Et";
        cancel.addEventListener("click",()=>cancelInvoice(invoice.id));actions.append(cancel);
      }
      card.append(actions);list.append(card);
    });
  }
  async function loadCustomers() {
    const response=await api("/api/customers/");
    const data=await response.json();
    const customers=data.results||data;
    const list=$("customerList");list.replaceChildren();
    if(!customers.length){const empty=document.createElement("div");empty.className="muted";empty.textContent="Henüz müşteri kaydı yok.";list.append(empty);return;}
    customers.forEach(customer=>{
      const card=document.createElement("div");card.className="invoice-item";
      const details=document.createElement("div");
      const title=document.createElement("strong");title.textContent=customer.name;
      const meta=document.createElement("small");meta.textContent=(customer.phone||"Telefon yok")+" · "+customer.invoice_count+" açık fatura";
      const balance=document.createElement("span");balance.className="invoice-status";balance.textContent="Bakiye: "+money(customer.balance);
      details.append(title,meta,balance);card.append(details);
      const statement=document.createElement("button");statement.type="button";statement.className="btn btn-light btn-small";statement.textContent="Ekstre";
      statement.addEventListener("click",async()=>{
        try{const response=await api("/api/customers/"+customer.id+"/statement/");const data=await response.json();const summary=document.createElement("small");summary.className="customer-statement";summary.textContent=data.invoices.length+" fatura · "+data.payments.length+" tahsilat · "+data.returns.length+" iade · Güncel bakiye "+money(data.balance);const old=card.querySelector(".customer-statement");if(old)old.remove();details.append(summary);}
        catch(error){$("pageError").textContent=error.message;$("pageError").classList.remove("hidden");}
      });
      card.append(statement);list.append(card);
    });
  }
  async function downloadInvoice(id,numberText) {
    try {
      const response=await api("/api/invoices/"+id+"/pdf/");
      const blob=await response.blob();const url=URL.createObjectURL(blob);
      const link=document.createElement("a");link.href=url;link.download=numberText+".pdf";link.click();
      setTimeout(()=>URL.revokeObjectURL(url),1000);
    } catch(error) { $("pageError").textContent=error.message;$("pageError").classList.remove("hidden"); }
  }
  async function cancelInvoice(id) {
    if(!window.confirm("Bu faturayı iptal etmek istiyor musunuz? Satış ve stok hareketi geri alınmaz."))return;
    try { await api("/api/invoices/"+id+"/cancel/",{method:"POST"});await loadInvoices(); }
    catch(error) { $("pageError").textContent=error.message;$("pageError").classList.remove("hidden"); }
  }

  async function loadActivity() {
    const [purchaseResponse,saleResponse]=await Promise.all([api("/api/purchases/"),api("/api/sales/")]);
    const [purchases,sales]=await Promise.all([purchaseResponse.json(),saleResponse.json()]);
    const render=(id,items,kind)=>{
      const body=$(id);body.replaceChildren();
      const list=(items.results||items).slice(0,5);
      if(!list.length){const row=document.createElement("tr"),cell=document.createElement("td");cell.colSpan=kind==="purchase"?5:5;cell.className="muted";cell.textContent="Henüz kayıt yok.";row.append(cell);body.append(row);return;}
      list.forEach(item=>{
        const row=document.createElement("tr");
        const values=kind==="purchase"
          ? [item.product_name,item.firm_name||("Firma #"+item.firm),number(item.quantity),money(item.price_total),new Date(item.created).toLocaleDateString("tr-TR")]
          : [item.product_name,number(item.quantity),money(item.price_total),new Date(item.created).toLocaleDateString("tr-TR")];
        values.forEach(value=>{const cell=document.createElement("td");cell.textContent=value;row.append(cell);});
        if(kind==="sale"){
          const cell=document.createElement("td"),del=document.createElement("button");del.className="table-action danger";del.textContent="Sil";del.addEventListener("click",async()=>{
            if(!window.confirm("Bu satış kaydını silmek ve stoğu geri yüklemek istiyor musunuz?"))return;
            try{await api("/api/sales/"+item.id+"/",{method:"DELETE"});await Promise.all([loadAll(),loadActivity()]);}
            catch(error){$("pageError").textContent=error.message;$("pageError").classList.remove("hidden");}
          });cell.append(del);row.append(cell);
        }
        body.append(row);
      });
    };
    render("purchaseRows",purchases,"purchase");
    render("saleRows",sales,"sale");
  }

  async function loadAll() {
    $("pageError").classList.add("hidden");
    try { await Promise.all([loadSummary(),loadAnalytics(),loadProducts()]); }
    catch(error) { $("pageError").textContent=error.message; $("pageError").classList.remove("hidden"); }
  }

  async function loadWarehouseSection(){
    const [warehouses,stocks,transfers]=await Promise.all([
      fetchAllPages("/api/warehouses/"),fetchAllPages("/api/warehouse-stocks/"),fetchAllPages("/api/stock-transfers/")
    ]);
    const cards=$("warehouseCards");cards.replaceChildren();
    warehouses.forEach(warehouse=>{
      const card=document.createElement("div");card.className="warehouse-card";
      const title=document.createElement("strong");title.textContent=warehouse.name;
      const code=document.createElement("span");code.className="warehouse-code";code.textContent=warehouse.code;
      const status=document.createElement("span");status.className="warehouse-status";status.textContent=warehouse.is_active?"Aktif":"Pasif";
      const address=document.createElement("small");address.textContent=warehouse.address||"Adres belirtilmedi";
      card.append(title,code,status,address);cards.append(card);
    });
    if(!warehouses.length)cards.textContent="Henüz depo tanımlanmadı.";
    const stockRows=$("warehouseStockRows");stockRows.replaceChildren();
    if(!stocks.length){const row=document.createElement("tr"),cell=document.createElement("td");cell.colSpan=5;cell.className="muted";cell.textContent="Depo stok kaydı bulunmuyor.";row.append(cell);stockRows.append(row);}
    stocks.forEach(item=>{const row=document.createElement("tr");[item.warehouse_name,item.product_name,item.category_name,item.brand_name,number(item.quantity)].forEach(value=>{const cell=document.createElement("td");cell.textContent=value;row.append(cell);});stockRows.append(row);});
    const transferRows=$("warehouseTransferRows");transferRows.replaceChildren();
    if(!transfers.length){const row=document.createElement("tr"),cell=document.createElement("td");cell.colSpan=5;cell.className="muted";cell.textContent="Henüz transfer kaydı yok.";row.append(cell);transferRows.append(row);}
    transfers.slice(0,15).forEach(item=>{const row=document.createElement("tr");[item.product_name,item.source_warehouse_name,item.destination_warehouse_name,number(item.quantity),new Date(item.created).toLocaleDateString("tr-TR")].forEach(value=>{const cell=document.createElement("td");cell.textContent=value;row.append(cell);});transferRows.append(row);});
  }
  $("warehouseForm").addEventListener("submit",async event=>{
    event.preventDefault();const form=event.currentTarget,button=form.querySelector("button[type=submit]");button.disabled=true;
    try{await api("/api/warehouses/",{method:"POST",body:JSON.stringify({name:$("warehouseName").value.trim(),code:$("warehouseCode").value.trim().toUpperCase(),address:$("warehouseAddress").value.trim()})});form.reset();formMessage("warehouseFormMessage","Depo oluşturuldu.");await Promise.all([loadWarehouseSection(),loadOptions()]);}
    catch(error){formMessage("warehouseFormMessage",error.message,true);}finally{button.disabled=false;}
  });
  $("stockTransferForm").addEventListener("submit",async event=>{
    event.preventDefault();const form=event.currentTarget,button=form.querySelector("button[type=submit]");button.disabled=true;
    try{await api("/api/stock-transfers/",{method:"POST",body:JSON.stringify({product:Number($("transferProduct").value),source_warehouse:Number($("transferSource").value),destination_warehouse:Number($("transferDestination").value),quantity:Number($("transferQuantity").value),note:$("transferNote").value.trim()})});form.reset();formMessage("stockTransferMessage","Stok transferi tamamlandı.");await Promise.all([loadWarehouseSection(),loadAll(),loadOptions()]);}
    catch(error){formMessage("stockTransferMessage",error.message,true);}finally{button.disabled=false;}
  });
  $("warehouseRefresh").addEventListener("click",loadWarehouseSection);

  $("loginForm").addEventListener("submit",login);
  $("invoiceForm").addEventListener("submit",async event=>{
    event.preventDefault();const form=event.currentTarget;const button=form.querySelector("button[type=submit]");
    const saleIds=Array.from($("invoiceSales").selectedOptions).map(option=>Number(option.value));
    if(!saleIds.length){formMessage("invoiceFormMessage","En az bir satış seçin.",true);return;}
    button.disabled=true;
    try{await api("/api/invoices/",{method:"POST",body:JSON.stringify({customer:$("invoiceCustomerSelect").value?Number($("invoiceCustomerSelect").value):null,customer_name:$("invoiceCustomer").value.trim(),tax_number:$("invoiceTaxNumber").value.trim(),customer_address:$("invoiceAddress").value.trim(),sale_ids:saleIds})});form.reset();formMessage("invoiceFormMessage","Fatura oluşturuldu.");await Promise.all([loadInvoices(),loadOptions(),loadCustomers()]);}
    catch(error){formMessage("invoiceFormMessage",error.message,true);}
    finally{button.disabled=false;}
  });
  $("customerForm").addEventListener("submit",async event=>{
    event.preventDefault();const form=event.currentTarget;const button=form.querySelector("button[type=submit]");button.disabled=true;
    try{await api("/api/customers/",{method:"POST",body:JSON.stringify({name:$("customerName").value.trim(),tax_number:$("customerTax").value.trim(),phone:$("customerPhone").value.trim(),email:$("customerEmail").value.trim(),address:$("customerAddress").value.trim()})});form.reset();formMessage("customerFormMessage","Müşteri kaydedildi.");await Promise.all([loadCustomers(),loadOptions()]);}
    catch(error){formMessage("customerFormMessage",error.message,true);}finally{button.disabled=false;}
  });
  $("paymentForm").addEventListener("submit",async event=>{
    event.preventDefault();const form=event.currentTarget;const button=form.querySelector("button[type=submit]");button.disabled=true;
    try{await api("/api/payments/",{method:"POST",body:JSON.stringify({invoice:Number($("paymentInvoice").value),amount:$("paymentAmount").value,method:$("paymentMethod").value,reference:$("paymentReference").value.trim()})});form.reset();formMessage("paymentFormMessage","Tahsilat kaydedildi.");await Promise.all([loadInvoices(),loadCustomers(),loadOptions()]);}
    catch(error){formMessage("paymentFormMessage",error.message,true);}finally{button.disabled=false;}
  });
  $("returnSale").addEventListener("change",()=>{const selected=$("returnSale").selectedOptions[0];$("returnQuantity").max=selected?.dataset.remaining||"";});
  $("returnForm").addEventListener("submit",async event=>{
    event.preventDefault();const form=event.currentTarget;const button=form.querySelector("button[type=submit]");button.disabled=true;
    try{await api("/api/returns/",{method:"POST",body:JSON.stringify({sale_id:Number($("returnSale").value),quantity:Number($("returnQuantity").value),reason:$("returnReason").value.trim()})});form.reset();formMessage("returnFormMessage","İade kaydedildi; stok ve cari bakiye güncellendi.");await Promise.all([loadAll(),loadActivity(),loadCustomers(),loadInvoices(),loadOptions()]);}
    catch(error){formMessage("returnFormMessage",error.message,true);}finally{button.disabled=false;}
  });
  $("customerRefresh").addEventListener("click",loadCustomers);
  $("supplierPaymentPurchase").addEventListener("change",()=>{const option=$("supplierPaymentPurchase").selectedOptions[0];$("supplierPaymentAmount").max=option?.dataset.balance||"";});
  $("supplierPaymentForm").addEventListener("submit",async event=>{
    event.preventDefault();const form=event.currentTarget;const button=form.querySelector("button[type=submit]");button.disabled=true;
    try{await api("/api/supplier-payments/",{method:"POST",body:JSON.stringify({purchase:Number($("supplierPaymentPurchase").value),amount:$("supplierPaymentAmount").value,method:$("supplierPaymentMethod").value,reference:$("supplierPaymentReference").value.trim()})});form.reset();formMessage("supplierPaymentMessage","Tedarikçi ödemesi kaydedildi.");await Promise.all([loadSupplierSection(),loadFinancialReport()]);}
    catch(error){formMessage("supplierPaymentMessage",error.message,true);}finally{button.disabled=false;}
  });
  $("supplierFinanceRefresh").addEventListener("click",loadSupplierSection);
  $("expenseForm").addEventListener("submit",async event=>{
    event.preventDefault();const form=event.currentTarget;const button=form.querySelector("button[type=submit]");button.disabled=true;
    try{await api("/api/expenses/",{method:"POST",body:JSON.stringify({title:$("expenseTitle").value.trim(),category:$("expenseCategory").value,amount:$("expenseAmount").value,expense_date:$("expenseDate").value,payment_method:$("expenseMethod").value,vendor:$("expenseVendor").value.trim(),reference:$("expenseReference").value.trim()})});form.reset();$("expenseDate").value=new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10);formMessage("expenseFormMessage","Gider kaydedildi.");await Promise.all([loadFinancialReport(),loadExpenses()]);}
    catch(error){formMessage("expenseFormMessage",error.message,true);}finally{button.disabled=false;}
  });
  $("financialRefresh").addEventListener("click",()=>Promise.all([loadFinancialReport(),loadExpenses()]));
  $("categoryForm").addEventListener("submit",event=>submitJsonForm(event,"/api/categories/",{name:$("categoryName").value.trim()},"categoryMessage","Kategori eklendi."));
  $("brandForm").addEventListener("submit",event=>submitJsonForm(event,"/api/brands/",{name:$("brandName").value.trim()},"brandMessage","Marka eklendi."));
  $("firmForm").addEventListener("submit",event=>submitJsonForm(event,"/api/firms/",{name:$("firmName").value.trim(),phone:$("firmPhone").value.trim()},"firmMessage","Tedarikçi eklendi."));
  $("productForm").addEventListener("submit",event=>submitJsonForm(event,"/api/products/",{name:$("newProductName").value.trim(),category:Number($("newProductCategory").value),brand:Number($("newProductBrand").value)},"productFormMessage","Ürün başarıyla oluşturuldu."));
  $("purchaseForm").addEventListener("submit",async event=>{event.preventDefault();const form=event.currentTarget;const button=form.querySelector("button[type=submit]");button.disabled=true;try{await api("/api/purchases/",{method:"POST",body:JSON.stringify({product:Number($("purchaseProduct").value),firm:Number($("purchaseFirm").value),warehouse:Number($("purchaseWarehouse").value),quantity:Number($("purchaseQuantity").value),price:$("purchasePrice").value})});form.reset();formMessage("purchaseFormMessage","Alış kaydedildi, stok ve tedarikçi bakiyesi güncellendi.");await Promise.all([loadAll(),loadOptions(),loadSupplierSection(),loadFinancialReport()]);}catch(error){formMessage("purchaseFormMessage",error.message,true);}finally{button.disabled=false;}});
  $("saleForm").addEventListener("submit",event=>submitJsonForm(event,"/api/sales/",{product:Number($("saleProduct").value),warehouse:Number($("saleWarehouse").value),quantity:Number($("saleQuantity").value),price:$("salePrice").value},"saleFormMessage","Satış kaydedildi, stok güncellendi."));
  $("logoutBtn").addEventListener("click",clearSession);
  $("refreshBtn").addEventListener("click",()=>Promise.all([loadAll(),loadActivity(),loadFinancialReport(),loadExpenses()]));
  $("activityRefresh").addEventListener("click",loadActivity);
  $("invoiceRefresh").addEventListener("click",loadInvoices);
  $("applyDates").addEventListener("click",()=>Promise.all([loadAnalytics(),loadFinancialReport()]));
  $("prevPage").addEventListener("click",()=>{if($("prevPage").dataset.url)loadProducts($("prevPage").dataset.url);});
  $("nextPage").addEventListener("click",()=>{if($("nextPage").dataset.url)loadProducts($("nextPage").dataset.url);});
  $("productSearch").addEventListener("input",()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>loadProducts("/api/products/?search="+encodeURIComponent($("productSearch").value)),300);});
  $("cameraScanBtn").addEventListener("click",startBarcodeScanner);
  $("stopCameraBtn").addEventListener("click",stopBarcodeScanner);
  window.addEventListener("pagehide",stopBarcodeScanner);
  $("exportBtn").addEventListener("click",async()=>{
    try{const response=await api("/api/reports/stock.csv/");const blob=await response.blob();const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="stock-report.csv";a.click();URL.revokeObjectURL(url);}
    catch(error){$("pageError").textContent=error.message;$("pageError").classList.remove("hidden");}
  });
  window.addEventListener("resize",()=>{if(!$("dashboardPanel").classList.contains("hidden"))loadAnalytics().catch(()=>{});});
  $("expenseDate").value=new Date(Date.now()-new Date().getTimezoneOffset()*60000).toISOString().slice(0,10);
  if(access){showDashboard();Promise.all([loadAll(),loadOptions(),loadActivity(),loadInvoices(),loadCustomers(),loadFinancialReport(),loadExpenses(),loadSupplierSection()]).catch(error=>{clearSession();$("loginError").textContent=error.message;});}
  else showLogin();
})();
