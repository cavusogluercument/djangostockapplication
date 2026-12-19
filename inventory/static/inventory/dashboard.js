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
      showDashboard(); await loadAll();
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
      const stock=document.createElement("td");stock.textContent=number(product.stock);tr.append(stock);
      const status=document.createElement("td"),badge=document.createElement("span");badge.className="stock-badge "+(product.stock<=5?"stock-low":"stock-ok");badge.textContent=product.stock<=5?"Düşük stok":"Normal";status.append(badge);tr.append(status);rows.append(tr);
    });
    if(!data.results?.length){const tr=document.createElement("tr"),td=document.createElement("td");td.colSpan=5;td.className="muted";td.textContent="Ürün bulunamadı.";tr.append(td);rows.append(tr);}
    $("productCount").textContent=number(data.count||0)+" ürün";
    $("prevPage").disabled=!url || url==="/api/products/";
    $("nextPage").disabled=!data.next;
    $("prevPage").dataset.url=data.previous||"";
    $("nextPage").dataset.url=data.next||"";
  }
  async function loadAll() {
    $("pageError").classList.add("hidden");
    try { await Promise.all([loadSummary(),loadAnalytics(),loadProducts()]); }
    catch(error) { $("pageError").textContent=error.message; $("pageError").classList.remove("hidden"); }
  }
  $("loginForm").addEventListener("submit",login);
  $("logoutBtn").addEventListener("click",clearSession);
  $("refreshBtn").addEventListener("click",loadAll);
  $("applyDates").addEventListener("click",loadAnalytics);
  $("prevPage").addEventListener("click",()=>{if($("prevPage").dataset.url)loadProducts($("prevPage").dataset.url);});
  $("nextPage").addEventListener("click",()=>{if($("nextPage").dataset.url)loadProducts($("nextPage").dataset.url);});
  $("productSearch").addEventListener("input",()=>{clearTimeout(searchTimer);searchTimer=setTimeout(()=>loadProducts("/api/products/?search="+encodeURIComponent($("productSearch").value)),300);});
  $("exportBtn").addEventListener("click",async()=>{
    try{const response=await api("/api/reports/stock.csv/");const blob=await response.blob();const url=URL.createObjectURL(blob);const a=document.createElement("a");a.href=url;a.download="stock-report.csv";a.click();URL.revokeObjectURL(url);}
    catch(error){$("pageError").textContent=error.message;$("pageError").classList.remove("hidden");}
  });
  window.addEventListener("resize",()=>{if(!$("dashboardPanel").classList.contains("hidden"))loadAnalytics().catch(()=>{});});
  if(access){showDashboard();loadAll().catch(error=>{clearSession();$("loginError").textContent=error.message;});}
  else showLogin();
})();
