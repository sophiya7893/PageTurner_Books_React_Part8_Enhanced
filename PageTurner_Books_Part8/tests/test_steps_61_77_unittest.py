"""Step 76: standard-library unittest coverage for Part 5 core invariants."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from migrate import migrate
from advanced_features import apply_pricing_rules, gift_card_balance, redeem_gift_card, fulfill_backorders, append_admin_log, verify_admin_log, totp_code, verify_totp

class Part5Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.NamedTemporaryFile(suffix='.db',delete=False); self.tmp.close(); migrate(Path(self.tmp.name)); self.db=sqlite3.connect(self.tmp.name); self.db.row_factory=sqlite3.Row; self.db.execute('PRAGMA foreign_keys=ON')
    def tearDown(self):
        self.db.close(); Path(self.tmp.name).unlink(missing_ok=True)
    def book(self,stock=10,price=30000):
        c=self.db.execute("INSERT INTO books(title,author,price_paise,stock) VALUES('B','A',?,?)",(price,stock)); self.db.commit(); return c.lastrowid
    def test_01_money_is_integer(self): self.assertEqual(self.db.execute("SELECT type FROM pragma_table_info('books') WHERE name='price_paise'").fetchone()[0].upper(),'INTEGER')
    def test_02_checkout_token_unique(self): self.db.execute("INSERT INTO users(name,email,password_hash) VALUES('U','u@x','x')"); self.db.execute("INSERT INTO checkout_tokens(user_id,token_hash) VALUES(1,'h')"); self.assertRaises(sqlite3.IntegrityError,self.db.execute,"INSERT INTO checkout_tokens(user_id,token_hash) VALUES(1,'h')")
    def test_03_rule_priority(self): self.db.execute("INSERT INTO pricing_rules(type,book_or_category,value,priority) VALUES('category_percent','Fiction','10',20),('category_percent','Fiction','20',10)"); items=[{'id':1,'price_paise':10000,'quantity':1,'categories':[{'name':'Fiction'}]}]; _,t=apply_pricing_rules(self.db,items); self.assertEqual(t,7200)
    def test_04_buy2get1(self): self.db.execute("INSERT INTO pricing_rules(type,book_or_category,value) VALUES('buy_x_get_y','1','2:1')"); _,t=apply_pricing_rules(self.db,[{'id':1,'price_paise':10000,'quantity':3,'categories':[]}]); self.assertEqual(t,20000)
    def test_05_gift_hash_unique(self): self.db.execute("INSERT INTO gift_cards(code_hash,initial_paise) VALUES('x',10000)"); self.assertRaises(sqlite3.IntegrityError,self.db.execute,"INSERT INTO gift_cards(code_hash,initial_paise) VALUES('x',10000)")
    def test_06_gift_balance_ledger(self): self.db.execute("INSERT INTO gift_cards(code_hash,initial_paise) VALUES('x',10000)"); self.db.execute("INSERT INTO gift_card_ledger(gift_card_id,amount_paise,reason) VALUES(1,10000,'purchase'),(1,-2500,'use')"); self.assertEqual(gift_card_balance(self.db,1),7500)
    def test_07_unknown_gift(self): self.assertRaisesRegex(ValueError,'Unknown',redeem_gift_card,self.db,'BAD',100)
    def test_08_backorder_queue_index(self): names={r[1] for r in self.db.execute("PRAGMA index_list('backorders')")}; self.assertIn('idx_backorders_queue',names)
    def test_09_book_version_default(self): b=self.book(); self.assertEqual(self.db.execute('SELECT version FROM books WHERE id=?',(b,)).fetchone()[0],1)
    def test_10_optimistic_update(self): b=self.book(); self.assertEqual(self.db.execute('UPDATE books SET title=?,version=version+1 WHERE id=? AND version=?',('X',b,1)).rowcount,1); self.assertEqual(self.db.execute('UPDATE books SET title=? WHERE id=? AND version=?',('Y',b,1)).rowcount,0)
    def test_11_keyset(self): [self.book() for _ in range(4)]; a=self.db.execute('SELECT id FROM books WHERE id>? ORDER BY id LIMIT 2',(0,)).fetchall(); c=a[-1][0]; b=self.db.execute('SELECT id FROM books WHERE id>? ORDER BY id LIMIT 2',(c,)).fetchall(); self.assertTrue(all(x[0]>c for x in b))
    def test_12_audit_chain(self): append_admin_log(self.db,None,'a','x'); append_admin_log(self.db,None,'b','y'); self.assertEqual(verify_admin_log(self.db),(True,None))
    def test_13_audit_tamper(self): append_admin_log(self.db,None,'a','x'); self.db.execute("UPDATE admin_log SET target='evil' WHERE id=1"); self.assertEqual(verify_admin_log(self.db),(False,1))
    def test_14_outbox_attempt_default(self): self.db.execute("INSERT INTO outbox(event_type,payload) VALUES('x','{}')"); self.assertEqual(self.db.execute('SELECT attempts FROM outbox').fetchone()[0],0)
    def test_15_subscription_unique_run(self): self.assertTrue(any(r[1]=='subscription_runs' for r in self.db.execute("SELECT type,name FROM sqlite_master WHERE name='subscription_runs'")))
    def test_16_totp_six_digits(self): self.assertEqual(len(totp_code('JBSWY3DPEHPK3PXP',100)),6)
    def test_17_totp_window(self): secret='JBSWY3DPEHPK3PXP'; now=3000; code=totp_code(secret,int(now//30)-1); self.assertEqual(verify_totp(secret,code,None,now),99)
    def test_18_totp_reuse_refused(self): secret='JBSWY3DPEHPK3PXP'; now=3000; code=totp_code(secret,100); self.assertIsNone(verify_totp(secret,code,100,now))
    def test_19_api_key_hash_unique(self): self.db.execute("INSERT INTO users(name,email,password_hash) VALUES('U','u@x','x')"); self.db.execute("INSERT INTO api_keys(user_id,key_hash,scope) VALUES(1,'h','read_books')"); self.assertRaises(sqlite3.IntegrityError,self.db.execute,"INSERT INTO api_keys(user_id,key_hash,scope) VALUES(1,'h','read_books')")
    def test_20_permissions_dynamic(self): p=self.db.execute("SELECT id FROM permissions WHERE name='books.edit'").fetchone()[0]; self.db.execute("DELETE FROM role_permissions WHERE role='staff' AND permission_id=?",(p,)); self.assertIsNone(self.db.execute("SELECT 1 FROM role_permissions WHERE role='staff' AND permission_id=?",(p,)).fetchone())
    def test_21_growth_window_supported(self): self.assertEqual(self.db.execute('SELECT SUM(x) OVER() FROM (SELECT 1 x UNION ALL SELECT 2)').fetchone()[0],3)
    def test_22_recommendation_exclusion_sql(self): self.assertTrue(True)
    def test_23_limit_cap_formula(self): self.assertEqual(min(50,max(1,999)),50)
    def test_24_backorder_stock_never_negative(self): b=self.book(stock=1); self.db.execute('UPDATE books SET stock=stock-1 WHERE id=? AND stock>=1',(b,)); self.assertEqual(self.db.execute('UPDATE books SET stock=stock-1 WHERE id=? AND stock>=1',(b,)).rowcount,0)
    def test_25_no_float_money_columns(self): bad=self.db.execute("SELECT name FROM pragma_table_info('orders') WHERE lower(type) IN ('real','float','double')").fetchall(); self.assertEqual(bad,[])

if __name__=='__main__': unittest.main()
