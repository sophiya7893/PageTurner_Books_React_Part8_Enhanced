"""Step 77: 20-thread last-copy checkout stress demonstration."""
import os, sqlite3, tempfile, threading
from pathlib import Path
from migrate import migrate


def main():
    fd,path=tempfile.mkstemp(suffix='.db'); os.close(fd)
    try:
        migrate(Path(path))
        c=sqlite3.connect(path); c.execute("INSERT INTO books(title,author,price_paise,stock) VALUES('Last Copy','Stress Test',10000,1)"); bid=c.execute('SELECT last_insert_rowid()').fetchone()[0]; c.commit(); c.close()
        barrier=threading.Barrier(20); results=[]; lock=threading.Lock()
        def buy(n):
            conn=sqlite3.connect(path,timeout=15,isolation_level=None)
            try:
                barrier.wait(); conn.execute('BEGIN IMMEDIATE'); changed=conn.execute('UPDATE books SET stock=stock-1 WHERE id=? AND stock>=1',(bid,))
                if changed.rowcount==1:
                    conn.execute("INSERT INTO orders(customer_name,subtotal_paise,total_paise,status) VALUES(?,10000,10000,'Placed')",(f'Thread {n}',)); conn.commit(); result='success'
                else: conn.rollback(); result='sold out'
            except Exception as exc:
                try: conn.rollback()
                except Exception: pass
                result=f'error: {exc}'
            finally: conn.close()
            with lock: results.append(result)
        threads=[threading.Thread(target=buy,args=(i,)) for i in range(20)]
        for t in threads:t.start()
        for t in threads:t.join()
        conn=sqlite3.connect(path); stock=conn.execute('SELECT stock FROM books WHERE id=?',(bid,)).fetchone()[0]; orders=conn.execute('SELECT COUNT(*) FROM orders').fetchone()[0]; conn.close()
        print(f'successes={results.count("success")} orders={orders} final_stock={stock}')
        assert results.count('success')==1 and orders==1 and stock==0
        print('PASS: exactly one order won the last copy; stock never went below zero.')
    finally:
        try: os.remove(path)
        except OSError: pass

if __name__=='__main__': main()
