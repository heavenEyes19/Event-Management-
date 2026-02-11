from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from datetime import datetime, timedelta

app = Flask(__name__)
import os
from werkzeug.utils import secure_filename

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

app.secret_key = "event_secret_key"

DATABASE = "event_management.db"

# ======================================================
# ================= DATABASE CONNECTION =================
# ======================================================

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# ======================================================
# ================= DATABASE INITIALIZATION =============
# ======================================================

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    # Users Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    """)

    # Membership Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS membership (
            membership_no INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            start_date TEXT,
            end_date TEXT,
            status TEXT
        )
    """)

    conn.commit()

    # Vendor Items Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS vendor_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vendor_username TEXT,
        item_name TEXT NOT NULL,
        price TEXT NOT NULL,
        image TEXT
    )
""")
    cursor.execute("""
CREATE TABLE IF NOT EXISTS cart (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    item_id INTEGER,
    item_name TEXT,
    price INTEGER,
    quantity INTEGER,
    image TEXT
)
""")


    # Default Admin
    cursor.execute("SELECT * FROM users WHERE username='admin'")
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO users (username,password,role) VALUES (?,?,?)",
            ('admin', 'admin123', 'admin')
        )

    # Default User
    cursor.execute("SELECT * FROM users WHERE username='user'")
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO users (username,password,role) VALUES (?,?,?)",
            ('user', 'user123', 'user')
        )

    # Default Vendor
    cursor.execute("SELECT * FROM users WHERE username='vendor'")
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO users (username,password,role) VALUES (?,?,?)",
            ('vendor', 'vendor123', 'vendor')
        )
        

    conn.commit()
    
    conn.close()


init_db()


# ======================================================
# ================= INDEX ===============================
# ======================================================

@app.route('/')
def index():
    return render_template("index.html")


# ======================================================
# ================= REGISTER ============================
# ======================================================

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':

        username = request.form['username']
        password = request.form['password']
        role = request.form['role']
        email = request.form['email']

        if not username or not password or not role or not email:
            flash("All fields are required")
            return redirect(url_for('register'))

        conn = get_db()

        existing_user = conn.execute(
            "SELECT * FROM users WHERE username=?",
            (username,)
        ).fetchone()

        if existing_user:
            flash("Username already exists")
            conn.close()
            return redirect(url_for('register'))

        conn.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            (username, password, role)
        )
        conn.commit()
        conn.close()

        flash("Registration Successful! Please Login.")
        return redirect(url_for('index'))

    return render_template("register.html")


# ======================================================
# ================= LOGIN ROUTES ========================
# ======================================================

def login_user(role):
    username = request.form['username']
    password = request.form['password']

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE username=? AND password=? AND role=?",
        (username, password, role)
    ).fetchone()
    conn.close()

    if user:
        session['username'] = user['username']
        session['role'] = role
        return redirect(url_for('dashboard'))
    else:
        flash("Invalid Credentials")
        return redirect(request.url)


@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        return login_user('admin')
    return render_template("admin_login.html")


@app.route('/vendor_login', methods=['GET', 'POST'])
def vendor_login():
    if request.method == 'POST':
        return login_user('vendor')
    return render_template("vendor_login.html")


@app.route('/user_login', methods=['GET', 'POST'])
def user_login():
    if request.method == 'POST':
        return login_user('user')
    return render_template("user_login.html")


# ======================================================
# ================= DASHBOARD ==========================
# ======================================================
@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('index'))

    if session['role'] == 'vendor':

        conn = get_db()
        vendors = conn.execute(
            "SELECT DISTINCT vendor_username FROM vendor_items"
        ).fetchall()
        conn.close()

        return render_template("vendor_base.html", vendors=vendors)

    elif session['role'] == 'admin':
        return render_template("admin_base.html")

    elif session['role'] == 'user':
        return render_template("user_base.html")

    return redirect(url_for('index'))


#your_items
@app.route('/your_items')
def your_items():
    if 'username' not in session or session['role'] != 'vendor':
        return redirect(url_for('index'))

    conn = get_db()
    items = conn.execute(
        "SELECT * FROM vendor_items WHERE vendor_username=?",
        (session['username'],)
    ).fetchall()
    conn.close()

    return render_template("your_items.html", items=items)
# ======================================================
# ================= ADD ITEMS (VENDOR) =================
# ======================================================

@app.route('/add_items', methods=['GET', 'POST'])
def add_items():
    if 'username' not in session or session['role'] != 'vendor':
        return redirect(url_for('index'))

    if request.method == 'POST':
        item_name = request.form['item_name']
        price = request.form['price']
        image_file = request.files['image']

        filename = None

        if image_file and image_file.filename != "":
            filename = secure_filename(image_file.filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            image_file.save(image_path)

        conn = get_db()
        conn.execute("""
            INSERT INTO vendor_items (vendor_username, item_name, price, image)
            VALUES (?, ?, ?, ?)
        """, (
            session['username'],
            item_name,
            price,
            filename
        ))
        conn.commit()
        conn.close()

        flash("Item Added Successfully!")
        return redirect(url_for('your_items'))

    return render_template("add_items.html")


#delete_items
@app.route('/delete_item/<int:id>')
def delete_item(id):
    if 'username' not in session:
        return redirect(url_for('index'))

    conn = get_db()
    conn.execute("DELETE FROM vendor_items WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect(url_for('add_items'))

#========#
#===User==#
@app.route('/view_vendors')
def view_vendors():
    if 'username' not in session or session['role'] != 'user':
        return redirect(url_for('index'))

    conn = get_db()
    vendors = conn.execute(
        "SELECT username FROM users WHERE role='vendor'"
    ).fetchall()
    conn.close()

    return render_template("view_vendors.html", vendors=vendors)
#view_vendors#
@app.route('/vendor/<vendor_name>')
def vendor_items_by_name(vendor_name):
    if 'username' not in session or session['role'] != 'user':
        return redirect(url_for('index'))

    conn = get_db()
    items = conn.execute(
        "SELECT * FROM vendor_items WHERE vendor_username=?",
        (vendor_name,)
    ).fetchall()
    conn.close()

    return render_template("vendor_items_list.html", items=items, vendor=vendor_name)
#addtoCART
@app.route('/add_to_cart/<int:item_id>')
def add_to_cart(item_id):
    if 'username' not in session or session['role'] != 'user':
        return redirect(url_for('index'))

    conn = get_db()

    item = conn.execute(
        "SELECT * FROM vendor_items WHERE id=?",
        (item_id,)
    ).fetchone()

    if item:
        existing = conn.execute(
            "SELECT * FROM cart WHERE username=? AND item_id=?",
            (session['username'], item_id)
        ).fetchone()

        if existing:
            conn.execute(
                "UPDATE cart SET quantity = quantity + 1 WHERE id=?",
                (existing['id'],)
            )
        else:
            conn.execute("""
                INSERT INTO cart (username, item_id, item_name, price, quantity, image)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                session['username'],
                item_id,
                item['item_name'],
                int(item['price']),
                1,
                item['image']
            ))

        conn.commit()

    conn.close()
    return redirect(url_for('cart'))



#cart
@app.route('/cart')
def cart():
    if 'username' not in session or session['role'] != 'user':
        return redirect(url_for('index'))

    conn = get_db()

    items = conn.execute(
        "SELECT * FROM cart WHERE username=?",
        (session['username'],)
    ).fetchall()

    grand_total = sum(item['price'] * item['quantity'] for item in items)

    conn.close()

    return render_template("cart.html", items=items, grand_total=grand_total)
#REMOVE_ITEM#
@app.route('/remove_cart/<int:id>')
def remove_cart(id):
    if 'username' not in session:
        return redirect(url_for('index'))

    conn = get_db()
    conn.execute("DELETE FROM cart WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect(url_for('cart'))
#remove all items#
@app.route('/delete_all_cart')
def delete_all_cart():
    if 'username' not in session:
        return redirect(url_for('index'))

    conn = get_db()
    conn.execute("DELETE FROM cart WHERE username=?", (session['username'],))
    conn.commit()
    conn.close()

    return redirect(url_for('cart'))



#guest_list
@app.route('/guest_list')
def guest_list():
    if 'username' not in session or session['role'] != 'user':
        return redirect(url_for('index'))

    conn = get_db()
    guests = conn.execute(
        "SELECT * FROM guest_list WHERE username=?",
        (session['username'],)
    ).fetchall()
    conn.close()

    return render_template("guest_list.html", guests=guests)

#order_staus
@app.route('/order_status')
def order_status():
    if 'username' not in session or session['role'] != 'user':
        return redirect(url_for('index'))

    conn = get_db()
    orders = conn.execute(
        "SELECT * FROM orders WHERE username=?",
        (session['username'],)
    ).fetchall()
    conn.close()

    return render_template("order_status.html", orders=orders)

#CHECKOUT
@app.route('/checkout')
def checkout():
    if 'username' not in session or session['role'] != 'user':
        return redirect(url_for('index'))

    conn = get_db()

    items = conn.execute(
        "SELECT * FROM cart WHERE username=?",
        (session['username'],)
    ).fetchall()

    grand_total = sum(item['price'] * item['quantity'] for item in items)

    conn.close()

    if not items:
        return redirect(url_for('cart'))

    return render_template("checkout.html", items=items, grand_total=grand_total)

#ORDER PLACEMENT#
@app.route('/place_order', methods=['POST'])
def place_order():
    if 'username' not in session:
        return redirect(url_for('index'))

    name = request.form['name']
    number = request.form['number']
    email = request.form['email']
    address = request.form['address']
    state = request.form['state']
    city = request.form['city']
    pin_code = request.form['pin_code']
    payment_method = request.form['payment_method']

    conn = get_db()

    cart_items = conn.execute(
        "SELECT * FROM cart WHERE username=?",
        (session['username'],)
    ).fetchall()

    grand_total = sum(item['price'] * item['quantity'] for item in cart_items)

    # Save to orders table (create it if not exists)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT,
        name TEXT,
        number TEXT,
        email TEXT,
        address TEXT,
        state TEXT,
        city TEXT,
        pin_code TEXT,
        payment_method TEXT,
        total INTEGER
    )
    """)

    conn.execute("""
        INSERT INTO orders 
        (username, name, number, email, address, state, city, pin_code, payment_method, total)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        session['username'],
        name, number, email,
        address, state, city,
        pin_code, payment_method,
        grand_total
    ))

    # Clear cart after order
    conn.execute("DELETE FROM cart WHERE username=?", (session['username'],))

    conn.commit()
    conn.close()
    return render_template(
        "order_success.html",
        name=name,
        number=number,
        email=email,
        address=address,
        state=state,
        city=city,
        pin_code=pin_code,
        payment_method=payment_method,
        total=grand_total
)


@app.route('/vendor_request')
def vendor_request():
    if 'username' not in session:
        return redirect(url_for('index'))

    return render_template("vendor_request.html")



# ======================================================
# ================= LOGOUT =============================
# ======================================================

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


# ======================================================
# ================= MAINTENANCE (ADMIN ONLY) ===========
# ======================================================
@app.route('/maintain_user')
def maintain_user():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    conn = get_db()
    users = conn.execute(
        "SELECT * FROM users WHERE role='user'"
    ).fetchall()
    conn.close()

    return render_template("maintain_user.html", users=users)


@app.route('/delete_user/<int:id>')
def delete_user(id):
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    conn = get_db()
    conn.execute("DELETE FROM users WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect(url_for('maintain_user'))

#MAINTAIN VENDORS#
@app.route('/maintain_vendor')
def maintain_vendor():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    conn = get_db()
    vendors = conn.execute(
        "SELECT * FROM users WHERE role='vendor'"
    ).fetchall()
    conn.close()

    return render_template("maintain_vendor.html", vendors=vendors)


@app.route('/delete_vendor/<int:id>')
def delete_vendor(id):
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    conn = get_db()
    conn.execute("DELETE FROM users WHERE id=?", (id,))
    conn.commit()
    conn.close()

    return redirect(url_for('maintain_vendor'))



# ======================================================
# ================= ADD MEMBERSHIP =====================
# ======================================================

@app.route('/add_membership', methods=['GET', 'POST'])
def add_membership():
    if 'username' not in session:
        return redirect(url_for('index'))

    if request.method == 'POST':

        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        duration = request.form.get('duration', '6')

        if not name or not email or not phone:
            flash("All fields are mandatory")
            return redirect(url_for('add_membership'))

        start_date = datetime.now()

        if duration == '6':
            end_date = start_date + timedelta(days=180)
        elif duration == '12':
            end_date = start_date + timedelta(days=365)
        else:
            end_date = start_date + timedelta(days=730)

        conn = get_db()
        conn.execute("""
            INSERT INTO membership (name,email,phone,start_date,end_date,status)
            VALUES (?,?,?,?,?,?)
        """, (
            name,
            email,
            phone,
            start_date.strftime("%Y-%m-%d"),
            end_date.strftime("%Y-%m-%d"),
            "Active"
        ))
        conn.commit()
        conn.close()

        flash("Membership Added Successfully")
        return redirect(url_for('dashboard'))

    return render_template("add_membership.html")


# ======================================================
# ================= UPDATE MEMBERSHIP ==================
# ======================================================

@app.route('/update_membership', methods=['GET', 'POST'])
def update_membership():
    if 'username' not in session:
        return redirect(url_for('index'))

    if request.method == 'POST':
        membership_no = request.form['membership_no']
        action = request.form.get('action', 'extend')

        if not membership_no:
            flash("Membership Number is mandatory")
            return redirect(url_for('update_membership'))

        conn = get_db()
        member = conn.execute(
            "SELECT * FROM membership WHERE membership_no=?",
            (membership_no,)
        ).fetchone()

        if not member:
            flash("Membership not found")
            conn.close()
            return redirect(url_for('update_membership'))

        if action == "extend":
            new_end = datetime.strptime(member['end_date'], "%Y-%m-%d") + timedelta(days=180)
            conn.execute(
                "UPDATE membership SET end_date=? WHERE membership_no=?",
                (new_end.strftime("%Y-%m-%d"), membership_no)
            )

        elif action == "cancel":
            conn.execute(
                "UPDATE membership SET status='Cancelled' WHERE membership_no=?",
                (membership_no,)
            )

        conn.commit()
        conn.close()

        flash("Membership Updated Successfully")
        return redirect(url_for('dashboard'))

    return render_template("update_membership.html")

@app.route('/add_user', methods=['GET', 'POST'])
def add_user():
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn = get_db()
        conn.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            (username, password, 'user')
        )
        conn.commit()
        conn.close()

        return redirect(url_for('maintain_user'))

    return render_template("add_user.html")

@app.route('/update_user/<int:id>', methods=['GET', 'POST'])
def update_user(id):
    if 'username' not in session or session['role'] != 'admin':
        return redirect(url_for('index'))

    conn = get_db()

    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        conn.execute(
            "UPDATE users SET username=?, password=? WHERE id=?",
            (username, password, id)
        )
        conn.commit()
        conn.close()

        return redirect(url_for('maintain_user'))

    user = conn.execute(
        "SELECT * FROM users WHERE id=?",
        (id,)
    ).fetchone()
    conn.close()

    return render_template("update_user.html", user=user)



# ======================================================
# ================= REPORTS ============================
# ======================================================

@app.route('/reports')
def reports():
    if 'username' not in session:
        return redirect(url_for('index'))

    conn = get_db()
    members = conn.execute("SELECT * FROM membership").fetchall()
    conn.close()

    return render_template("reports.html", members=members)


# ======================================================
# ================= TRANSACTIONS =======================
# ======================================================

@app.route('/transactions')
def transactions():
    if 'username' not in session:
        return redirect(url_for('index'))

    return render_template("transactions.html")


# ======================================================
# ================= CHECK DATABASE =====================
# ======================================================

@app.route('/check_db')
def check_db():
    conn = get_db()
    users = conn.execute("SELECT * FROM users").fetchall()
    conn.close()
    return str([dict(row) for row in users])


# ======================================================
# ================= RUN APP ============================
# ======================================================

if __name__ == '__main__':
    app.run(debug=True)
