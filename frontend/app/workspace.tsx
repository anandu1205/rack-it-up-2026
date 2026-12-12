"use client";

import { useEffect, useRef, useState } from "react";
import type { FormEvent, ReactNode } from "react";

type Page = "overview" | "inventory" | "invoices" | "planner";
type Product = {sku:string;label:string;packUnits:number;onHand:number;forecastUnits:number|null;observedDays:number;lowConfidence:boolean};
type Store = {products:Product[];salesSeries:{day:string;units:number}[];movements:{sku:string;kind:string;units:number;occurredAt:string}[]};
type Session = {csrfToken:string};
type Line = {label:string;quantity:number;unitPricePaise:number|null;sku:string|null;candidates:{sku:string;label:string;score:number}[];reviewRequired:boolean};
type Invoice = {id:string;version:number;status:string;source:string;supplier:string|null;invoiceNumber:string|null;invoiceDate:string|null;totalPaise:number|null;lines:Line[]};
type Summary = {spendPaise:number;contributionPaise:number;uncoveredUnits:number;lines:{sku:string;packs:number;coveredUnits:number}[]};
type Plan = {budgetPaise:number;status:string;primaryOptimal:boolean;tieBreakComplete:boolean;plan:Summary|null;greedyBaseline?:Summary};
type BudgetPair = [number, number];
type BudgetOutcome = {result: Plan} | {error: string; reconnect: boolean};
type Comparison = {budgets: BudgetPair; outcomes?: [BudgetOutcome, BudgetOutcome]};

const nav: {key:Page;label:string;icon:string}[] = [{key:"overview",label:"Overview",icon:"grid"},{key:"inventory",label:"Inventory",icon:"stock"},{key:"invoices",label:"Supplier invoices",icon:"invoice"},{key:"planner",label:"Purchase planner",icon:"planner"}];
const paths: Record<string,string> = {shop:"M3 9h18l-2-5H5L3 9Zm1 0v3a2 2 0 0 0 4 0 2 2 0 0 0 4 0 2 2 0 0 0 4 0 2 2 0 0 0 4 0V9M5 14v6h14v-6m-9 6v-4h4v4",grid:"M3 3h7v7H3zm11 0h7v7h-7zM3 14h7v7H3zm11 0h7v7h-7z",stock:"M3 7h18v13H3zM2 4h20v3H2zm7 7h6",invoice:"M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6m-6 4h6m-6 4h4",planner:"M7 3v18m10-18v18M4 8h6m4 7h6",trend:"m3 17 6-6 4 4 7-8m-5 0h5v5",warn:"m12 3 10 17H2L12 3Zm0 6v4m0 4h.01",arrow:"M4 12h15m-6-6 6 6-6 6",check:"m5 12 4 4L19 6"};
function Icon({name}:{name:string}) {return <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]}/></svg>;}

class ApiError extends Error {constructor(readonly status:number, readonly code:string="") {super(code);}}
async function request<T>(path:string, options:RequestInit={}, csrf?:string):Promise<T> {
  const headers=new Headers(options.headers);
  headers.set("Accept","application/json");
  if(options.body) headers.set("Content-Type","application/json");
  if(csrf) headers.set("X-CSRF-Token",csrf);
  const response=await fetch(`/api/v1${path}`,{...options,headers,credentials:options.credentials??"same-origin",cache:"no-store"});
  const json=response.headers.get("content-type")?.includes("application/json");
  if(!response.ok) {
    const problem=json ? await response.json() : null;
    throw new ApiError(response.status,typeof problem?.detail==="string"?problem.detail:"");
  }
  if(!json) throw new ApiError(503);
  return response.json();
}

const moneyFormat=new Intl.NumberFormat("en-IN",{style:"currency",currency:"INR"});
const numberFormat=new Intl.NumberFormat("en-IN");
const money=(paise:number)=>moneyFormat.format(paise/100);
const value=(form:FormData,key:string)=>String(form.get(key)??"").trim();
const date=(iso:string)=>new Date(`${iso.slice(0,10)}T00:00:00+05:30`).toLocaleDateString("en-IN",{day:"numeric",month:"short",timeZone:"Asia/Kolkata"});
function paise(decimal:string) {
  if(!/^\d+(?:\.\d{1,2})?$/.test(decimal)) return NaN;
  const [whole,fraction=""]=decimal.split(".");
  return Number(whole)*100+Number(fraction.padEnd(2,"0"));
}
function explain(error:unknown) {
  if(error instanceof ApiError) {
    if(error.status===401) return "Your session expired or the operator key could not be verified.";
    if(error.status===403) return "This session could not authorize the request. Reconnect and try again.";
    if(error.status===409 && error.code.includes("duplicate")) return "This invoice is already recorded. No additional stock was posted.";
    if(error.status===409 && error.code.includes("stock")) return "There isn’t enough stock for this sale.";
    if(error.status===409) return "This change conflicts with current store data. Reload the record before retrying.";
    if(error.status===422) return "Check quantities, prices, product matches, and invoice totals before trying again.";
    if(error.status===429) return "The service is busy. Try again in a few seconds.";
    if(error.status>=500) return "The store service is temporarily unavailable. Try again shortly.";
  }
  return error instanceof Error && !(error instanceof TypeError) ? error.message : "The request could not reach the store service.";
}

function Header({title,detail,action}:{title:string;detail:string;action?:ReactNode}) {return <div className="hero"><div><h1>{title}</h1><p>{detail}</p></div>{action}</div>;}
function PanelHead({title,detail,action}:{title:string;detail?:string;action?:ReactNode}) {return <div className="panel-heading"><div><h2>{title}</h2>{detail&&<p>{detail}</p>}</div>{action}</div>;}
function Badge({children,tone="mint"}:{children:ReactNode;tone?:string}) {return <span className={`badge ${tone}`}>{children}</span>;}
function Metric({label,amount,caption,icon,tone}:{label:string;amount:number;caption:string;icon:string;tone:string}) {return <div className="panel metric"><span className={`tile ${tone}`}><Icon name={icon}/></span><p>{label}</p><strong>{numberFormat.format(amount)}</strong><small>{caption}</small></div>;}

function SalesChart({series}:{series:Store["salesSeries"]}) {
  const weeks=series.slice(-14);
  if(!weeks.length) return <p>No observed sales days yet.</p>;
  const top=Math.max(4,Math.ceil(Math.max(...weeks.map((item)=>item.units))/4)*4);
  const px=(i:number)=>45+i*550/Math.max(1,weeks.length-1);
  const py=(n:number)=>147-n*121/top;
  const values=weeks.map((item,i)=>`${px(i)},${py(item.units)}`).join(" ");
  return <><svg className="chart" viewBox="0 0 620 185" role="img" aria-label={weeks.map((item)=>`${date(item.day)}: ${item.units} units`).join("; ")}>
    <defs><linearGradient id="sales-area" x1="0" x2="0" y1="0" y2="1"><stop stopColor="#228460" stopOpacity=".24"/><stop offset="1" stopColor="#228460" stopOpacity=".015"/></linearGradient></defs>
    {[0,1,2,3,4].map((i)=><g key={i}><line x1="45" x2="598" y1={py(top*i/4)} y2={py(top*i/4)} stroke="#e4ede7"/><text x="35" y={py(top*i/4)+4} textAnchor="end">{top*i/4}</text></g>)}
    <polygon points={`45,147 ${values} ${px(weeks.length-1)},147`} fill="url(#sales-area)"/><polyline points={values} fill="none" stroke="#247859" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"/>
    <circle cx={px(weeks.length-1)} cy={py(weeks[weeks.length-1].units)} r="4" fill="#247859"/>
    {weeks.map((entry,index)=>(index===0||index===weeks.length-1||index%3===0&&index<=weeks.length-3)&&<text key={entry.day} x={px(index)} y="173" textAnchor="middle">{date(entry.day)}</text>)}
  </svg><div className="chart-key"><span/> Observed units sold</div></>;
}

function Overview({store,open}:{store:Store;open:(page:Page)=>void}) {
  const stock=store.products.reduce((sum,p)=>sum+p.onHand,0);
  const shortage=(p:Product)=>(p.forecastUnits??0)-p.onHand;
  const watch=store.products.filter((p)=>shortage(p)>0).sort((a,b)=>shortage(b)-shortage(a));
  return <><Header title="Store overview" detail="See what’s selling, track stock, and plan your next purchase." action={<button className="primary" onClick={()=>open("planner")}><Icon name="planner"/> Plan a purchase <Icon name="arrow"/></button>}/>
    <div className="metrics"><Metric label="Units in stock" amount={stock} caption={`${store.products.length} products in your catalog`} icon="stock" tone="mint"/><Metric label="Reorder candidates" amount={watch.length} caption="Based on the 7-day forecast" icon="warn" tone="amber"/><Metric label="Units sold" amount={store.salesSeries.slice(-7).reduce((sum,row)=>sum+row.units,0)} caption="Latest 7 sales days" icon="trend" tone="blue"/></div>
    <div className="split"><section className="panel"><PanelHead title="Sales activity" detail="Historical units sold by day"/><SalesChart series={store.salesSeries}/></section>
      <section className="panel"><PanelHead title="Reorder watchlist" detail="Products likely to run short in 7 days"/>{watch.length?<ul className="watch">{watch.slice(0,4).map((item)=><li key={item.sku}><span className="tile neutral"><Icon name="stock"/></span><div><strong>{item.label}</strong><small>{item.onHand} on hand · {item.forecastUnits} forecast</small></div><Badge tone="amber">{shortage(item)} short</Badge></li>)}</ul>:<p>No forecast gaps in products with sales history.</p>}<button className="text-button" onClick={()=>open("inventory")}>View inventory <Icon name="arrow"/></button></section></div>
    <section className="panel callout"><span className="tile mint"><Icon name="invoice"/></span><div><h2>Received new stock?</h2><p>Review a sample supplier invoice before posting it to inventory.</p></div><button className="secondary" onClick={()=>open("invoices")}>Review invoice <Icon name="arrow"/></button></section>
  </>;
}

function Inventory({store,busy,sale}:{store:Store;busy:boolean;sale:(sku:string,quantity:number)=>void}) {
  const [sku,setSku]=useState("");
  const product=store.products.find((item)=>item.sku===sku);
  return <><Header title="Inventory" detail="See stock on hand, projected demand, and recent stock movements."/>
    <section className="panel"><PanelHead title="Stock on hand" detail="7-day moving-average forecast from up to 14 completed sales days."/><div className="table-scroll"><table><thead><tr><th>Product</th><th>On hand</th><th>Forecast</th><th>Observed days</th><th>Outlook</th></tr></thead><tbody>{store.products.map((item)=><tr key={item.sku}><th scope="row">{item.label}<small>{item.sku} · {item.packUnits} per supplier pack</small></th><td>{item.onHand}</td><td>{item.forecastUnits??"—"}</td><td>{item.observedDays}</td><td>{item.forecastUnits==null?<Badge tone="neutral">No history</Badge>:item.forecastUnits>item.onHand?<Badge tone="amber">{item.forecastUnits-item.onHand} short</Badge>:<Badge>Covered</Badge>}{item.lowConfidence&&<small>Limited history</small>}</td></tr>)}</tbody></table></div></section>
    <div className="split"><section className="panel"><PanelHead title="Recent movements"/>{store.movements.length?<ul className="watch">{store.movements.slice(0,6).map((item,index)=><li key={`${item.occurredAt}-${item.sku}-${index}`}><div><strong>{store.products.find((p)=>p.sku===item.sku)?.label??item.sku}</strong><small>{item.kind}</small></div><Badge tone={item.units<0?"neutral":"mint"}>{item.units>0?"+":""}{item.units} units</Badge></li>)}</ul>:<p>Receipts and sales will appear here.</p>}</section>
    <section className="panel"><PanelHead title="Record a sale"/><form className="stack" onSubmit={(event)=>{event.preventDefault();sale(sku,Number(value(new FormData(event.currentTarget),"quantity")));}}><label>Product<select required value={sku} onChange={(event)=>setSku(event.target.value)}><option value="">Select product</option>{store.products.map((item)=><option value={item.sku} key={item.sku}>{item.label} · {item.onHand} on hand</option>)}</select></label><label>Units sold<input name="quantity" type="number" min="1" step="1" max={product?.onHand} defaultValue="1" required/></label><button className="primary" disabled={busy||!product||product.onHand<1}>Record sale</button></form></section></div>
  </>;
}

function InvoicePage({store,draft,busy,saved,load,review,edit,confirm,open}:{store:Store;draft?:Invoice;busy:boolean;saved:boolean;load:(key?:string)=>void;review:(form:FormData)=>void;edit:()=>void;confirm:()=>void;open:(page:Page)=>void}) {
  const [accepted,setAccepted]=useState(false);
  const [operatorKey,setOperatorKey]=useState("");
  const posted=draft?.status?.toLowerCase()==="posted"||draft?.status?.toLowerCase()==="confirmed";
  const source=<a className="secondary" href="/api/v1/invoice-sample" target="_blank" rel="noreferrer">View source PDF <span aria-hidden="true">↗</span></a>;
  return <><Header title="Supplier invoices" detail="Review extracted details, match products, and post received stock."/>
    {!draft?<section className="panel empty"><span className="tile mint"><Icon name="invoice"/></span><h2>Sample supplier invoice</h2><p>Review saved extraction from a synthetic PDF. Stock changes only after you confirm the invoice.</p><div className="actions"><button className="primary" disabled={busy} onClick={()=>load()}>Load sample invoice</button>{source}</div>
      <details className="operator"><summary>Operator access</summary><form className="stack" onSubmit={(event)=>{event.preventDefault();load(operatorKey);setOperatorKey("");}}><label>Operator key<input required type="password" autoComplete="off" value={operatorKey} onChange={(event)=>setOperatorKey(event.target.value)}/></label><button className="secondary" disabled={busy}>Run live synthetic extraction</button></form></details></section>:
      <section className="panel"><PanelHead title={draft.supplier??"Invoice draft"} detail={`${draft.invoiceNumber??"Draft"} · ${draft.invoiceDate?date(draft.invoiceDate):"Date required"}`} action={<Badge tone={posted?"mint":"neutral"}>{posted?"Posted to inventory":draft.source.toLowerCase().includes("live")?"Live Gemini extraction":"Saved Gemini extraction"}</Badge>}/><div className="source">{source}</div>
        {posted?<div className="callout posted"><span className="tile mint"><Icon name="check"/></span><div><h2>Stock posted successfully</h2><p>The confirmed units are reflected in inventory.</p></div><button className="secondary" disabled={busy} onClick={()=>load()}>Review same sample again</button><button className="primary" onClick={()=>open("inventory")}>View inventory</button></div>:<>
          <form onChange={()=>{edit();setAccepted(false);}} onSubmit={(event)=>{event.preventDefault();review(new FormData(event.currentTarget));}}><fieldset disabled={busy}>
            <div className="fields"><label>Supplier<input required name="supplier" defaultValue={draft.supplier??""}/></label><label>Invoice number<input required name="invoiceNumber" defaultValue={draft.invoiceNumber??""}/></label><label>Invoice date<input name="invoiceDate" type="date" required defaultValue={draft.invoiceDate??""}/></label><label>Invoice total (₹)<input required name="totalPaise" type="number" min="0" step=".01" defaultValue={draft.totalPaise==null?"":draft.totalPaise/100}/></label></div>
            <div className="invoice-lines">{draft.lines.map((line,index)=><div className="fields line" key={index}><label>Invoice line<input required name={`label-${index}`} defaultValue={line.label}/></label><label>Units<input name={`quantity-${index}`} type="number" required min="1" step="1" defaultValue={line.quantity}/></label><label>Price per unit (₹)<input required name={`price-${index}`} type="number" min="0" step=".01" defaultValue={line.unitPricePaise==null?"":line.unitPricePaise/100}/></label><label>Catalog match<select name={`sku-${index}`} required defaultValue={line.reviewRequired?"":line.sku??""}><option value="">Choose product</option>{line.candidates.map((candidate)=><option value={candidate.sku} key={candidate.sku}>{candidate.label} · suggested</option>)}{store.products.filter((product)=>!line.candidates.some((candidate)=>candidate.sku===product.sku)).map((product)=><option value={product.sku} key={product.sku}>{product.label}</option>)}</select>{line.reviewRequired&&<small>Review required</small>}</label></div>)}</div>
            <button className="secondary">Save reviewed invoice</button>
          </fieldset></form><div className="confirm-strip"><label><input type="checkbox" checked={accepted&&saved} disabled={!saved||busy} onChange={(event)=>setAccepted(event.target.checked)}/> I checked the product matches, quantities, and prices.</label><button className="primary" disabled={!accepted||!saved||busy} onClick={confirm}><Icon name="check"/> Confirm and post stock</button></div>
        </>}
      </section>}
  </>;
}

function PlanStatus({result}: {result: Plan}) {
  const optimal = result.status === "OPTIMAL" && result.primaryOptimal && result.tieBreakComplete;
  const label = optimal ? "Optimal" : result.status === "FEASIBLE" ? "Feasible · best found" :
    result.status === "OPTIMAL" ? "Optimality unverified" : result.status.toLowerCase().replaceAll("_", " ");
  return <Badge tone={optimal ? "mint" : "amber"}>{label}</Badge>;
}

function ComparisonCard({label, budget, outcome}: {label:string; budget:number; outcome:BudgetOutcome}) {
  const result = "result" in outcome ? outcome.result : undefined;
  const order = result && (result.status === "OPTIMAL" || result.status === "FEASIBLE") ? result.plan : null;
  return <article className="comparison-card">
    <header>
      <h3>{label} <span>{money(budget)}</span></h3>
      {result ? <PlanStatus result={result}/> : <Badge tone="amber">Request failed</Badge>}
    </header>
    {order ? <dl>
      <div><dt>Spend</dt><dd>{money(order.spendPaise)}</dd></div>
      <div><dt>Modeled contribution</dt><dd>{money(order.contributionPaise)}</dd></div>
      <div><dt>Uncovered demand</dt><dd>{numberFormat.format(order.uncoveredUnits)} units</dd></div>
      <div><dt>Budget remaining</dt><dd>{money(budget - order.spendPaise)}</dd></div>
    </dl> : <p>{"error" in outcome ? outcome.error : "No purchase recommendation was returned for this budget."}</p>}
  </article>;
}

function BudgetComparison({comparison, busy, compare, reconnect}: {comparison?:Comparison; busy:boolean; compare:(budgets:BudgetPair)=>void; reconnect:()=>void}) {
  const [first, setFirst] = useState("1000");
  const [second, setSecond] = useState("2000");
  const [validation, setValidation] = useState(false);
  const comparing = Boolean(comparison && !comparison.outcomes);

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const budgets: BudgetPair = [paise(first), paise(second)];
    const valid = budgets.every((amount) => Number.isSafeInteger(amount) && amount >= 0 && amount <= 1_000_000);
    setValidation(!valid);
    if (valid) compare(budgets);
  }

  return <section className="panel budget-comparison">
    <PanelHead title="Compare two budgets" detail="See how two spending limits change the order and forecast shortfall."/>
    <form onSubmit={submit} className="comparison-form">
      <label>Budget A (₹)<input type="number" required min="0" max="10000" step=".01" value={first} disabled={busy} onChange={(event) => {setFirst(event.target.value);setValidation(false);}}/></label>
      <label>Budget B (₹)<input type="number" required min="0" max="10000" step=".01" value={second} disabled={busy} onChange={(event) => {setSecond(event.target.value);setValidation(false);}}/></label>
      <button type="submit" className="secondary" disabled={busy}>{comparing ? "Comparing budgets…" : "Compare budgets"}</button>
    </form>
    {validation && <p role="alert">Enter values from ₹0 to ₹10,000 with up to two decimal places.</p>}
    {comparing && <p role="status">Calculating both purchase plans.</p>}
    {comparison?.outcomes && <>
      <div className="comparison-grid">
        <ComparisonCard label="Budget A" budget={comparison.budgets[0]} outcome={comparison.outcomes[0]}/>
        <ComparisonCard label="Budget B" budget={comparison.budgets[1]} outcome={comparison.outcomes[1]}/>
      </div>
      {comparison.outcomes.some((outcome) => "error" in outcome && outcome.reconnect) &&
        <button className="text-button" type="button" disabled={busy} onClick={reconnect}>Reconnect</button>}
      <p className="planner-note">Contribution and demand are projections based on synthetic sales.</p>
    </>}
  </section>;
}

function Planner({store,result,busy,solve,comparison,compare,reconnect}:{store:Store;result?:Plan;busy:boolean;solve:(budget:number)=>void;comparison?:Comparison;compare:(budgets:BudgetPair)=>void;reconnect:()=>void}) {
  const [budget,setBudget]=useState("1000");
  const order=result?.plan;
  function submit(event:FormEvent<HTMLFormElement>) {event.preventDefault();const amount=paise(budget);if(Number.isSafeInteger(amount)) solve(amount);}
  return <><Header title="Purchase planner" detail="Use your budget to cover forecast shortages with supplier packs."/>
    <section className="panel"><PanelHead title="Set your purchase budget" detail="Recommendations account for stock on hand and forecast demand in the next 7 days."/><form className="budget-form" onSubmit={submit}><label>Budget (₹)<input type="number" required min="0" max="10000" step=".01" value={budget} onChange={(event)=>setBudget(event.target.value)}/></label><button className="primary" disabled={busy}><Icon name="planner"/> Generate purchase plan</button></form><div className="actions presets">{[500,1000,2000].map((preset)=><button type="button" key={preset} className={`badge ${Number(budget)===preset?"mint":"neutral"}`} onClick={()=>setBudget(String(preset))}>{money(preset*100)}</button>)}</div></section>
    {result&&<section className="panel"><PanelHead title="Recommended order" detail={`Budget used for this plan: ${money(result.budgetPaise)}`} action={<PlanStatus result={result}/>}/>
      {order?<><div className="plan-metrics"><div><small>Order total</small><strong>{money(order.spendPaise)}</strong></div><div><small>Budget remaining</small><strong>{money(result.budgetPaise-order.spendPaise)}</strong></div><div><small>Modeled contribution</small><strong>{money(order.contributionPaise)}</strong></div><div><small>Uncovered demand</small><strong>{order.uncoveredUnits} units</strong></div></div>
      {order.lines.some((line)=>line.packs>0)?<div className="table-scroll"><table><thead><tr><th>Product</th><th>Supplier packs</th><th>Shortfall covered</th><th>Pack surplus</th></tr></thead><tbody>{order.lines.filter((line)=>line.packs>0).map((line)=>{const product=store.products.find((item)=>item.sku===line.sku);return <tr key={line.sku}><th scope="row">{product?.label??line.sku}</th><td>{line.packs}</td><td>{line.coveredUnits} units</td><td>{product?Math.max(0,line.packs*product.packUnits-line.coveredUnits):"—"}</td></tr>;})}</tbody></table></div>:<p>No packs are recommended under these conditions.</p>}
      {result.status==="FEASIBLE"&&<p>{result.primaryOptimal&&!result.tieBreakComplete?"The contribution objective was proved optimal. The time limit stopped the remaining tie-break.":"A valid plan was found before the time limit. Optimality was not proved."}</p>}
      {result.greedyBaseline&&<p className="planner-note">The greedy comparison modeled {money(result.greedyBaseline.contributionPaise)} at {money(result.greedyBaseline.spendPaise)} spend. Both results are projections based on synthetic sales.</p>}</>:<p>The solver returned no purchase recommendation. Adjust the budget or try again.</p>}
    </section>}
    <BudgetComparison comparison={comparison} busy={busy} compare={compare} reconnect={reconnect}/>
  </>;
}

export function Workspace({revision}:{revision?:string}) {
  const [page,setPage]=useState<Page>("overview");
  const [attempt,setAttempt]=useState(0);
  const [phase,setPhase]=useState<"loading"|"ready"|"unavailable">("loading");
  const [session,setSession]=useState<Session>();
  const [store,setStore]=useState<Store>();
  const [apiRevision,setApiRevision]=useState<string>();
  const [draft,setDraft]=useState<Invoice>();
  const [saved,setSaved]=useState(false);
  const [plan,setPlan]=useState<Plan>();
  const [comparison,setComparison]=useState<Comparison>();
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState<{text:string;error?:boolean}>();
  const lock=useRef(false);
  const keys=useRef(new Map<string,string>());

  useEffect(()=>{
    const abort=new AbortController();
    const deadline=performance.now()+90_000;
    async function connect() {
      while(!abort.signal.aborted&&performance.now()<deadline) {
        try {
          const signal=AbortSignal.any([abort.signal,AbortSignal.timeout(Math.min(8_000,Math.max(1,Math.ceil(deadline-performance.now()))))]);
          const health=await request<{ready:boolean;revision?:string}>("/health/ready",{signal,credentials:"omit"});
          if(!health.ready) throw new ApiError(503);
          let current:Session;
          try {current=await request<Session>("/demo/session",{signal});}
          catch(error) {if(!(error instanceof ApiError)||error.status!==401) throw error;current=await request<Session>("/demo/session",{signal,method:"POST",body:"{}"});}
          const dashboard=await request<Store>("/dashboard",{signal});
          if(!abort.signal.aborted) {setSession(current);setStore(dashboard);setApiRevision(health.revision);setPhase("ready");}
          return;
        } catch { /* A sleeping proxy may time out or return HTML. */ }
        if(abort.signal.aborted) return;
        await new Promise((resolve)=>setTimeout(resolve,Math.min(4_000,Math.max(0,deadline-performance.now()))));
      }
      if(!abort.signal.aborted) setPhase("unavailable");
    }
    void connect();
    return ()=>abort.abort();
  },[attempt]);

  function open(next:Page) {setPage(next);setNotice(undefined);window.scrollTo(0,0);}
  function reconnect() {setPhase("loading");setNotice(undefined);setPlan(undefined);setComparison(undefined);setAttempt((current)=>current+1);}
  async function run(action:()=>Promise<void>) {
    if(lock.current) return;
    lock.current=true;setBusy(true);setNotice(undefined);
    try {await action();} catch(error) {setNotice({text:explain(error),error:true});}
    finally {lock.current=false;setBusy(false);}
  }
  async function write<T>(path:string,payload:object) {
    const body=JSON.stringify(payload);
    const fingerprint=`${path}:${body}`;
    const key=keys.current.get(fingerprint)??crypto.randomUUID();
    keys.current.set(fingerprint,key);
    const result=await request<T>(path,{method:"POST",body,headers:{"Idempotency-Key":key}},session?.csrfToken);
    keys.current.delete(fingerprint);
    return result;
  }
  function loadInvoice(key?:string) {
    void run(async()=>{setDraft(await request<Invoice>("/invoices",{method:"POST",body:"{}",headers:key?{Authorization:`Bearer ${key}`}:undefined},session?.csrfToken));setSaved(false);});
  }
  function saveInvoice(form:FormData) {
    if(!draft) return;
    void run(async()=>{
      const totalPaise=paise(value(form,"totalPaise"));
      const lines=draft.lines.map((_line,i)=>({label:value(form,`label-${i}`),quantity:Number(value(form,`quantity-${i}`)),unitPricePaise:paise(value(form,`price-${i}`)),sku:value(form,`sku-${i}`)}));
      if(!Number.isSafeInteger(totalPaise)||lines.some((line)=>!Number.isSafeInteger(line.quantity)||!Number.isSafeInteger(line.unitPricePaise))) throw new Error("Use whole quantities and prices with up to two decimal places.");
      const body=JSON.stringify({expectedVersion:draft.version,supplier:value(form,"supplier"),invoiceNumber:value(form,"invoiceNumber"),invoiceDate:value(form,"invoiceDate"),totalPaise,lines});
      setDraft(await request<Invoice>(`/invoices/${encodeURIComponent(draft.id)}`,{method:"PATCH",body},session?.csrfToken));
      setSaved(true);setNotice({text:"Review saved. Confirm the invoice below to post the stock."});
    });
  }
  async function refreshAfterWrite(message:string) {
    setPlan(undefined);
    setComparison(undefined);
    try {setStore(await request<Store>("/dashboard"));setNotice({text:message});}
    catch {setNotice({text:`${message} Reconnect to reload inventory.`,error:true});}
  }
  function postInvoice() {
    if(!draft||!saved) return;
    void run(async()=>{const result=await write<{status:string}>(`/invoices/${encodeURIComponent(draft.id)}/confirm`,{expectedVersion:draft.version});setDraft({...draft,status:result.status});setSaved(false);await refreshAfterWrite("Invoice posted.");});
  }
  function record(sku:string,quantity:number) {void run(async()=>{await write("/sales",{lines:[{sku,quantity}]});await refreshAfterWrite(`${quantity} ${quantity===1?"unit":"units"} sold.`);});}
  function getPurchasePlan(budgetPaise:number) {
    return request<Plan>("/purchase-plans",{method:"POST",body:JSON.stringify({budgetPaise})},session?.csrfToken);
  }
  function optimize(budgetPaise:number) {void run(async()=>{setPlan(await getPurchasePlan(budgetPaise));});}
  function compareBudgets(budgets: BudgetPair) {
    void run(async () => {
      setComparison({budgets});
      async function fetchOutcome(budget: number): Promise<BudgetOutcome> {
        try { return {result: await getPurchasePlan(budget)}; }
        catch (error) {
          const reconnect = error instanceof ApiError && (error.status === 401 || error.status === 403);
          return {error: reconnect ? "The session could not authorize this plan." : explain(error), reconnect};
        }
      }
      const first = await fetchOutcome(budgets[0]);
      const second = budgets[0] === budgets[1] ? first : await fetchOutcome(budgets[1]);
      setComparison({budgets, outcomes:[first, second]});
    });
  }

  return <div className="workspace"><a className="skip" href="#content">Skip to content</a>
    <aside className="sidebar"><div className="brand"><span className="tile brand-mark"><Icon name="shop"/></span><strong>Kirana<span>IQ</span></strong></div><nav aria-label="Workspace">{nav.map((item)=><button key={item.key} aria-current={page===item.key?"page":undefined} className={page===item.key?"active":""} onClick={()=>open(item.key)}><Icon name={item.icon}/>{item.label}</button>)}</nav><div className="store-name"><span className="tile"><Icon name="shop"/></span><div><strong>Sample Kirana</strong><small>Demo workspace</small></div></div></aside>
    <div className="shell"><header className="topbar"><span>{nav.find((item)=>item.key===page)?.label}</span><Badge tone="demo"><i/> Synthetic demo data</Badge></header><main id="content" tabIndex={-1}>
      {phase!=="ready"||!store?<><Header title="Store overview" detail="See what’s selling, track stock, and plan your next purchase."/><section className="panel empty" role="status"><span className="tile mint"><Icon name="shop"/></span><h2>{phase==="unavailable"?"Store service is unavailable":"Connecting to your demo store"}</h2><p>{phase==="unavailable"?"The API did not respond within the startup window.":"This can take about a minute if the service is waking up."}</p>{phase==="unavailable"&&<button className="primary" onClick={reconnect}>Try again</button>}</section></>:<>
        {notice&&<div className={`notice ${notice.error?"error":"success"}`} role={notice.error?"alert":"status"}>{notice.text}{notice.error&&<button className="text-button" onClick={reconnect}>Reconnect</button>}</div>}
        {page==="overview"&&<Overview store={store} open={open}/>}
        {page==="inventory"&&<Inventory store={store} busy={busy} sale={record}/>}
        {page==="invoices"&&<InvoicePage key={`${draft?.id??"start"}:${draft?.version??0}`} store={store} draft={draft} busy={busy} saved={saved} load={loadInvoice} review={saveInvoice} confirm={postInvoice} edit={()=>setSaved(false)} open={open}/>}
        {page==="planner"&&<Planner store={store} result={plan} busy={busy} solve={optimize} comparison={comparison} compare={compareBudgets} reconnect={reconnect}/>}
      </>}
      {(revision||apiRevision)&&<footer>Deployment <span title={revision}>{revision?.slice(0,7)??"local"}</span> · API <span title={apiRevision}>{apiRevision?.slice(0,7)??"pending"}</span></footer>}
    </main></div></div>;
}
