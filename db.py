import sqlite3
import json
import hashlib

DB_FILE = 'catering.db'

def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_connection()
    c = conn.cursor()
    
    # admins table
    c.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            username TEXT PRIMARY KEY,
            password_hash TEXT NOT NULL
        )
    ''')
    
    # menus table
    c.execute('''
        CREATE TABLE IF NOT EXISTS menus (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            producer_username TEXT NOT NULL,
            restaurant_name TEXT NOT NULL,
            parsed_items TEXT NOT NULL,
            restaurant_url TEXT DEFAULT '',
            FOREIGN KEY (producer_username) REFERENCES admins(username)
        )
    ''')
    
    # Try to add restaurant_url to existing menus table if it doesn't exist
    try:
        c.execute("ALTER TABLE menus ADD COLUMN restaurant_url TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass
    
    # schedule table
    c.execute('''
        CREATE TABLE IF NOT EXISTS schedule (
            date TEXT,
            producer_username TEXT NOT NULL,
            menu_id INTEGER,
            allowed_crew TEXT DEFAULT '',
            PRIMARY KEY (date, producer_username),
            FOREIGN KEY (menu_id) REFERENCES menus(id),
            FOREIGN KEY (producer_username) REFERENCES admins(username)
        )
    ''')
    
    # Try to add allowed_crew to existing schedule table if it doesn't exist
    try:
        c.execute("ALTER TABLE schedule ADD COLUMN allowed_crew TEXT DEFAULT ''")
    except sqlite3.OperationalError:
        pass
    
    # orders table
    c.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            producer_username TEXT NOT NULL,
            user_name TEXT NOT NULL,
            item_name TEXT NOT NULL,
            customizations TEXT,
            FOREIGN KEY (date, producer_username) REFERENCES schedule(date, producer_username)
        )
    ''')
    
    conn.commit()
    conn.close()

def _hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def register_admin(username, password):
    conn = get_connection()
    c = conn.cursor()
    try:
        c.execute('INSERT INTO admins (username, password_hash) VALUES (?, ?)', 
                  (username, _hash_password(password)))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def verify_admin(username, password):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT password_hash FROM admins WHERE username = ?', (username,))
    row = c.fetchone()
    conn.close()
    if row and row['password_hash'] == _hash_password(password):
        return True
    return False

def get_all_admins():
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT username FROM admins')
    rows = c.fetchall()
    conn.close()
    return [r['username'] for r in rows]

def delete_admin(username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('DELETE FROM orders WHERE producer_username = ?', (username,))
    c.execute('DELETE FROM schedule WHERE producer_username = ?', (username,))
    c.execute('DELETE FROM menus WHERE producer_username = ?', (username,))
    c.execute('DELETE FROM admins WHERE username = ?', (username,))
    conn.commit()
    conn.close()

def add_menu(producer_username, restaurant_name, parsed_items):
    conn = get_connection()
    c = conn.cursor()
    c.execute('INSERT INTO menus (producer_username, restaurant_name, parsed_items) VALUES (?, ?, ?)', 
              (producer_username, restaurant_name, json.dumps(parsed_items)))
    conn.commit()
    menu_id = c.lastrowid
    conn.close()
    return menu_id

def get_all_menus(producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM menus WHERE producer_username = ?', (producer_username,))
    rows = c.fetchall()
    conn.close()
    
    menus = []
    for r in rows:
        r_dict = dict(r)
        menus.append({
            "id": r_dict["id"], 
            "restaurant_name": r_dict["restaurant_name"], 
            "restaurant_url": r_dict.get("restaurant_url") or "", 
            "parsed_items": json.loads(r_dict["parsed_items"])
        })
    return menus

def get_menu(menu_id, producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM menus WHERE id = ? AND producer_username = ?', (menu_id, producer_username))
    r = c.fetchone()
    conn.close()
    if r:
        r_dict = dict(r)
        return {
            "id": r_dict["id"], 
            "restaurant_name": r_dict["restaurant_name"], 
            "restaurant_url": r_dict.get("restaurant_url") or "", 
            "parsed_items": json.loads(r_dict["parsed_items"])
        }
    return None

def update_menu_url(menu_id, producer_username, url):
    conn = get_connection()
    c = conn.cursor()
    c.execute('UPDATE menus SET restaurant_url = ? WHERE id = ? AND producer_username = ?', (url, menu_id, producer_username))
    conn.commit()
    conn.close()

def delete_menu(menu_id, producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('DELETE FROM schedule WHERE menu_id = ? AND producer_username = ?', (menu_id, producer_username))
    c.execute('DELETE FROM menus WHERE id = ? AND producer_username = ?', (menu_id, producer_username))
    conn.commit()
    conn.close()

def delete_schedule(date_str, producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('DELETE FROM schedule WHERE date = ? AND producer_username = ?', (date_str, producer_username))
    c.execute('DELETE FROM orders WHERE date = ? AND producer_username = ?', (date_str, producer_username))
    conn.commit()
    conn.close()

def set_schedule(date_str, producer_username, menu_id, allowed_crew=""):
    conn = get_connection()
    c = conn.cursor()
    c.execute('INSERT OR REPLACE INTO schedule (date, producer_username, menu_id, allowed_crew) VALUES (?, ?, ?, ?)', 
              (date_str, producer_username, menu_id, allowed_crew))
    conn.commit()
    conn.close()

def update_schedule_crew(date_str, producer_username, allowed_crew):
    conn = get_connection()
    c = conn.cursor()
    c.execute('UPDATE schedule SET allowed_crew = ? WHERE date = ? AND producer_username = ?', 
              (allowed_crew, date_str, producer_username))
    conn.commit()
    conn.close()

def get_schedule(producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('''
        SELECT schedule.date, schedule.menu_id, schedule.allowed_crew, menus.restaurant_name 
        FROM schedule 
        LEFT JOIN menus ON schedule.menu_id = menus.id 
        WHERE schedule.producer_username = ?
        ORDER BY schedule.date
    ''', (producer_username,))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_scheduled_menu(date_str, producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT menu_id FROM schedule WHERE date = ? AND producer_username = ?', (date_str, producer_username))
    r = c.fetchone()
    conn.close()
    if r:
        return get_menu(r["menu_id"], producer_username)
    return None

def clear_orders(date_str, user_name, producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('DELETE FROM orders WHERE date = ? AND user_name = ? AND producer_username = ?', 
              (date_str, user_name, producer_username))
    conn.commit()
    conn.close()

def place_order(date_str, producer_username, user_name, item_name, customizations):
    conn = get_connection()
    c = conn.cursor()
    c.execute('INSERT INTO orders (date, producer_username, user_name, item_name, customizations) VALUES (?, ?, ?, ?, ?)',
              (date_str, producer_username, user_name, item_name, customizations))
    conn.commit()
    conn.close()

def get_orders_for_date(date_str, producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM orders WHERE date = ? AND producer_username = ?', (date_str, producer_username))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_orders_for_user(user_name, producer_username):
    conn = get_connection()
    c = conn.cursor()
    c.execute('SELECT * FROM orders WHERE user_name = ? AND producer_username = ?', (user_name, producer_username))
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]

# Ensure tables are created when db module is imported
init_db()
