import { createContext, useContext, useEffect, useMemo, useReducer, useState } from 'react';
import { Link, NavLink, Route, Routes, useLocation, useParams } from 'react-router-dom';

const StoreContext = createContext(null);
const readStored = (key, fallback) => {
  try { const value = localStorage.getItem(key); return value ? JSON.parse(value) : fallback; }
  catch { return fallback; }
};
function useLocalStorage(key, startValue) {
  const [value, setValue] = useState(() => readStored(key, startValue));
  useEffect(() => { localStorage.setItem(key, JSON.stringify(value)); }, [key, value]);
  return [value, setValue];
}
const money = (paise) => `Rs ${(Number(paise || 0) / 100).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const cartReducer = (state, action) => {
  const next = { ...state };
  if (action.type === 'add' || action.type === 'increase') next[action.id] = (next[action.id] || 0) + (action.quantity || 1);
  if (action.type === 'decrease') { next[action.id] = (next[action.id] || 0) - 1; if (next[action.id] <= 0) delete next[action.id]; }
  if (action.type === 'remove') delete next[action.id];
  if (action.type === 'load') return action.items || {};
  return next;
};
const csrf = async () => {
  const meta = document.querySelector('meta[name="csrf-token"]')?.content;
  if (meta) return meta;
  const response = await fetch('/api/csrf-token', { credentials: 'include' });
  const data = await response.json(); return data.csrf_token;
};
async function postJSON(url, body) {
  const token = await csrf();
  const response = await fetch(url, { method: 'POST', credentials: 'include', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': token }, body: JSON.stringify(body || {}) });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.message || 'Request failed.');
  return data;
}
async function apiRequest(url, method='GET', body) {
  const options={method,credentials:'include',headers:{'X-CSRF-Token':await csrf()}};
  if (body!==undefined) { options.headers['Content-Type']='application/json'; options.body=JSON.stringify(body); }
  const r=await fetch(url,options); const d=await r.json().catch(()=>({}));
  if(!r.ok) throw new Error(d.message||'Request failed.'); return d;
}
function StoreProvider({ children }) {
  const [cart, dispatch] = useReducer(cartReducer, {}, () => ({}));
  const [dark, setDark] = useLocalStorage('pt7-dark-mode', false);
  const [wishlist, setWishlist] = useLocalStorage('pt7-wishlist', []);
  const [recent, setRecent] = useLocalStorage('pt7-recent', []);
  const [compare, setCompare] = useLocalStorage('pt8-compare', []);
  const [unread, setUnread] = useState(0); const [notifications, setNotifications] = useState([]); const [authenticated,setAuthenticated]=useState(false); const [csrfToken,setCsrfToken]=useState('');
  const [message, setMessage] = useState('');
  useEffect(() => { document.documentElement.classList.toggle('dark', dark); }, [dark]);
  useEffect(() => { fetch('/api/csrf-token',{credentials:'include'}).then(r=>r.json()).then(d=>setCsrfToken(d.csrf_token||'')).catch(()=>{}); }, []);
  useEffect(() => { fetch('/api/cart', { credentials: 'include' }).then(r => r.ok ? r.json() : null).then(d => d && dispatch({ type: 'load', items: d.items })).catch(() => {}); }, []);
  useEffect(() => {
    let timer; let active = true;
    const load = async () => {
      try {
        const r = await fetch('/api/part8/notifications', {credentials:'include'});
        if (!r.ok) { if (timer) clearInterval(timer); return; }
        const d = await r.json(); if (!active) return;
        setAuthenticated(true); setUnread(d.unread || 0); setNotifications(d.items || []);
        if (!timer) timer = setInterval(load, 30000);
      } catch (_) { if (timer) clearInterval(timer); }
    };
    load();
    return () => { active = false; if (timer) clearInterval(timer); };
  }, []);
  const showMessage = (text) => setMessage(text);
  useEffect(() => { if (!message) return undefined; const timer = setTimeout(() => setMessage(''), 2000); return () => clearTimeout(timer); }, [message]);
  const value = useMemo(() => ({ cart, dispatch, dark, setDark, wishlist, setWishlist, recent, setRecent, compare, setCompare, unread, setUnread, notifications, setNotifications, authenticated, csrfToken, message, showMessage }), [cart, dark, wishlist, recent, compare, unread, notifications, authenticated, csrfToken, message]);
  return <StoreContext.Provider value={value}>{children}</StoreContext.Provider>;
}
const useStore = () => useContext(StoreContext);

function Header() {
  const { cart, dark, setDark, wishlist, unread, authenticated, csrfToken } = useStore();
  const count = Object.values(cart).reduce((sum, qty) => sum + Number(qty), 0);
  return <header className="topbar"><Link className="brand" to="/"> <span className="brand-mark">P</span><span>PageTurner<small>BOOKS & IDEAS</small></span></Link><nav><NavLink end to="/">Books</NavLink><NavLink to="/wishlist">Wishlist ({wishlist.length})</NavLink><NavLink to="/orders">Orders</NavLink><NavLink to="/cart">Cart ({count})</NavLink><NavLink to="/compare">Compare</NavLink><NavLink to="/shelves">Shelves</NavLink><NavLink to="/requests">My requests</NavLink>{authenticated ? <form className="react-logout" action="/logout" method="POST"><input type="hidden" name="csrf_token" value={csrfToken||document.querySelector('meta[name="csrf-token"]')?.content||''}/><button type="submit">Logout</button></form> : <NavLink to="/login">Login</NavLink>}<NavLink to="/notifications">🔔 {unread}</NavLink><details className="nav-more"><summary>Explore ▾</summary><div className="nav-menu"><a href="/profile">My profile</a><a href="/orders">My orders</a><a href="/addresses">Addresses</a><a href="/checkout">Checkout</a><a href="/about">About us</a><a href="/contact">Contact</a><a href="/faq">Help & FAQ</a><a href="/admin">Admin dashboard</a><a href="/react-store/admin-books">Manage books / ISBN</a><a href="/react-store/admin-requests">Manage book requests</a><a href="/react-store/admin-log">Admin activity log</a></div></details></nav><button className="theme-toggle" onClick={() => setDark(!dark)} aria-label="Toggle dark mode">{dark ? '☀' : '☾'}</button></header>;
}
function StarRating({ rating = 0 }) { const rounded = Math.round(Number(rating)); return <span className="stars" aria-label={`${rating} out of 5 stars`}>{[1,2,3,4,5].map(n => <span key={n} className={n <= rounded ? 'star filled' : 'star'}>★</span>)} <small>{Number(rating) ? Number(rating).toFixed(1) : 'New'}</small></span>; }
function BookCard({ book, onOpen }) {
  const { wishlist, setWishlist, dispatch, showMessage, compare, setCompare } = useStore();
  const [likes, setLikes] = useState(0);
  const liked = wishlist.includes(book.id); const selected = compare.includes(book.id);
  const toggleCompare = () => { if (selected) setCompare(compare.filter(id => id !== book.id)); else if (compare.length >= 3) showMessage('You can compare up to 3 books only.'); else setCompare([...compare, book.id]); };
  const toggleLike = () => { setLikes(v => v + 1); setWishlist(old => liked ? old.filter(id => id !== book.id) : [...old, book.id]); };
  const add = async () => { try { const data = await postJSON(`/api/cart/add/${book.id}`, { quantity: 1 }); dispatch({ type: 'add', id: String(book.id) }); showMessage(data.message || 'Added to cart'); } catch (e) { showMessage(e.message); } };
  return <article className="book-card"><button className={`heart ${liked ? 'active' : ''}`} onClick={toggleLike} aria-label="Add to wishlist">{liked ? '♥' : '♡'}</button><button className="cover-button" onClick={() => onOpen(book)}><div className="cover"><img src={book.cover_image ? (book.cover_image.startsWith('/') ? book.cover_image : `/static/images/${book.cover_image}`) : '/static/images/book-placeholder.svg'} onError={e => { e.currentTarget.src='/static/images/book-placeholder.svg'; }} alt={book.title}/></div></button><div className="book-info"><span className="category">{book.category || 'BOOK'}</span>{book.previous_price_paise && Number(book.price_paise)<Number(book.previous_price_paise) && <span className="price-drop">Price dropped</span>}<button className="book-title" onClick={() => onOpen(book)}>{book.title}</button><p className="author">by {book.author}</p><StarRating rating={book.rating}/><div className="card-bottom"><strong>{money(book.price_paise)}</strong><span className={Number(book.stock) > 0 ? 'stock in-stock' : 'stock out-stock'}>{Number(book.stock) > 0 ? 'In stock' : 'Out of stock'}</span></div><div className="card-actions"><label className="compare-check"><input type="checkbox" checked={selected} onChange={toggleCompare}/> Compare</label><button className="like-button" onClick={() => setLikes(v => v + 1)}>♡ Like {likes}</button><button className="primary-button" onClick={add} disabled={Number(book.stock) <= 0}>Add to cart <span>＋</span></button></div></div></article>;
}
function BookDetail({ book, onClose }) {
  const [tab,setTab]=useState('description'),[reviews,setReviews]=useState([]),[rating,setRating]=useState(5),[comment,setComment]=useState(''),[error,setError]=useState('');
  const [history,setHistory]=useState([]),[bought,setBought]=useState([]),[shelves,setShelves]=useState([]),[pincode,setPincode]=useState(localStorage.getItem('pt8-pincode')||''),[delivery,setDelivery]=useState('');
  const {showMessage}=useStore();
  const loadReviews=()=>fetch(`/api/books/${book.id}/reviews`).then(r=>r.json()).then(setReviews).catch(()=>setReviews([]));
  useEffect(()=>{loadReviews();fetch(`/api/part8/books/${book.id}/price-history`).then(r=>r.json()).then(setHistory).catch(()=>{});fetch(`/api/part8/books/${book.id}/bought-together`).then(r=>r.json()).then(setBought).catch(()=>{});fetch('/api/part8/shelves').then(r=>r.ok?r.json():[]).then(setShelves).catch(()=>{});},[book.id]);
  const submit=async e=>{e.preventDefault();setError('');try{await postJSON(`/api/books/${book.id}/reviews`,{rating,comment});setComment('');loadReviews();}catch(err){setError(err.message);}};
  const share=async()=>{const url=window.location.origin+`/react-store/?book=${book.id}`;try{await navigator.clipboard.writeText(url);showMessage('Link copied');}catch(_){setDelivery('Copy this link: '+url);}};
  const notify=async()=>{try{const d=await postJSON(`/api/part8/books/${book.id}/notify`,{});showMessage(d.message);}catch(e){showMessage(e.message);}};
  const checkDelivery=async()=>{try{const r=await fetch(`/api/part8/delivery/${encodeURIComponent(pincode)}`);const d=await r.json();if(!r.ok)throw new Error(d.message);localStorage.setItem('pt8-pincode',pincode);setDelivery(d.label);}catch(e){setDelivery(e.message);}};
  const addToShelf=async e=>{if(!e.target.value)return;try{await postJSON(`/api/part8/shelves/${e.target.value}/books/${book.id}`,{});showMessage('Added to shelf');}catch(err){showMessage(err.message);}e.target.value='';};
  return <div className="modal-backdrop" onClick={onClose}><section className="detail-modal" onClick={e=>e.stopPropagation()}><button className="modal-close" onClick={onClose}>×</button>
    <div className="detail-head"><img src={book.cover_image?(book.cover_image.startsWith('/')?book.cover_image:`/static/images/${book.cover_image}`):'/static/images/book-placeholder.svg'} alt=""/><div><span className="category">{book.category}</span><h2>{book.title}</h2><p className="author">by {book.author}</p><strong>{money(book.price_paise)}</strong><p>ISBN: {book.isbn||'Not provided'}</p></div></div>
    <button className="secondary-button" onClick={share}>Share book</button>{delivery.startsWith('Copy this link:')&&<input readOnly value={delivery} onFocus={e=>e.target.select()}/>}
    <div className="tabs"><button className={tab==='description'?'selected':''} onClick={()=>setTab('description')}>Description</button><button className={tab==='reviews'?'selected':''} onClick={()=>setTab('reviews')}>Reviews ({reviews.length})</button></div>
    {tab==='description'?<><p className="description">{book.description||'Discover this title from the PageTurner Books collection.'}</p>
      {Number(book.stock)<=0&&<button className="primary-button" onClick={notify}>Notify me when available</button>}
      <div className="delivery-check"><h3>Check delivery</h3><input value={pincode} onChange={e=>setPincode(e.target.value)} maxLength={6} placeholder="6-digit pincode"/><button className="secondary-button" onClick={checkDelivery}>Check delivery</button>{delivery&&!delivery.startsWith('Copy')&&<p>{delivery}</p>}</div>
      <label>Add to shelf <select defaultValue="" onChange={addToShelf}><option value="">Choose your shelf</option>{shelves.map(x=><option value={x.id} key={x.id}>{x.name}</option>)}</select></label>
      {history.length>0&&<div><h3>Recent price history</h3>{history.map((h,i)=><p key={i}>{money(h.old_price_paise)} → {money(h.new_price_paise)} <small>{h.changed_at}</small></p>)}</div>}
      {bought.length>0&&<div><h3>Frequently bought together</h3>{bought.map(b=><p key={b.id}>{b.title} · {money(b.price_paise)}</p>)}</div>}
    </>:<div className="reviews-panel"><form onSubmit={submit}><label>Your rating<select value={rating} onChange={e=>setRating(Number(e.target.value))}>{[5,4,3,2,1].map(n=><option key={n} value={n}>{n} stars</option>)}</select></label><textarea value={comment} onChange={e=>setComment(e.target.value)} placeholder="Write your review..." maxLength="200"/><button className="primary-button">Submit review</button>{error&&<p className="error-text">{error}</p>}</form>{reviews.map(r=><div className="review" key={r.id}><b>{r.name}</b><StarRating rating={r.rating}/><p>{r.comment}</p></div>)}</div>}
  </section></div>;
}

function BooksPage() {
  const [books,setBooks]=useState([]),[query,setQuery]=useState(''),[inStock,setInStock]=useState(false),[under500,setUnder500]=useState(false),[loading,setLoading]=useState(true),[failed,setFailed]=useState(false),[activeBook,setActiveBook]=useState(null);
  const [categories,setCategories]=useState([]),[selectedCats,setSelectedCats]=useState([]),[sort,setSort]=useState('title_asc'),[page,setPage]=useState(1),[pages,setPages]=useState(1),[total,setTotal]=useState(0);
  const {recent,setRecent,compare,setCompare}=useStore();
  const load=()=>{setLoading(true);const params=new URLSearchParams({q:query,page:String(page),sort});selectedCats.forEach(c=>params.append('category',c));fetch('/api/books?'+params.toString(),{credentials:'include'}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(d=>{setBooks(d.items||d||[]);setPages(d.pages||1);setTotal(d.total||0);setFailed(false);}).catch(()=>setFailed(true)).finally(()=>setLoading(false));};
  useEffect(()=>{fetch('/api/part8/categories').then(r=>r.json()).then(setCategories).catch(()=>{});},[]);
  useEffect(()=>{load();},[query,selectedCats,sort,page]);
  useEffect(()=>{const handler=e=>{const el=e.target;const typing=el&&(el.tagName==='INPUT'||el.tagName==='TEXTAREA'||el.tagName==='SELECT'||el.isContentEditable);if(e.key==='/'&&!typing){e.preventDefault();document.getElementById('book-search')?.focus();}if(e.key==='Escape'&&document.activeElement?.id==='book-search'){setQuery('');setPage(1);}};window.addEventListener('keydown',handler);return()=>window.removeEventListener('keydown',handler);},[]);
  const toggleCat=name=>{setPage(1);setSelectedCats(old=>old.includes(name)?old.filter(x=>x!==name):[...old,name]);};
  const openBook=book=>{setActiveBook(book);setRecent(old=>[book.id,...old.filter(id=>id!==book.id)].slice(0,3));};
  const recentBooks=recent.map(id=>books.find(b=>b.id===id)).filter(Boolean);
  useEffect(()=>{const id=Number(new URLSearchParams(window.location.search).get('book'));const found=books.find(b=>b.id===id);if(found)setActiveBook(found);},[books]);
  const visible=books.filter(b=>(!inStock||Number(b.stock)>0)&&(!under500||Number(b.price_paise)<50000));
  return <main className="page-shell"><section className="hero"><div><span className="eyebrow">THE ART OF READING</span><h1>Find your next<br/><em>great read.</em></h1><p>Thoughtful stories, fresh perspectives, and books worth keeping.</p><a href="#catalogue" className="hero-link">Explore collection ↗</a></div><div className="hero-art"><div className="art-circle"></div><div className="art-book book-one">READ<br/>MORE</div><div className="art-book book-two">STORIES<br/>MATTER</div><span className="art-spark">✳</span></div></section>
  <section id="catalogue" className="catalogue"><div className="section-heading"><div><span className="eyebrow">CURATED FOR YOU</span><h2>Book collection</h2></div><span className="catalogue-note">A little something for every curious mind.</span></div>
  <div className="toolbar"><label className="search-box"><span>⌕</span><input id="book-search" value={query} onChange={e=>{setQuery(e.target.value);setPage(1);}} placeholder="Search title, author or ISBN..."/><small>Press / to search</small></label><label className="check-filter"><input type="checkbox" checked={inStock} onChange={e=>setInStock(e.target.checked)}/> In stock only</label><label className="check-filter"><input type="checkbox" checked={under500} onChange={e=>setUnder500(e.target.checked)}/> Under Rs 500</label><select value={sort} onChange={e=>setSort(e.target.value)}><option value="title_asc">Title A–Z</option><option value="title_desc">Title Z–A</option><option value="price_asc">Price low-high</option><option value="price_desc">Price high-low</option><option value="rating_desc">Top rated</option></select></div>
  <div className="category-chips">{categories.map(c=><button key={c.id} className={selectedCats.includes(c.name)?'chip active':'chip'} onClick={()=>toggleCat(c.name)}>{c.name} ({c.book_count})</button>)}</div>
  {loading?<div className="book-grid">{[1,2,3,4,5].map(n=><div className="skeleton-card" key={n}><div className="skeleton-cover"/><div className="skeleton-line"/><div className="skeleton-line short"/></div>)}</div>:failed?<div className="empty-state"><h3>Could not load books</h3><p>Make sure Flask is running.</p></div>:<><p className="result-count">Showing {visible.length} of {total} books</p><div className="book-grid">{visible.map(book=><BookCard key={book.id} book={book} onOpen={openBook}/>)}</div><div className="pagination"><button disabled={page<=1} onClick={()=>setPage(p=>p-1)}>Previous</button><span>Page {page} of {pages}</span><button disabled={page>=pages} onClick={()=>setPage(p=>p+1)}>Next</button></div></>}
  {recentBooks.length>0&&<section className="recent-section"><div className="section-heading"><div><span className="eyebrow">PICK UP WHERE YOU LEFT OFF</span><h2>Recently viewed</h2></div></div><div className="recent-list">{recentBooks.map(b=><button key={b.id} onClick={()=>openBook(b)}>{b.title} ↗</button>)}</div></section>}
  </section>{compare.length>0&&<div className="compare-dock"><span>Compare ({compare.length})</span><Link className="primary-button inline-button" to="/compare">Compare now</Link><button className="text-button" onClick={()=>setCompare([])}>Clear</button></div>}{activeBook&&<BookDetail book={activeBook} onClose={()=>setActiveBook(null)}/>}</main>;
}

function WishlistPage() { const { wishlist, setWishlist } = useStore(); const [books, setBooks] = useState([]); useEffect(() => { fetch('/api/books').then(r=>r.json()).then(d=>setBooks(d.items||d||[])).catch(()=>{}); }, []); const items=books.filter(b=>wishlist.includes(b.id)); return <main className="inner-page"><span className="eyebrow">YOUR SAVED TITLES</span><h1>Wishlist</h1>{items.length ? <div className="book-grid">{items.map(b=><div className="simple-book" key={b.id}><h3>{b.title}</h3><p>{b.author}</p><strong>{money(b.price_paise)}</strong><button className="text-button" onClick={()=>setWishlist(old=>old.filter(id=>id!==b.id))}>Remove from wishlist</button></div>)}</div> : <div className="empty-state"><h3>Your wishlist is waiting</h3><p>Tap the heart on a book to save it here.</p><Link className="primary-button inline-button" to="/">Browse books</Link></div>}</main>; }
function CartPage() {
 const {cart,dispatch,showMessage}=useStore(); const [books,setBooks]=useState([]); const [confirm,setConfirm]=useState(null);
 const [isGift,setIsGift]=useState(false),[recipient,setRecipient]=useState(''),[giftMessage,setGiftMessage]=useState('');
 useEffect(()=>{fetch('/api/books').then(r=>r.json()).then(d=>setBooks(d.items||d||[])).catch(()=>{});},[]);
 const items=books.filter(b=>cart[b.id]); const count=Object.values(cart).reduce((a,b)=>a+Number(b),0);
 const change=async(id,delta)=>{try{await postJSON(`/api/cart/quantity/${id}`,{delta});dispatch({type:delta>0?'increase':'decrease',id:String(id)});}catch(e){showMessage(e.message);}};
 const remove=async()=>{try{await postJSON(`/api/cart/remove/${confirm}`,{});dispatch({type:'remove',id:String(confirm)});setConfirm(null);}catch(e){showMessage(e.message);}};
 const checkout=async()=>{try{await postJSON('/api/part8/checkout/gift-draft',{is_gift:isGift,recipient,message:giftMessage});window.location.href='/checkout';}catch(e){showMessage(e.message);}};
 return <main className="inner-page"><span className="eyebrow">READY WHEN YOU ARE</span><h1>Your cart <small>({count} items)</small></h1>
 {items.length?<><div className="cart-list">{items.map(b=><div className="cart-row" key={b.id}><div><h3>{b.title}</h3><p>{b.author}</p><strong>{money(b.price_paise)}</strong></div><div className="quantity"><button onClick={()=>change(b.id,-1)}>−</button><b>{cart[b.id]}</b><button onClick={()=>change(b.id,1)}>＋</button></div><button className="text-button danger" onClick={()=>setConfirm(b.id)}>Remove</button></div>)}<div className="cart-total"><span>Items in cart</span><b>{count}</b></div></div>
 <section className="react-gift-option"><label><input type="checkbox" checked={isGift} onChange={e=>setIsGift(e.target.checked)}/> This is a gift</label>{isGift&&<div><input value={recipient} onChange={e=>setRecipient(e.target.value)} maxLength={100} placeholder="Recipient name"/><textarea value={giftMessage} onChange={e=>setGiftMessage(e.target.value)} maxLength={150} placeholder="Gift message (optional)"/><small>{giftMessage.length}/150</small></div>}<button className="primary-button" onClick={checkout}>Continue to checkout</button></section>
 </>:<div className="empty-state"><h3>Your cart is empty</h3><p>Find a book that feels like yours.</p><Link className="primary-button inline-button" to="/">Explore books</Link></div>}
 {confirm&&<div className="confirm-backdrop"><div className="confirm-box"><h3>Remove this book?</h3><p>Are you sure you want to remove it from your cart?</p><div><button className="secondary-button" onClick={()=>setConfirm(null)}>No</button><button className="primary-button" onClick={remove}>Yes, remove</button></div></div></div>}</main>;
}

function LoginPage() { return <main className="inner-page"><div className="login-panel"><span className="eyebrow">WELCOME BACK</span><h1>Sign in to PageTurner</h1><p>Continue to your account using the existing secure Flask login. Email OTP two-factor authentication remains enabled.</p><a className="primary-button inline-button" href="/login">Continue to secure login ↗</a></div></main>; }
function OrdersPage(){
 const [orders,setOrders]=useState([]),[error,setError]=useState('');
 useEffect(()=>{fetch('/api/part8/orders',{credentials:'include'}).then(async r=>{if(!r.ok)throw new Error('Please sign in to view orders.');return r.json();}).then(setOrders).catch(e=>setError(e.message));},[]);
 return <main className="inner-page"><span className="eyebrow">PURCHASE HISTORY</span><h1>My orders</h1>{error&&<p>{error}</p>}{orders.map(o=><section className="shelf-panel" key={o.id}><div className="shelf-heading"><h2>Order #{o.id}</h2><span className="status-pill">{o.status}</span></div><p>{o.created_at} · {money(o.total_paise)}</p>{o.gift_wrap===1&&<p>Gift for {o.gift_recipient||'recipient'}</p>}<Link to={`/orders/${o.id}/invoice`}>View invoice</Link></section>)}</main>;
}
function InvoicePage(){
 const {orderId}=useParams(); const [data,setData]=useState(null),[error,setError]=useState('');
 useEffect(()=>{fetch(`/api/part8/orders/${orderId}/invoice`,{credentials:'include'}).then(async r=>{if(!r.ok)throw new Error(r.status===403?'You cannot view another customer’s invoice.':'Invoice not found.');return r.json();}).then(setData).catch(e=>setError(e.message));},[orderId]);
 if(error)return <main className="inner-page"><h1>Invoice unavailable</h1><p>{error}</p><Link to="/orders">Back to orders</Link></main>;
 if(!data)return <main className="inner-page">Loading invoice…</main>;
 const o=data.order,year=String(o.created_at||'').slice(0,4)||String(new Date().getFullYear());
 return <main className="inner-page react-invoice"><div className="no-print invoice-actions"><Link to="/orders">Back to orders</Link><button className="primary-button" onClick={()=>window.print()}>Print invoice</button></div><h1>PageTurner Books</h1><h2>Invoice INV-{year}-{String(o.id).padStart(4,'0')}</h2><p>Invoice date: {o.created_at}</p><p>Customer: {o.customer_name}</p><table className="compare-table"><thead><tr><th>Book</th><th>Quantity</th><th>Unit price</th><th>Amount</th></tr></thead><tbody>{data.items.map((item,i)=><tr key={i}><td>{item.title||'Book'}<small>{item.author}</small></td><td>{item.quantity}</td><td>{money(item.price_paise)}</td><td>{money(item.price_paise*item.quantity)}</td></tr>)}</tbody></table><h2>Total: {money(o.total_paise)}</h2></main>;
}
function ComparePage(){
 const {compare,setCompare}=useStore(); const [books,setBooks]=useState([]);
 useEffect(()=>{fetch('/api/books').then(r=>r.json()).then(d=>setBooks(d.items||d||[])).catch(()=>{});},[]);
 const chosen=compare.map(id=>books.find(b=>b.id===id)).filter(Boolean); const lowest=chosen.length?Math.min(...chosen.map(b=>Number(b.price_paise))):0;
 return <main className="inner-page"><span className="eyebrow">SIDE BY SIDE</span><h1>Compare books</h1>{!chosen.length?<p>Select books from the catalogue to compare.</p>:<><div className="compare-table-wrap"><table className="compare-table"><thead><tr><th>Details</th>{chosen.map(b=><th key={b.id}>{b.title}</th>)}</tr></thead><tbody>{[['Author',b=>b.author],['Price',b=>money(b.price_paise)],['Stock',b=>b.stock],['Rating',b=>b.rating||'New']].map(([label,get])=><tr key={label}><th>{label}</th>{chosen.map(b=><td key={b.id} className={label==='Price'&&Number(b.price_paise)===lowest?'lowest-price':''}>{get(b)}</td>)}</tr>)}</tbody></table></div><button className="secondary-button" onClick={()=>setCompare([])}>Clear comparison</button></>}</main>;
}
function ShelvesPage(){
 const [shelves,setShelves]=useState([]),[name,setName]=useState(''),[error,setError]=useState('');
 const load=()=>fetch('/api/part8/shelves').then(r=>r.ok?r.json():Promise.reject()).then(setShelves).catch(()=>setError('Please log in to view your shelves.'));
 useEffect(()=>{load();},[]);
 const create=async e=>{e.preventDefault();try{await apiRequest('/api/part8/shelves','POST',{name});setName('');load();}catch(e){setError(e.message);}};
 const rename=async s=>{const n=window.prompt('New shelf name',s.name);if(n===null)return;try{await apiRequest(`/api/part8/shelves/${s.id}`,'PATCH',{name:n});load();}catch(e){setError(e.message);}};
 const remove=async s=>{if(!window.confirm('Delete this shelf?'))return;try{await apiRequest(`/api/part8/shelves/${s.id}`,'DELETE');load();}catch(e){setError(e.message);}};
 const removeBook=async(sid,bid)=>{try{await apiRequest(`/api/part8/shelves/${sid}/books/${bid}`,'DELETE');load();}catch(e){setError(e.message);}};
 return <main className="inner-page"><span className="eyebrow">YOUR PERSONAL COLLECTIONS</span><h1>My shelves</h1><form onSubmit={create} className="inline-form"><input value={name} onChange={e=>setName(e.target.value)} placeholder="New shelf name" maxLength={60}/><button className="primary-button">Create shelf</button></form>{error&&<p className="error-text">{error}</p>}{shelves.map(s=><section className="shelf-panel" key={s.id}><div className="shelf-heading"><h2>{s.name} ({s.book_count})</h2><button onClick={()=>rename(s)}>Rename</button><button onClick={()=>remove(s)}>Delete</button></div>{s.books.map(b=><div className="shelf-book" key={b.id}><span>{b.title} — {b.author}</span><button onClick={()=>removeBook(s.id,b.id)}>Remove</button></div>)}</section>)}</main>;
}
function RequestsPage(){
 const [items,setItems]=useState([]),[title,setTitle]=useState(''),[author,setAuthor]=useState(''),[note,setNote]=useState(''),[message,setMessage]=useState('');
 const load=()=>fetch('/api/part8/book-requests').then(r=>r.ok?r.json():[]).then(setItems).catch(()=>{});
 useEffect(()=>{load();},[]);
 const submit=async e=>{e.preventDefault();try{const d=await postJSON('/api/part8/book-requests',{title,author,note});setMessage(d.message);setTitle('');setAuthor('');setNote('');load();}catch(e){setMessage(e.message);}};
 return <main className="inner-page"><span className="eyebrow">TELL US WHAT TO STOCK</span><h1>Book requests</h1><form className="request-form" onSubmit={submit}><input required value={title} onChange={e=>setTitle(e.target.value)} placeholder="Book title"/><input required value={author} onChange={e=>setAuthor(e.target.value)} placeholder="Author"/><textarea value={note} onChange={e=>setNote(e.target.value)} maxLength={500} placeholder="Optional note"/><button className="primary-button">Submit request</button></form>{message&&<p>{message}</p>}<h2>My requests</h2>{items.map(x=><div className="request-row" key={x.id}><b>{x.title}</b><span>{x.author}</span><span className="status-pill">{x.status}</span></div>)}</main>;
}
function NotificationsPage(){
 const {notifications,setNotifications,unread,setUnread}=useStore();
 const load=()=>fetch('/api/part8/notifications').then(r=>r.ok?r.json():null).then(d=>{if(d){setNotifications(d.items);setUnread(d.unread);}});
 useEffect(()=>{load();},[]);
 const read=async n=>{await apiRequest(`/api/part8/notifications/${n.id}/read`,'POST',{});load();if(n.link)window.location.href=n.link;};
 const all=async()=>{await apiRequest('/api/part8/notifications/read-all','POST',{});load();};
 return <main className="inner-page"><h1>Notifications <small>({unread} unread)</small></h1><button className="secondary-button" onClick={all}>Mark all as read</button>{notifications.map(n=><button className={`notification-row ${n.is_read?'read':''}`} key={n.id} onClick={()=>read(n)}>{n.text}<small>{n.created_at}</small></button>)}</main>;
}
function AdminBooksPage(){
 const empty={id:null,title:'',author:'',isbn:'',price:'',stock:'0',description:'',categories:[]};
 const [form,setForm]=useState(empty),[books,setBooks]=useState([]),[categories,setCategories]=useState([]),[error,setError]=useState(''),[message,setMessage]=useState('');
 const load=()=>{fetch('/api/part8/admin/books',{credentials:'include'}).then(async r=>{if(!r.ok)throw new Error('Administrator access required.');return r.json();}).then(setBooks).catch(e=>setError(e.message));};
 useEffect(()=>{load();fetch('/api/part8/categories').then(r=>r.json()).then(setCategories).catch(()=>{});},[]);
 const field=(k,v)=>setForm(f=>({...f,[k]:v}));
 const edit=b=>setForm({id:b.id,title:b.title,author:b.author,isbn:b.isbn||'',price:(Number(b.price_paise)/100).toFixed(2),stock:String(b.stock),description:'',categories:(b.categories||'').split('||').filter(Boolean)});
 const save=async e=>{e.preventDefault();setError('');setMessage('');try{const payload={...form,price_paise:Math.round(Number(form.price)*100),stock:Number(form.stock)};delete payload.price;const url=form.id?`/api/part8/admin/books/${form.id}`:'/api/part8/admin/books';await apiRequest(url,form.id?'PATCH':'POST',payload);setMessage('Book saved successfully.');setForm(empty);load();}catch(e){setError(e.message);}};
 const remove=async b=>{if(!window.confirm(`Delete ${b.title}?`))return;try{await apiRequest(`/api/part8/admin/books/${b.id}`,'DELETE');load();}catch(e){setError(e.message);}};
 return <main className="inner-page"><span className="eyebrow">CATALOGUE ADMINISTRATION</span><h1>Manage books</h1>{error&&<p className="error-text">{error}</p>}{message&&<p>{message}</p>}
 <form className="admin-book-react-form" onSubmit={save}><h2>{form.id?'Edit book':'Add book'}</h2><input required value={form.title} onChange={e=>field('title',e.target.value)} placeholder="Book title"/><input required value={form.author} onChange={e=>field('author',e.target.value)} placeholder="Author"/><input value={form.isbn} onChange={e=>field('isbn',e.target.value)} placeholder="ISBN-13 (optional)"/><input required type="number" min="0" step="0.01" value={form.price} onChange={e=>field('price',e.target.value)} placeholder="Price in Rs"/><input required type="number" min="0" step="1" value={form.stock} onChange={e=>field('stock',e.target.value)} placeholder="Stock"/><select multiple value={form.categories} onChange={e=>field('categories',Array.from(e.target.selectedOptions,o=>o.value))}>{categories.map(c=><option key={c.id} value={c.name}>{c.name}</option>)}</select><textarea value={form.description} onChange={e=>field('description',e.target.value)} placeholder="Description"/><div><button className="primary-button">Save book</button> <button type="button" className="secondary-button" onClick={()=>setForm(empty)}>Clear</button></div></form>
 <div className="compare-table-wrap"><table className="compare-table"><thead><tr><th>Book</th><th>ISBN</th><th>Price</th><th>Stock</th><th>Waiting</th><th>Actions</th></tr></thead><tbody>{books.map(b=><tr key={b.id}><td>{b.title}<small>{b.author}</small></td><td>{b.isbn||'—'}</td><td>{money(b.price_paise)}</td><td>{b.stock}</td><td>{b.waiting}</td><td><button onClick={()=>edit(b)}>Edit</button> <button onClick={()=>remove(b)}>Delete</button></td></tr>)}</tbody></table></div></main>;
}
function AdminRequestsPage(){
 const [items,setItems]=useState([]),[error,setError]=useState('');
 const load=()=>fetch('/api/part8/admin/book-requests',{credentials:'include'}).then(async r=>{if(!r.ok)throw new Error('Administrator access required.');return r.json();}).then(setItems).catch(e=>setError(e.message));
 useEffect(()=>{load();},[]);
 const decide=async(id,status)=>{try{await postJSON(`/api/part8/admin/book-requests/${id}`,{status});load();}catch(e){setError(e.message);}};
 return <main className="inner-page"><span className="eyebrow">ADMINISTRATION</span><h1>Book requests</h1>{error&&<p className="error-text">{error}</p>}{items.map(x=><section className="shelf-panel" key={x.id}><div className="shelf-heading"><h2>{x.title}</h2><span className="status-pill">{x.status}</span></div><p>{x.author} · Requested by {x.requester}</p><p>{x.note}</p>{x.status==='Pending'&&<div><button className="primary-button" onClick={()=>decide(x.id,'Approved')}>Approve</button> <button className="secondary-button" onClick={()=>decide(x.id,'Rejected')}>Reject</button></div>}</section>)}</main>;
}
function AdminLogPage(){
 const [rows,setRows]=useState([]),[action,setAction]=useState(''),[actions,setActions]=useState([]);
 useEffect(()=>{fetch('/api/part8/admin/log/actions',{credentials:'include'}).then(r=>r.ok?r.json():[]).then(setActions).catch(()=>{});},[]);
 useEffect(()=>{fetch('/api/part8/admin/log'+(action?'?action='+encodeURIComponent(action):''),{credentials:'include'}).then(async r=>{if(!r.ok)throw new Error('Admin access required (403).');return r.json();}).then(setRows).catch(e=>setRows([{id:'error',action:e.message,target:'',created_at:''}]));},[action]);
 return <main className="inner-page"><span className="eyebrow">ADMINISTRATION</span><h1>Admin activity log</h1><label>Filter by action <select value={action} onChange={e=>setAction(e.target.value)}><option value="">All actions</option>{actions.map(a=><option key={a} value={a}>{a}</option>)}</select></label><div className="compare-table-wrap"><table className="compare-table"><thead><tr><th>Admin</th><th>Action</th><th>Details</th><th>Time</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{r.admin_name||'—'}</td><td>{r.action}</td><td>{r.target}</td><td>{r.created_at}</td></tr>)}</tbody></table></div></main>;
}

function AppFrame() { const {message}=useStore(); const location=useLocation(); useEffect(()=>{window.scrollTo(0,0);},[location.pathname]); return <><Header/><Routes><Route path="/" element={<BooksPage/>}/><Route path="/wishlist" element={<WishlistPage/>}/><Route path="/cart" element={<CartPage/>}/><Route path="/login" element={<LoginPage/>}/><Route path="/compare" element={<ComparePage/>}/><Route path="/orders" element={<OrdersPage/>}/><Route path="/orders/:orderId/invoice" element={<InvoicePage/>}/><Route path="/shelves" element={<ShelvesPage/>}/><Route path="/requests" element={<RequestsPage/>}/><Route path="/notifications" element={<NotificationsPage/>}/><Route path="/admin-log" element={<AdminLogPage/>}/><Route path="/admin-requests" element={<AdminRequestsPage/>}/><Route path="/admin-books" element={<AdminBooksPage/>}/><Route path="*" element={<BooksPage/>}/></Routes><footer className="footer">© {new Date().getFullYear()} PageTurner Books <span>Made for curious minds.</span></footer>{message && <div className="toast">{message}</div>}</>; }
export default function App() { return <StoreProvider><AppFrame/></StoreProvider>; }
