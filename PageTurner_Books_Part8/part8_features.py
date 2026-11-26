"""Part 8 additive API routes for PageTurner Books.

The existing Flask/Jinja subscription routes and templates are intentionally untouched.
All currency values accepted/stored here are integer paise.
"""
from datetime import date, datetime, timedelta
from flask import Blueprint, jsonify, request, session, abort, render_template
from db import get_db
from security import current_user, admin_required

part8_bp = Blueprint("part8", __name__)
def _user():
    user = current_user()
    if not user:
        return None
    return user
def _json_login():
    return jsonify(message="Please log in to continue."), 401
def _admin():
    user = _user()
    if not user:
        return None
    if user["role"] != "admin":
        abort(403)
    return user
def _data():
    return request.get_json(silent=True) or {}
def _isbn(value):
    cleaned = "".join(ch for ch in str(value or "") if ch not in " -")
    if len(cleaned) != 13 or not cleaned.isdigit():
        return None
    total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(cleaned))
    return cleaned if total % 10 == 0 else None
def _log(db, user, action, details):
    db.execute("INSERT INTO admin_activity_log(admin_user_id,admin_name,action,details) VALUES(?,?,?,?)",
               (user["id"], user["name"], action, details[:1000]))
def _book_row(db, book_id):
    return db.execute("""SELECT b.*, COALESCE((SELECT ROUND(AVG(r.rating),1) FROM reviews r WHERE r.book_id=b.id),0) rating
                         FROM books b WHERE b.id=?""", (book_id,)).fetchone()

@part8_bp.get("/api/part8/books")
def p8_books():
    db=get_db()
    q=request.args.get("q","").strip()
    cats=[x for x in request.args.getlist("category") if x.isdigit()]
    sort=request.args.get("sort","title")
    page=max(1,request.args.get("page",1,type=int))
    per_page=min(48,max(1,request.args.get("per_page",10,type=int)))
    clauses=[]; args=[]
    if q:
        term=f"%{q}%"; clauses.append("(b.title LIKE ? OR b.author LIKE ? OR b.isbn LIKE ? OR b.category LIKE ?)")
        args += [term,term,term,term]
    if cats:
        marks=",".join("?" for _ in cats)
        clauses.append(f"""EXISTS(SELECT 1 FROM book_categories bc WHERE bc.book_id=b.id AND bc.category_id IN ({marks}))""")
        args += [int(x) for x in cats]
    where=(" WHERE "+" AND ".join(clauses)) if clauses else ""
    order={"price_asc":"b.price_paise ASC","price_desc":"b.price_paise DESC","rating":"rating DESC","title":"b.title COLLATE NOCASE ASC"}.get(sort,"b.title COLLATE NOCASE ASC")
    total=db.execute("SELECT COUNT(*) FROM books b"+where,args).fetchone()[0]
    rows=db.execute(f"""SELECT b.id,b.title,b.author,b.category,b.isbn,b.price_paise,b.stock,b.cover_image,b.description,
                      COALESCE((SELECT ROUND(AVG(r.rating),1) FROM reviews r WHERE r.book_id=b.id),0) rating,
                      CASE WHEN (SELECT new_price_paise < old_price_paise FROM price_history ph WHERE ph.book_id=b.id ORDER BY ph.id DESC LIMIT 1) THEN 1 ELSE 0 END price_dropped,
                      (SELECT COUNT(*) FROM stock_notification_requests snr WHERE snr.book_id=b.id) waiting_count
                      FROM books b{where} ORDER BY {order} LIMIT ? OFFSET ?""",args+[per_page,(page-1)*per_page]).fetchall()
    categories=db.execute("""SELECT c.id,c.name,COUNT(DISTINCT bc.book_id) book_count
        FROM categories c LEFT JOIN book_categories bc ON bc.category_id=c.id
        GROUP BY c.id,c.name ORDER BY c.name""").fetchall()
    return jsonify(items=[dict(r) for r in rows],total=total,page=page,per_page=per_page,
                   pages=(total+per_page-1)//per_page,categories=[dict(c) for c in categories])


@part8_bp.get("/api/part8/compare")
def p8_compare_books():
    raw=request.args.get("ids","")
    ids=[int(x) for x in raw.split(",") if x.strip().isdigit()][:3]
    if not ids:return jsonify([])
    marks=",".join("?" for _ in ids)
    rows=get_db().execute(f"""SELECT b.id,b.title,b.author,b.price_paise,b.stock,
        COALESCE((SELECT ROUND(AVG(r.rating),1) FROM reviews r WHERE r.book_id=b.id),0) rating
        FROM books b WHERE b.id IN ({marks})""",ids).fetchall()
    by_id={r["id"]:dict(r) for r in rows}
    return jsonify([by_id[x] for x in ids if x in by_id])

@part8_bp.post("/api/part8/admin/books")
@admin_required
def p8_admin_create_book():
    user=_user(); db=get_db(); d=_data()
    isbn_raw=d.get("isbn","")
    isbn=_isbn(isbn_raw) if isbn_raw else None
    if isbn_raw and not isbn: return jsonify(message="Enter a valid ISBN-13."),400
    if isbn and db.execute("SELECT 1 FROM books WHERE isbn=?",(isbn,)).fetchone(): return jsonify(message="This ISBN already exists."),409
    try:
        title=str(d.get("title","")).strip(); author=str(d.get("author","")).strip()
        price=int(d.get("price_paise")); stock=int(d.get("stock",0))
        if not title or not author or price<0 or stock<0: raise ValueError()
    except (TypeError,ValueError): return jsonify(message="Enter valid title, author, paise price and stock."),400
    cur=db.execute("""INSERT INTO books(title,author,price_paise,stock,isbn,category,description)
        VALUES(?,?,?,?,?,?,?)""",(title,author,price,stock,isbn,str(d.get("category","")).strip(),str(d.get("description","")).strip()))
    book_id=cur.lastrowid
    _log(db,user,"book_created",f"Created book #{book_id}: {title}")
    db.commit()
    return jsonify(success=True,book_id=book_id),201

@part8_bp.route("/api/part8/admin/books/<int:book_id>", methods=["PATCH","POST"])
@admin_required
def p8_admin_update_book(book_id):
    user=_user(); db=get_db(); d=_data(); old=_book_row(db,book_id)
    if not old:return jsonify(message="Book not found."),404
    changes=[]
    if "isbn" in d:
        raw=d.get("isbn",""); isbn=_isbn(raw) if raw else None
        if raw and not isbn:return jsonify(message="Enter a valid ISBN-13."),400
        if isbn and db.execute("SELECT 1 FROM books WHERE isbn=? AND id<>?",(isbn,book_id)).fetchone():return jsonify(message="This ISBN already exists."),409
        db.execute("UPDATE books SET isbn=? WHERE id=?",(isbn,book_id)); changes.append("ISBN updated")
    if "price_paise" in d:
        try: new=int(d["price_paise"])
        except (ValueError,TypeError):return jsonify(message="Price must be integer paise."),400
        if new<0:return jsonify(message="Price cannot be negative."),400
        if new != int(old["price_paise"]):
            db.execute("INSERT INTO price_history(book_id,old_price_paise,new_price_paise,changed_by) VALUES(?,?,?,?)",(book_id,old["price_paise"],new,user["id"]))
            db.execute("UPDATE books SET price_paise=? WHERE id=?",(new,book_id)); changes.append(f"price {old['price_paise']} -> {new} paise")
    if "stock" in d:
        try:newstock=int(d["stock"])
        except (ValueError,TypeError):return jsonify(message="Stock must be a whole number."),400
        if newstock<0:return jsonify(message="Stock cannot be negative."),400
        was=int(old["stock"] or 0)
        db.execute("UPDATE books SET stock=? WHERE id=?",(newstock,book_id)); changes.append(f"stock {was} -> {newstock}")
        if was==0 and newstock>0:
            waiting=db.execute("SELECT user_id FROM stock_notification_requests WHERE book_id=?",(book_id,)).fetchall()
            for row in waiting:
                db.execute("INSERT INTO notifications(user_id,link,text) VALUES(?,?,?)",(row["user_id"],f"/book/{book_id}",f"{old['title']} is back in stock"))
            db.execute("DELETE FROM stock_notification_requests WHERE book_id=?",(book_id,))
    _log(db,user,"book_updated",f"Book #{book_id}: "+("; ".join(changes) or "No fields changed"))
    db.commit(); return jsonify(success=True,message="Book updated.")

@part8_bp.delete("/api/part8/admin/books/<int:book_id>")
@admin_required
def p8_admin_delete_book(book_id):
    user=_user(); db=get_db(); b=_book_row(db,book_id)
    if not b:return jsonify(message="Book not found."),404
    db.execute("DELETE FROM books WHERE id=?",(book_id,)); _log(db,user,"book_deleted",f"Deleted book #{book_id}: {b['title']}")
    db.commit(); return jsonify(success=True)

@part8_bp.get("/api/part8/categories")
def p8_categories():
    rows=get_db().execute("""SELECT c.id,c.name,COUNT(DISTINCT bc.book_id) book_count FROM categories c
        LEFT JOIN book_categories bc ON bc.category_id=c.id GROUP BY c.id ORDER BY c.name""").fetchall()
    return jsonify([dict(r) for r in rows])

@part8_bp.post("/api/part8/books/<int:book_id>/categories")
@admin_required
def p8_set_categories(book_id):
    db=get_db(); data=_data(); ids=data.get("category_ids",[])
    if not isinstance(ids,list) or any(not str(x).isdigit() for x in ids):return jsonify(message="Invalid categories."),400
    if not db.execute("SELECT 1 FROM books WHERE id=?",(book_id,)).fetchone():return jsonify(message="Book not found."),404
    db.execute("DELETE FROM book_categories WHERE book_id=?",(book_id,))
    for cid in set(map(int,ids)):
        if not db.execute("SELECT 1 FROM categories WHERE id=?",(cid,)).fetchone():return jsonify(message="Unknown category."),400
        db.execute("INSERT INTO book_categories(book_id,category_id) VALUES(?,?)",(book_id,cid))
    db.commit();return jsonify(success=True)

@part8_bp.get("/api/part8/books/<int:book_id>/price-history")
def p8_price_history(book_id):
    db=get_db(); rows=db.execute("SELECT old_price_paise,new_price_paise,changed_at FROM price_history WHERE book_id=? ORDER BY id DESC LIMIT 5",(book_id,)).fetchall()
    return jsonify([dict(r) for r in rows])

@part8_bp.get("/api/part8/books/<int:book_id>/bought-together")
def p8_bought_together(book_id):
    rows=get_db().execute("""SELECT b.id,b.title,b.author,b.price_paise,b.stock,b.cover_image,COUNT(*) frequency
      FROM order_items a JOIN order_items x ON a.order_id=x.order_id
      JOIN books b ON b.id=x.book_id
      WHERE a.book_id=? AND x.book_id<>? AND b.stock>0
      GROUP BY b.id ORDER BY frequency DESC,b.title LIMIT 3""",(book_id,book_id)).fetchall()
    return jsonify([dict(r) for r in rows])

@part8_bp.post("/api/part8/books/<int:book_id>/notify")
def p8_notify(book_id):
    user=_user()
    if not user:return _json_login()
    db=get_db(); b=db.execute("SELECT id,stock FROM books WHERE id=?",(book_id,)).fetchone()
    if not b:return jsonify(message="Book not found."),404
    if int(b["stock"])>0:return jsonify(message="This book is currently in stock."),409
    db.execute("INSERT OR IGNORE INTO stock_notification_requests(user_id,book_id) VALUES(?,?)",(user["id"],book_id));db.commit()
    return jsonify(success=True,message="You will be notified.")

@part8_bp.get("/api/part8/notifications")
def p8_notifications():
    user=_user()
    if not user:return _json_login()
    db=get_db(); rows=db.execute("SELECT id,link,text,is_read,created_at FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 50",(user["id"],)).fetchall()
    count=db.execute("SELECT COUNT(*) FROM notifications WHERE user_id=? AND is_read=0",(user["id"],)).fetchone()[0]
    return jsonify(items=[dict(r) for r in rows],unread=count)

@part8_bp.post("/api/part8/notifications/<int:nid>/read")
def p8_notification_read(nid):
    user=_user()
    if not user:return _json_login()
    db=get_db(); row=db.execute("SELECT link FROM notifications WHERE id=? AND user_id=?",(nid,user["id"])).fetchone()
    if not row:return jsonify(message="Notification not found."),404
    db.execute("UPDATE notifications SET is_read=1 WHERE id=? AND user_id=?",(nid,user["id"]));db.commit()
    return jsonify(success=True,link=row["link"])

@part8_bp.post("/api/part8/notifications/read-all")
def p8_notifications_read_all():
    user=_user()
    if not user:return _json_login()
    db=get_db();db.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(user["id"],));db.commit()
    return jsonify(success=True)

@part8_bp.post("/api/part8/books/<int:book_id>/share")
def p8_share_link(book_id):
    if not get_db().execute("SELECT 1 FROM books WHERE id=?",(book_id,)).fetchone():return jsonify(message="Book not found."),404
    return jsonify(url=request.url_root.rstrip("/") + f"/book/{book_id}")

@part8_bp.post("/api/part8/books/<int:book_id>/delivery")
def p8_delivery(book_id):
    d=_data(); pin=str(d.get("pincode","")).strip()
    if len(pin)!=6 or not pin.isdigit():return jsonify(message="Enter a valid pincode."),400
    zone=get_db().execute("SELECT delivery_days FROM delivery_zones WHERE first_digit=?",(pin[0],)).fetchone()
    days=int(zone["delivery_days"]) if zone else 5
    current=date.today(); result=current; added=0
    while added<days:
        result+=timedelta(days=1)
        if result.weekday()!=6:added+=1
    session["last_pincode"]=pin
    return jsonify(pincode=pin,delivery_date=result.strftime("%a, %d %b"))

@part8_bp.get("/api/part8/pincode")
def p8_get_pincode():
    return jsonify(pincode=session.get("last_pincode",""))

@part8_bp.post("/api/part8/books/<int:book_id>/shelves")
def p8_add_shelf_book(book_id):
    user=_user()
    if not user:return _json_login()
    d=_data(); db=get_db(); sid=d.get("shelf_id")
    if not db.execute("SELECT 1 FROM books WHERE id=?",(book_id,)).fetchone():return jsonify(message="Book not found."),404
    shelf=db.execute("SELECT id FROM user_shelves WHERE id=? AND user_id=?",(sid,user["id"])).fetchone()
    if not shelf:return jsonify(message="Shelf not found."),404
    try:db.execute("INSERT INTO shelf_books(shelf_id,book_id) VALUES(?,?)",(sid,book_id))
    except Exception:return jsonify(message="This book is already on that shelf."),409
    db.commit();return jsonify(success=True)

@part8_bp.route("/api/part8/shelves",methods=["GET","POST"])
def p8_shelves():
    user=_user()
    if not user:return _json_login()
    db=get_db()
    if request.method=="POST":
        name=str(_data().get("name","")).strip()
        if not name or len(name)>60:return jsonify(message="Shelf name must be 1–60 characters."),400
        try:cur=db.execute("INSERT INTO user_shelves(user_id,name) VALUES(?,?)",(user["id"],name))
        except Exception:return jsonify(message="You already have a shelf with that name."),409
        db.commit();return jsonify(success=True,id=cur.lastrowid),201
    shelves=db.execute("SELECT id,name,created_at FROM user_shelves WHERE user_id=? ORDER BY id DESC",(user["id"],)).fetchall()
    result=[]
    for s in shelves:
        books=db.execute("""SELECT b.id,b.title,b.author,b.price_paise,b.cover_image FROM shelf_books sb JOIN books b ON b.id=sb.book_id WHERE sb.shelf_id=? ORDER BY sb.added_at DESC""",(s["id"],)).fetchall()
        result.append({**dict(s),"books":[dict(b) for b in books]})
    return jsonify(result)

@part8_bp.route("/api/part8/shelves/<int:sid>", methods=["PATCH","POST"])
def p8_rename_shelf(sid):
    user=_user()
    if not user:return _json_login()
    name=str(_data().get("name","")).strip()
    if not name or len(name)>60:return jsonify(message="Shelf name must be 1–60 characters."),400
    db=get_db()
    cur=db.execute("UPDATE user_shelves SET name=? WHERE id=? AND user_id=?",(name,sid,user["id"]))
    if not cur.rowcount:return jsonify(message="Shelf not found."),404
    db.commit();return jsonify(success=True)

@part8_bp.delete("/api/part8/shelves/<int:sid>")
def p8_delete_shelf(sid):
    user=_user()
    if not user:return _json_login()
    db=get_db();cur=db.execute("DELETE FROM user_shelves WHERE id=? AND user_id=?",(sid,user["id"]))
    if not cur.rowcount:return jsonify(message="Shelf not found."),404
    db.commit();return jsonify(success=True)

@part8_bp.delete("/api/part8/shelves/<int:sid>/books/<int:book_id>")
def p8_remove_shelf_book(sid,book_id):
    user=_user()
    if not user:return _json_login()
    db=get_db();db.execute("DELETE FROM shelf_books WHERE shelf_id=? AND book_id IN (SELECT id FROM user_shelves WHERE id=? AND user_id=?) AND book_id=?",(sid,sid,user["id"],book_id));db.commit()
    return jsonify(success=True)

@part8_bp.post("/api/part8/requests")
def p8_create_request():
    user=_user()
    if not user:return _json_login()
    d=_data();title=str(d.get("title","")).strip();author=str(d.get("author","")).strip();note=str(d.get("note","")).strip()
    if not title or not author or len(title)>160 or len(author)>120 or len(note)>500:return jsonify(message="Enter a title, author and a note up to 500 characters."),400
    db=get_db()
    if db.execute("SELECT COUNT(*) FROM part8_book_requests WHERE user_id=? AND status='Open'",(user["id"],)).fetchone()[0]>=5:return jsonify(message="You can have at most five open requests."),409
    if db.execute("SELECT 1 FROM part8_book_requests WHERE user_id=? AND LOWER(title)=LOWER(?)",(user["id"],title)).fetchone():return jsonify(message="You already requested this title."),409
    cur=db.execute("INSERT INTO part8_book_requests(user_id,title,author,note) VALUES(?,?,?,?)",(user["id"],title,author,note));db.commit()
    return jsonify(success=True,id=cur.lastrowid),201

@part8_bp.get("/api/part8/requests")
def p8_my_requests():
    user=_user()
    if not user:return _json_login()
    rows=get_db().execute("SELECT id,title,author,note,status,created_at FROM part8_book_requests WHERE user_id=? ORDER BY id DESC",(user["id"],)).fetchall()
    return jsonify([dict(r) for r in rows])

@part8_bp.get("/api/part8/admin/requests")
@admin_required
def p8_admin_requests():
    rows=get_db().execute("SELECT br.*,u.name user_name FROM part8_book_requests br JOIN users u ON u.id=br.user_id ORDER BY br.id DESC").fetchall()
    return jsonify([dict(r) for r in rows])

@part8_bp.route("/api/part8/admin/requests/<int:rid>", methods=["PATCH","POST"])
@admin_required
def p8_review_request(rid):
    user=_user(); status=str(_data().get("status",""))
    if status not in ("Approved","Rejected"):return jsonify(message="Status must be Approved or Rejected."),400
    db=get_db();row=db.execute("SELECT title,status FROM part8_book_requests WHERE id=?",(rid,)).fetchone()
    if not row:return jsonify(message="Request not found."),404
    db.execute("UPDATE part8_book_requests SET status=?,reviewed_at=CURRENT_TIMESTAMP WHERE id=?",(status,rid))
    _log(db,user,"request_"+status.lower(),f"Request #{rid}: {row['title']} marked {status}")
    db.commit();return jsonify(success=True)

@part8_bp.get("/api/part8/admin/log")
@admin_required
def p8_admin_log():
    action=request.args.get("action","").strip();db=get_db()
    if action:
        rows=db.execute("SELECT * FROM admin_activity_log WHERE action=? ORDER BY id DESC LIMIT 50",(action,)).fetchall()
    else:rows=db.execute("SELECT * FROM admin_activity_log ORDER BY id DESC LIMIT 50").fetchall()
    return jsonify([dict(r) for r in rows])

@part8_bp.get("/api/part8/admin/waiting-counts")
@admin_required
def p8_waiting_counts():
    rows=get_db().execute("""SELECT b.id,b.title,COUNT(snr.user_id) waiting_count FROM books b
      LEFT JOIN stock_notification_requests snr ON snr.book_id=b.id WHERE b.stock<=0 GROUP BY b.id""").fetchall()
    return jsonify([dict(r) for r in rows])

@part8_bp.after_app_request
def p8_audit_admin_mutations(response):
    try:
        user=_user()
        if user and user["role"]=="admin" and response.status_code<400:
            path=request.path.lower()
            if request.method in ("POST","PUT","PATCH","DELETE") and ("/admin/" in path or path.startswith("/admin")) and "subscription" not in path:
                db=get_db()
                details=f"{request.method} {request.path}"
                safe_fields=("title","author","category","categories","isbn","price","price_paise","stock","status","action")
                changed=[f"{key}={str(request.form.get(key))[:120]}" for key in safe_fields if request.form.get(key) is not None]
                payload=request.get_json(silent=True) or {}
                changed.extend(f"{key}={str(payload.get(key))[:120]}" for key in safe_fields if payload.get(key) is not None)
                if changed: details += " | " + "; ".join(changed)
                _log(db,user,"admin_route_change",details);db.commit()
    except Exception:
        pass
    return response
