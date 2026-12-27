import MealSuggestions from "./MealSuggestions.jsx";
import React, {useState, useEffect, useRef} from 'react';
import {createRoot} from 'react-dom/client';
import './styles.css';

const cities = ['Delhi','Mumbai','Bengaluru','Chennai','Hyderabad','Pune'];
const diets = [['veg','Vegetarian'],['jain','Jain'],['eggetarian','Eggetarian'],['nonveg','Non-vegetarian']];
const allergens = ['peanut','dairy','egg','gluten','shellfish','soy','tree_nut'];
const cityCenters = {Delhi:[28.6139,77.2090],Mumbai:[19.0760,72.8777],Bengaluru:[12.9716,77.5946],Chennai:[13.0827,80.2707],Hyderabad:[17.3850,78.4867],Pune:[18.5204,73.8567]};
const stages = ['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED'];
const rupee = value => '₹' + Number(value ?? 0).toLocaleString('en-IN');
const pretty = value => String(value ?? '').replaceAll('_',' ');
const session = () => crypto.randomUUID();
const emptyCart = {items:[],subtotal:0,total_items:0,warnings:[]};
const greeting = {role:'assistant',text:'Tell me what you’re craving. I can find dishes that fit your preferences, help adjust your cart and show an order preview before you decide.'};
const nav = [['chat','✳','Genie chat'],['rescue','◈','Rescue deals'],['taste','★','Taste profile'],['orders','▤','My orders'],['profile','●','My profile']];
const prompts = ['Spicy vegetarian food under ₹300 without peanuts','Something mild within 30 minutes','Find Jain food under ₹250','Show my cart'];

function errorText(data, fallback='Request failed') {
  const d = data?.detail ?? data?.message ?? fallback;
  if (Array.isArray(d)) return d.map(x => (x.loc?.slice(1).join('.') || 'Field') + ': ' + x.msg).join('; ');
  return typeof d === 'string' ? d : d.message ?? JSON.stringify(d);
}
async function api(path,token='',method='GET',body) {
  const res = await fetch(path,{method,headers:{...(token?{Authorization:'Bearer '+token}:{}),...(body!==undefined?{'Content-Type':'application/json'}:{})},...(body!==undefined?{body:JSON.stringify(body)}:{})});
  let data; try { data=await res.json(); } catch { data={detail:'Invalid response from server'}; }
  if (!res.ok) throw new Error(errorText(data,'HTTP '+res.status));
  return data;
}
function Preferences({value,onChange}) {
  const field=(k,v)=>onChange({...value,[k]:v});
  return <div className="form-grid">
    <label>City<select value={value.city} onChange={e=>field('city',e.target.value)}>{cities.map(c=><option key={c}>{c}</option>)}</select></label>
    <label>Diet<select value={value.diet} onChange={e=>field('diet',e.target.value)}>{diets.map(([v,label])=><option key={v} value={v}>{label}</option>)}</select></label>
    <label className="wide">Budget (₹)<input type="number" min="1" max="100000" required value={value.budget} onChange={e=>field('budget',e.target.value)}/></label>
    <fieldset className="wide"><legend>Avoid allergens</legend><div className="chips">{allergens.map(a=><label className={'chip '+(value.allergens.includes(a)?'selected':'')} key={a}><input type="checkbox" checked={value.allergens.includes(a)} onChange={e=>field('allergens',e.target.checked?[...value.allergens,a]:value.allergens.filter(x=>x!==a))}/>{pretty(a)}</label>)}</div></fieldset>
  </div>;
}
function SignIn({onToken}) {
  const [mode,setMode]=useState('login'),[busy,setBusy]=useState(false),[err,setErr]=useState('');
  const [form,setForm]=useState({name:'',email:'',password:'',city:'Delhi',diet:'veg',allergens:[],budget:500});
  const submit=async(e,demo=false)=>{
    e.preventDefault();setErr('');setBusy(true);
    try{
      const prefs={city:form.city,diet:form.diet,allergens:form.allergens,budget:Number(form.budget)};
      const path=demo?'/api/eval/token':mode==='login'?'/api/auth/login':'/api/auth/register';
      const payload=demo?prefs:mode==='login'?{email:form.email,password:form.password}:{name:form.name,email:form.email,password:form.password,...prefs};
      const result=await api(path,'','POST',payload);
      if(!result.token)throw new Error('No login token returned.');
      onToken(result.token);
    }catch(e){setErr(e.message)}finally{setBusy(false)}
  };
  return <main className="auth-layout"><section className="auth-banner"><div className="brand"><span className="brand-mark">✳</span>twiggy<span>genie</span></div><div className="auth-hero"><p className="eyebrow">FOOD, YOUR WAY</p><h1>Good food.<br/>Good choices.</h1><p>One conversation to find your next meal, on your terms. Your diet, budget and preferences come first.</p><div className="auth-feature"><span>◈</span><div><b>Rescue good food</b><small>Discover limited-time simulated surplus deals.</small></div></div><div className="auth-feature"><span>★</span><div><b>Make every meal count</b><small>Rate delivered dishes to personalize your next order.</small></div></div></div><p className="auth-note">Local intelligence · Simulated food ordering</p></section>
  <section className="auth-form"><div className="auth-card"><p className="eyebrow">WELCOME TO TWIGGY</p><h2>{mode==='login'?'Welcome back':'Create your account'}</h2><p className="muted">Your own food assistant, ready when you are.</p>
   <div className="tabs"><button className={mode==='login'?'active':''} onClick={()=>{setMode('login');setErr('')}}>Sign in</button><button className={mode==='register'?'active':''} onClick={()=>{setMode('register');setErr('')}}>Register</button></div>
   <form onSubmit={e=>submit(e)}>
   {mode==='register'&&<label>Name<input required value={form.name} onChange={e=>setForm({...form,name:e.target.value})}/></label>}
   <label>Email<input type="email" required autoComplete="email" value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/></label>
   <label>Password<input type="password" required minLength={mode==='register'?8:1} autoComplete={mode==='register'?'new-password':'current-password'} value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/></label>
   {mode==='register'&&<Preferences value={form} onChange={setForm}/>}
   {err&&<p role="alert" className="error">{err}</p>}
   <button className="primary full" disabled={busy} type="submit">{busy?'Please wait…':mode==='login'?'Sign in':'Create account'} <span>→</span></button>
   </form><div className="or">or explore a fresh test account</div><button className="outline full" disabled={busy} onClick={e=>submit(e,true)}>Try demo — {form.city}, {pretty(form.diet)}</button><p className="tiny muted">Demo creates a separate simulated user; no payment or real delivery.</p>
   </div></section></main>;
}
function FoodCard({dish,index,onSelect,deal=false,disabled=false}) {
  return <article className="food-card"><div className="food-top"><span className="diet-indicator"><i className={dish.veg_type==='veg'?'veg':'other'}/> {pretty(dish.veg_type)}</span>{deal?<span className="discount">{dish.discount_percent}% OFF</span>:<span className="rating">★ {Number(dish.dish_rating||0).toFixed(1)}</span>}</div><h3>{dish.dish_name}</h3><p className="muted">{dish.restaurant_name}</p><div className="food-meta"><span>◷ {dish.delivery?.delivery_minutes!=null?dish.delivery.delivery_minutes+' min':'ETA pending'}</span><span>{pretty(dish.spice_category)}</span></div><div className="allergy-line">Allergens: {dish.allergens?.length?dish.allergens.map(pretty).join(', '):'none listed'}</div><div className="food-bottom"><div><strong>{rupee(dish.total_price??dish.price)}</strong>{deal&&<del>{rupee(dish.original_price)}</del>}</div><button className="small-btn" disabled={disabled} onClick={onSelect}>{deal?'Find with Genie':'Add option '+(index+1)} →</button></div>{deal&&<p className="tiny muted">{dish.remaining_stock} portions left · simulated inventory</p>}</article>;
}
function Cart({cart,profile,busy,send,approval}) {
  const budget=cart.budget??profile.budget;
  const pct=Math.min(100,Math.max(0,100*(cart.subtotal??0)/Math.max(budget,1)));
  return <aside className="cart panel"><div className="panel-head"><div><p className="eyebrow">YOUR BAG</p><h2>Live cart</h2></div><span className="count">{cart.total_items||0}</span></div>
  {cart.items?.length? <div className="cart-items">{cart.items.map(item=><div className="cart-item" key={item.id}><div className="food-symbol">✳</div><div><b>{item.dish_name}</b><small>{item.restaurant_name}</small><small>{item.quantity} × {rupee(item.unit_price)}</small></div><strong>{rupee(item.total_price)}</strong></div>)}</div>:<div className="empty"><span>▱</span><b>Your cart is empty</b><p>Find a dish with Genie to get started.</p></div>}
  <div className="cart-total"><span>Subtotal</span><b>{rupee(cart.subtotal)}</b></div><div className="budget"><div><span>Saved budget</span><b>{rupee(budget)}</b></div><div className="progress"><i style={{width:pct+'%',background:cart.subtotal>budget?'#c33d37':''}}/></div><small>{rupee(Math.max(0,budget-cart.subtotal))} remaining</small></div>
  {cart.warnings?.map((w,i)=><p className="warning" key={i}>{w}</p>)}
  <button className="primary full" disabled={busy||!cart.items?.length} onClick={()=>send('Order it')}>Review order →</button>
  {approval&&<div className="approval"><b>{approval==='extra'?'Additional approval required':'Preview ready'}</b><button className="primary full" disabled={busy} onClick={()=>send(approval==='extra'?'Confirm expensive order':'Yes')}>Confirm order</button><button className="outline full" disabled={busy} onClick={()=>send('No')}>Do not order</button></div>}
  {cart.items?.length>0&&<button className="text-btn" disabled={busy} onClick={()=>send('Clear cart')}>Clear cart</button>}
  <p className="tiny muted">Prices and availability are rechecked at checkout. Orders are simulated.</p></aside>;
}
function Trace({events,busy}) {
  return <section className="panel trace"><div className="panel-head"><div><p className="eyebrow">UNDER THE HOOD</p><h2>MCP trace</h2></div><span className="status-dot"/></div>{!events.length?<p className="muted tiny">Tool calls appear here as Genie works.</p>:<div>{events.map((t,i)=><details className="trace-row" key={i}><summary><span className={'trace-icon '+(t.status==='failed'?'failed':t.status==='running'?'running':'')}>{t.status==='running'?'…':t.status==='failed'?'×':'✓'}</span><span>{t.tool}</span><small>{t.time!=null?t.time+'s':t.status}</small></summary><pre>{JSON.stringify(t.arguments||{},null,2)}</pre></details>)}</div>}{busy&&<p className="tiny muted">Processing your request…</p>}</section>;
}
function OrderList({orders,onRefresh}) {
  return <section className="content-page"><div className="section-title"><div><p className="eyebrow">DELIVERY</p><h1>My orders</h1><p>Track your simulated deliveries. Status refreshes automatically.</p></div><button className="outline" onClick={onRefresh}>Refresh</button></div>
  {!orders.length&&<div className="panel empty"><span>▤</span><b>No orders yet</b><p>Place an order using Genie.</p></div>}
  {orders.map(o=><article className="panel order-card" key={o.order_id}><div className="panel-head"><div><b>Order #{o.order_id.slice(0,8)}</b><p className="muted tiny">{o.created_at?new Date(o.created_at).toLocaleString():'Simulated delivery'}</p></div><span className="pill">{pretty(o.status)}</span></div><div className="order-items">{o.items?.map((i,j)=><p key={j}>{i.quantity} × {i.dish_name} <b>{rupee(i.total_price)}</b></p>)}</div>{o.status!=='CANCELLED'&&<div className="timeline">{stages.map((s,i)=><div key={s} className={i<=stages.indexOf(o.status)?'complete':''}><i>{i<=stages.indexOf(o.status)?'✓':i+1}</i><small>{pretty(s)}</small></div>)}</div>}<div className="cart-total"><span>Total</span><b>{rupee(o.total)}</b></div>{o.simulation_remaining_seconds>0&&<small className="muted">Simulation remaining: {o.simulation_remaining_seconds}s</small>}</article>)}</section>;
}
function Taste({token,eligible,profile,onRefresh}) {
  const [ratings,setRatings]=useState({}),[err,setErr]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false);
  const values=id=>ratings[id]||{rating:5,taste_rating:5,portion_rating:5,spice_satisfaction:5,comment:''};
  const submit=async id=>{setBusy(true);setErr('');setNotice('');try{await api('/api/reviews',token,'POST',{order_item_id:id,...values(id)});setNotice('Rating saved. Your taste preferences have been updated.');await onRefresh();}catch(e){setErr(e.message)}finally{setBusy(false)}};
  return <section className="content-page"><div className="section-title"><div><p className="eyebrow">MADE FOR YOU</p><h1>Twiggy Taste</h1><p>Every verified food rating helps personalize safe recommendations.</p></div></div>
  <div className="panel taste-summary"><div><p className="eyebrow">VERIFIED REVIEWS</p><h2>{profile?.total_reviews??0}</h2></div><div><b>{profile?.personalization_enabled?'Personalization active':'Your taste profile starts here'}</b><p>{profile?.favorite_cuisines?.length?profile.favorite_cuisines.map(pretty).join(' · '):'Rate a delivered dish to build your preferences.'}</p></div></div>
  {notice&&<p className="notice">{notice}</p>}{err&&<p role="alert" className="error">{err}</p>}
  <h2>Rate delivered food</h2>{!eligible.length&&<div className="panel empty"><span>★</span><b>No dishes to rate yet</b><p>Only delivered, unreviewed dishes are eligible.</p></div>}
  {eligible.map(item=><article className="panel review" key={item.order_item_id}><h3>{item.dish_name}</h3><form onSubmit={e=>{e.preventDefault();submit(item.order_item_id)}}><div className="form-grid">{[['rating','Overall quality'],['taste_rating','Taste'],['portion_rating','Portion'],['spice_satisfaction','Spice satisfaction']].map(([k,n])=><label key={k}>{n}<select value={values(item.order_item_id)[k]} onChange={e=>setRatings({...ratings,[item.order_item_id]:{...values(item.order_item_id),[k]:Number(e.target.value)}})}>{[5,4,3,2,1].map(n=><option key={n} value={n}>{'★'.repeat(n)} ({n})</option>)}</select></label>)}</div><label>Comment (optional)<textarea maxLength={1000} value={values(item.order_item_id).comment} onChange={e=>setRatings({...ratings,[item.order_item_id]:{...values(item.order_item_id),comment:e.target.value}})}/></label><button type="submit" className="primary" disabled={busy}>Save verified rating</button></form></article>)}</section>;
}
function Profile({token,profile,onProfile}) {
 const [draft,setDraft]=useState({...profile,allergens:profile.allergens||[]}),[addresses,setAddresses]=useState([]),[message,setMessage]=useState(''),[err,setErr]=useState(''),[busy,setBusy]=useState(false);
 const [address,setAddress]=useState({label:'Home',address:'',latitude:'',longitude:'',is_default:true});
 const load=async()=>{try{const x=await api('/api/addresses',token);setAddresses(Array.isArray(x)?x:x.addresses||x.items||[])}catch(e){setErr(e.message)}};
 useEffect(()=>{load()},[token]);
 const save=async e=>{e.preventDefault();setBusy(true);setErr('');setMessage('');try{const p=await api('/api/profile/me',token,'PATCH',{name:draft.name,city:draft.city,diet:draft.diet,allergens:draft.allergens,budget:Number(draft.budget)});onProfile(p);setMessage('Preferences saved. A new chat session has started.')}catch(e){setErr(e.message)}finally{setBusy(false)}};
 const addAddress=async e=>{e.preventDefault();setBusy(true);setErr('');setMessage('');try{await api('/api/addresses',token,'POST',{...address,city:profile.city,latitude:Number(address.latitude),longitude:Number(address.longitude)});await load();setAddress({...address,address:''});setMessage('Delivery address saved.')}catch(e){setErr(e.message)}finally{setBusy(false)}};
 return <section className="content-page"><div className="section-title"><div><p className="eyebrow">YOUR SETTINGS</p><h1>My profile</h1><p>Preferences determine which dishes are eligible.</p></div></div>{err&&<p role="alert" className="error">{err}</p>}{message&&<p className="notice">{message}</p>}
 <div className="panel settings"><h2>Food preferences</h2><form onSubmit={save}><label>Name<input value={draft.name||''} onChange={e=>setDraft({...draft,name:e.target.value})}/></label><Preferences value={draft} onChange={setDraft}/><button className="primary" disabled={busy}>Save preferences</button></form></div>
 <div className="panel settings"><h2>Delivery addresses</h2>{addresses.map(a=><p key={a.id}><b>{a.label}</b> · {a.address} {a.is_default&&<span className="pill">Default</span>}</p>)}<form onSubmit={addAddress}><label>Label<input required value={address.label} onChange={e=>setAddress({...address,label:e.target.value})}/></label><label>Address<input required value={address.address} onChange={e=>setAddress({...address,address:e.target.value})}/></label><p className="tiny muted">Coordinates are used for delivery estimates. Enter actual coordinates or use the city center for simulated testing.</p><button type="button" className="outline" onClick={()=>{const point=cityCenters[profile.city]||cityCenters.Delhi;setAddress({...address,latitude:point[0],longitude:point[1]})}}>Use simulated city-center coordinates</button><div className="form-grid"><label>Latitude<input type="number" step="any" min="-90" max="90" required value={address.latitude} onChange={e=>setAddress({...address,latitude:e.target.value})}/></label><label>Longitude<input type="number" step="any" min="-180" max="180" required value={address.longitude} onChange={e=>setAddress({...address,longitude:e.target.value})}/></label></div><label className="check"><input type="checkbox" checked={address.is_default} onChange={e=>setAddress({...address,is_default:e.target.checked})}/> Make default</label><button type="submit" className="primary" disabled={busy}>Save address</button></form></div></section>;
}
function Dashboard({token,profile,setProfile,onLogout}) {
 const [tab,setTab]=useState('chat'),[sessionId,setSessionId]=useState(session),[messages,setMessages]=useState([greeting]),[input,setInput]=useState(''),[busy,setBusy]=useState(false),[events,setEvents]=useState([]),[cart,setCart]=useState(emptyCart),[recommendations,setRecommendations]=useState([]),[approval,setApproval]=useState(null),[offers,setOffers]=useState([]),[orders,setOrders]=useState([]),[eligible,setEligible]=useState([]),[taste,setTaste]=useState(null),[err,setErr]=useState(''),[offerLoading,setOfferLoading]=useState(false);
 const running=useRef(false),chatEnd=useRef(null);
 const refreshCart=async()=>{try{setCart(await api('/api/chat/cart',token))}catch(e){setErr(e.message)}};
 const refreshOrders=async()=>{try{const result=await api('/api/orders',token);setOrders(result.orders||[])}catch(e){setErr(e.message)}};
 const refreshTaste=async()=>{try{const [a,b]=await Promise.all([api('/api/reviews/eligible',token),api('/api/reviews/taste-profile',token)]);setEligible(a.items||[]);setTaste(b)}catch(e){setErr(e.message)}};
 const refreshOffers=async()=>{setOfferLoading(true);try{const r=await api('/api/rescue/offers?limit=20',token);setOffers(r.offers||[])}catch(e){setErr(e.message)}finally{setOfferLoading(false)}};
 useEffect(()=>{refreshCart();refreshOrders();const t=setInterval(refreshOrders,8000);return()=>clearInterval(t)},[token]);
 useEffect(()=>{if(tab==='rescue')refreshOffers();if(tab==='taste'){refreshOrders().then(refreshTaste)}if(tab==='orders')refreshOrders()},[tab]);
 useEffect(()=>{chatEnd.current?.scrollIntoView({behavior:'smooth',block:'end'})},[messages,recommendations,busy]);
 const newSession=()=>{if(running.current)return;setSessionId(session());setMessages([greeting]);setRecommendations([]);setEvents([]);setApproval(null);setErr('')};
 const profileChanged=p=>{setProfile(p);newSession();refreshCart()};
 const send=async raw=>{
   const message=String(raw??input).trim();if(!message||running.current)return;
   running.current=true;setBusy(true);setInput('');setErr('');setTab('chat');setEvents([]);setApproval(null);
   setMessages(old=>[...old,{role:'user',text:message}]);
   let complete=false;
   const onEvent=event=>{
     if(event.type==='tool_start')setEvents(old=>[...old,{tool:event.tool,arguments:event.arguments,status:'running'}]);
     if(event.type==='tool_end'){
       setEvents(old=>{const i=old.findLastIndex(t=>t.tool===event.tool&&t.status==='running');return old.map((t,j)=>j===i?{...t,status:event.success?'passed':'failed',time:event.latency_seconds}:t)});
       if(event.cart)setCart(event.cart);
     }
     if(event.type==='response'){
       const r=event.result;
       setMessages(old=>[...old,{role:'assistant',text:r.response||'No response.',time:r.latency_seconds,success:r.success}]);
       if(Array.isArray(r.data?.recommendations))setRecommendations(r.data.recommendations);
       if(r.success&&r.data?.requires_confirmation)setApproval(String(r.response).includes('CONFIRM EXPENSIVE ORDER')?'extra':'normal');
       else if(r.success&&String(r.response).includes('CONFIRM EXPENSIVE ORDER'))setApproval('extra');
       if(r.data?.cart_id&&Array.isArray(r.data.items)&&r.data.subtotal!=null&&!r.data.requires_confirmation)setCart(r.data);
     }
     if(event.type==='error')throw new Error(event.message);
     if(event.type==='done')complete=true;
   };
   try{
     const r=await fetch('/api/chat/stream',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({message,session_id:sessionId})});
     if(!r.ok){let e;try{e=await r.json()}catch{}throw new Error(errorText(e,'HTTP '+r.status))}
     if(!r.body)throw new Error('Streaming response unavailable.');
     const reader=r.body.getReader(),decoder=new TextDecoder();let buffer='';
     while(true){const {done,value}=await reader.read();buffer+=decoder.decode(value||new Uint8Array(),{stream:!done});const blocks=buffer.split(/\r?\n\r?\n/);buffer=blocks.pop()||'';for(const block of blocks){const payload=block.split(/\r?\n/).filter(x=>x.startsWith('data:')).map(x=>x.slice(5).trim()).join('\n');if(payload)onEvent(JSON.parse(payload))}if(done)break}
     if(!complete)throw new Error('Connection ended early. Check your cart and orders before retrying.');
   }catch(e){setErr(e.message);setMessages(old=>[...old,{role:'assistant',text:'I could not complete that request. Please check your cart or orders before retrying.',success:false}])}
   finally{await Promise.all([refreshCart(),refreshOrders()]);setBusy(false);running.current=false}
 };
 return <div className="app-shell">
 <aside className="sidebar"><div className="brand"><span className="brand-mark">✳</span>twiggy<span>genie</span></div><div className="nav-label">WORKSPACE</div><nav>{nav.map(([key,icon,label])=><button disabled={busy&&key!=='chat'} key={key} className={tab===key?'nav-active':''} onClick={()=>setTab(key)}><span>{icon}</span>{label}</button>)}</nav><div className="sidebar-bottom"><div className="local-status"><span className="status-dot"/><div><b>Local intelligence</b><small>No external LLM API</small></div></div><button className="logout" disabled={busy} onClick={onLogout}>Sign out ↗</button></div></aside>
 <main className="workspace"><header className="topbar"><div><span className="muted tiny">DELIVERING TO</span><b>⌖ {profile.city}</b></div><div className="top-right"><span className="pill">{diets.find(([d])=>d===profile.diet)?.[1]||profile.diet}</span><span className="avatar">{(profile.name||profile.email||'G')[0].toUpperCase()}</span></div></header>
 {err&&<div role="alert" className="error global-error">{err}<button onClick={()=>setErr('')} aria-label="Dismiss error">×</button></div>}
 {tab==='chat'?<div className="dashboard-grid"><section className="chat-area"><div className="chat-heading"><div><p className="eyebrow">YOUR FOOD ASSISTANT</p><h1>What are you craving?</h1><p className="muted">Find your next meal, your way.</p></div><button className="outline" disabled={busy} onClick={newSession}>New chat</button></div>
 <div className="preference-strip"><span>◉ {pretty(profile.diet)}</span><span>₹{profile.budget} budget</span><span>◈ {profile.allergens?.length?profile.allergens.map(pretty).join(', ')+' excluded':'No saved allergens'}</span></div>
 <div className="chat-scroll" aria-live="polite">{messages.map((m,i)=><div key={i} className={'message '+m.role}><div className="message-label">{m.role==='assistant'?'✳ Genie':'You'}{m.time!=null&&<small>{m.time}s</small>}</div><div className="bubble">{m.text}</div></div>)}
 {recommendations.length>0&&<div className="recommendation-grid">{recommendations.map((d,i)=><FoodCard key={d.dish_id} dish={d} index={i} disabled={busy} onSelect={()=>send('Add option '+(i+1))}/>)}</div>}
 {approval&&<div className="approval inline-approval"><b>{approval==='extra'?'Approve the amount again':'Review the preview above before ordering'}</b><div><button className="primary" disabled={busy} onClick={()=>send(approval==='extra'?'Confirm expensive order':'Yes')}>Confirm order</button><button className="outline" disabled={busy} onClick={()=>send('No')}>Not now</button></div></div>}
 {busy&&<div className="loading"><span/> <span/> <span/> Genie is working</div>}<div ref={chatEnd}/></div>
 {messages.length===1&&<MealSuggestions send={send} busy={busy}/>}
 {messages.length===1&&<div className="suggestions">{prompts.map(p=><button key={p} onClick={()=>send(p)} disabled={busy}>{p} ↗</button>)}</div>}
 <form className="composer" onSubmit={e=>{e.preventDefault();send(input)}}><textarea aria-label="Message Genie" placeholder="Ask for food, set a budget, or change your cart…" rows={2} maxLength={2000} value={input} disabled={busy} onChange={e=>setInput(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send(input)}}}/><button className="send-btn" type="submit" disabled={busy||!input.trim()} aria-label="Send message">↑</button></form><p className="tiny muted footer-note">Genie checks saved preferences. Review ingredients and the order preview before confirming.</p></section><div className="right-column"><Cart cart={cart} profile={profile} busy={busy} send={send} approval={approval}/><Trace events={events} busy={busy}/></div></div>:
 tab==='rescue'?<section className="content-page"><div className="rescue-hero"><p className="eyebrow">TWIGGY RESCUE</p><h1>Good food deserves<br/>a second chance.</h1><p>Limited-time, simulated surplus inventory. Discounts change as closing time approaches.</p><button className="light-btn" onClick={refreshOffers} disabled={offerLoading}>{offerLoading?'Refreshing…':'Refresh available deals ↗'}</button></div><div className="section-title"><h2>Available for your profile</h2><span className="muted">{offers.length} offers</span></div>{!offers.length&&<div className="empty panel"><b>No active deals right now</b><p>Deals appear near closing time. For demonstrations, generate a fresh simulated inventory.</p></div>}<div className="deals-grid">{offers.map(d=><FoodCard key={d.dish_id} dish={d} deal disabled={busy} onSelect={()=>send('Find '+d.dish_name+' under '+d.price+' rupees')}/>)}</div></section>:
 tab==='orders'?<OrderList orders={orders} onRefresh={refreshOrders}/>:
 tab==='taste'?<Taste token={token} eligible={eligible} profile={taste} onRefresh={refreshTaste}/>:
 <Profile token={token} profile={profile} onProfile={profileChanged}/>}
 </main></div>;
}
function App(){
 const [token,setToken]=useState(()=>sessionStorage.getItem('twiggy-token')||''),[profile,setProfile]=useState(null),[err,setErr]=useState('');
 const login=t=>{sessionStorage.setItem('twiggy-token',t);setToken(t);setErr('')};
 const logout=()=>{sessionStorage.removeItem('twiggy-token');setToken('');setProfile(null);setErr('')};
 useEffect(()=>{if(!token)return;let alive=true;api('/api/profile/me',token).then(p=>{if(alive)setProfile(p)}).catch(e=>{if(alive)setErr(e.message)});return()=>{alive=false}},[token]);
 if(!token)return <SignIn onToken={login}/>;
 if(!profile)return <div className="loading-page"><div className="brand"><span className="brand-mark">✳</span>twiggy<span>genie</span></div><p>{err||'Loading your profile…'}</p>{err&&<button className="primary" onClick={logout}>Back to login</button>}</div>;
 return <Dashboard key={token} token={token} profile={profile} setProfile={setProfile} onLogout={logout}/>;
}
createRoot(document.getElementById('root')).render(<App/>);
