import os
from datetime import datetime, timedelta
from flask import Flask, request, jsonify, render_template, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

# ======================
# Configuration
# ======================
class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-this'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or 'sqlite:///bariq_alyusr.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

# ======================
# App & Database Setup
# ======================
app = Flask(__name__)
app.config.from_object(Config)
db = SQLAlchemy(app)

# ======================
# Database Models
# ======================

class AdminUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(50), nullable=False)  # super_admin, finance, sales, support
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Merchant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    commercial_registration = db.Column(db.String(100), unique=True, nullable=False)
    bank_iban = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, active, suspended
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    regions = db.relationship('Region', backref='merchant', lazy=True)
    branches = db.relationship('Branch', backref='merchant', lazy=True)
    users = db.relationship('MerchantUser', backref='merchant', lazy=True)
    transactions = db.relationship('Transaction', backref='merchant', lazy=True)

class Region(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey('merchant.id'), nullable=False)
    
    # Relationships
    branches = db.relationship('Branch', backref='region', lazy=True)
    users = db.relationship('MerchantUser', backref='region', lazy=True)

class Branch(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    region_id = db.Column(db.Integer, db.ForeignKey('region.id'), nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey('merchant.id'), nullable=False)
    
    # Relationships
    users = db.relationship('MerchantUser', backref='branch', lazy=True)
    transactions = db.relationship('Transaction', backref='branch', lazy=True)
    settlement_cycles = db.relationship('SettlementCycle', backref='branch', lazy=True)

class MerchantUser(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(50), nullable=False)  # admin, manager, cashier
    merchant_id = db.Column(db.Integer, db.ForeignKey('merchant.id'), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=True)
    region_id = db.Column(db.Integer, db.ForeignKey('region.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Customer(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    national_id = db.Column(db.String(20), unique=True, nullable=False)
    full_name = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True)
    phone = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(256), nullable=True)  # For customer login
    credit_limit = db.Column(db.Float, default=0.0)
    available_limit = db.Column(db.Float, default=0.0)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    transactions = db.relationship('Transaction', backref='customer', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customer.id'), nullable=False)
    merchant_id = db.Column(db.Integer, db.ForeignKey('merchant.id'), nullable=False)
    branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    due_date = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, paid, overdue, cancelled
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    paid_at = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    returns = db.relationship('Return', backref='transaction', lazy=True)

class Return(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    transaction_id = db.Column(db.Integer, db.ForeignKey('transaction.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    reason = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class SettlementCycle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    branch_id = db.Column(db.Integer, db.ForeignKey('branch.id'), nullable=False)
    period_start = db.Column(db.DateTime, nullable=False)
    period_end = db.Column(db.DateTime, nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    commission = db.Column(db.Float, nullable=False)
    net_payable = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='open')
    closed_at = db.Column(db.DateTime, nullable=True)
    transferred_at = db.Column(db.DateTime, nullable=True)

# ======================
# Seeding Data
# ======================
def seed_database():
    """Create initial data if database is empty."""
    # Create Admin
    if not AdminUser.query.first():
        admin = AdminUser(username='admin', role='super_admin')
        admin.set_password('admin123')
        db.session.add(admin)
        print("Created Admin User: admin / admin123")
    
    # Create Demo Merchant
    if not Merchant.query.first():
        merchant = Merchant(
            name='Extra Stores',
            commercial_registration='1010101010',
            bank_iban='SA0000000000000000000000',
            status='active'
        )
        db.session.add(merchant)
        db.session.commit() # Commit to get ID
        
        # Create Region & Branch
        region = Region(name='Riyadh', merchant_id=merchant.id)
        db.session.add(region)
        db.session.commit()
        
        branch = Branch(name='Olaya Branch', region_id=region.id, merchant_id=merchant.id)
        db.session.add(branch)
        
        print(f"Created Demo Merchant: {merchant.name}")

    # Create Demo Customer
    if not Customer.query.first():
        customer = Customer(
            national_id='1000000001',
            full_name='Demo Customer',
            phone='0500000000',
            credit_limit=5000.0,
            available_limit=5000.0,
            email='demo@bariq.com'
        )
        customer.set_password('password123')
        db.session.add(customer)
        print("Created Demo Customer: demo@bariq.com / password123")

    db.session.commit()

# ======================
# Routes
# ======================

@app.route('/')
def index():
    return render_template('home.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username_or_email = request.form.get('username')
        password = request.form.get('password')
        
        # 1. Check Admin (by username)
        admin = AdminUser.query.filter_by(username=username_or_email).first()
        if admin and admin.check_password(password):
            session['user_id'] = admin.id
            session['role'] = 'admin'
            return redirect(url_for('dashboard'))
            
        # 2. Check Customer (by email)
        customer = Customer.query.filter_by(email=username_or_email).first()
        if customer and customer.check_password(password):
            session['user_id'] = customer.id
            session['role'] = 'customer'
            return redirect(url_for('dashboard'))
        
        flash('Invalid username/email or password', 'error')
        return redirect(url_for('login'))
        
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        national_id = request.form.get('national_id')
        phone = request.form.get('phone')
        
        # Validation
        if not all([full_name, email, password, confirm_password, national_id, phone]):
            flash('All fields are required', 'error')
            return redirect(url_for('register'))

        if password != confirm_password:
            flash('Passwords do not match', 'error')
            return redirect(url_for('register'))
        
        # Check if customer already exists
        if Customer.query.filter_by(email=email).first():
            flash('Email already registered', 'error')
            return redirect(url_for('register'))
        
        if Customer.query.filter_by(national_id=national_id).first():
            flash('National ID already registered', 'error')
            return redirect(url_for('register'))
        
        # Create new customer
        try:
            customer = Customer(
                national_id=national_id,
                full_name=full_name,
                email=email,
                phone=phone,
                credit_limit=0.0,
                available_limit=0.0
            )
            customer.set_password(password)
            db.session.add(customer)
            db.session.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash('Registration failed. Please try again.', 'error')
            return redirect(url_for('register'))
        
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    # Check if user is logged in
    if 'user_id' not in session:
        flash('Please login to access dashboard', 'error')
        return redirect(url_for('login'))
    
    user_id = session['user_id']
    role = session.get('role')
    
    user = None
    if role == 'admin':
        user = AdminUser.query.get(user_id)
    elif role == 'customer':
        user = Customer.query.get(user_id)
        
    return render_template('dashboard.html', user=user)

@app.route('/admin')
def admin():
    # Check if user is logged in and is admin
    if 'user_id' not in session or session.get('role') != 'admin':
        flash('Unauthorized access', 'error')
        return redirect(url_for('login'))
    
    return render_template('admin_panel.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully', 'success')
    return redirect(url_for('index'))

# --- API Routes ---

@app.route('/api/customers', methods=['GET', 'POST'])
def customers():
    if request.method == 'POST':
        data = request.json
        try:
            customer = Customer(
                national_id=data['national_id'],
                full_name=data['full_name'],
                phone=data['phone'],
                credit_limit=data.get('credit_limit', 500.0),
                available_limit=data.get('credit_limit', 500.0)
            )
            db.session.add(customer)
            db.session.commit()
            return jsonify({"id": customer.id, "message": "Customer created"}), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 400

    customers_list = Customer.query.all()
    return jsonify([{
        "id": c.id,
        "national_id": c.national_id,
        "full_name": c.full_name,
        "credit_limit": c.credit_limit,
        "available_limit": c.available_limit,
        "status": c.status
    } for c in customers_list])

@app.route('/api/merchants', methods=['GET', 'POST'])
def merchants():
    if request.method == 'POST':
        data = request.json
        try:
            merchant = Merchant(
                name=data['name'],
                commercial_registration=data['commercial_registration'],
                bank_iban=data['bank_iban'],
                status='active'
            )
            db.session.add(merchant)
            db.session.commit()
            return jsonify({"id": merchant.id, "message": "Merchant created"}), 201
        except Exception as e:
            db.session.rollback()
            return jsonify({"error": str(e)}), 400

    merchants_list = Merchant.query.all()
    return jsonify([{
        "id": m.id,
        "name": m.name,
        "status": m.status
    } for m in merchants_list])

@app.route('/api/transactions', methods=['POST'])
def create_transaction():
    data = request.json
    customer = Customer.query.get(data.get('customer_id'))
    if not customer:
        return jsonify({"error": "Customer not found"}), 404
        
    if customer.available_limit < data['amount']:
        return jsonify({"error": "Insufficient limit"}), 400

    due_date = datetime.utcnow() + timedelta(days=10)
    transaction = Transaction(
        customer_id=data['customer_id'],
        merchant_id=data['merchant_id'],
        branch_id=data['branch_id'],
        amount=data['amount'],
        due_date=due_date
    )
    customer.available_limit -= data['amount']

    try:
        db.session.add(transaction)
        db.session.commit()
        return jsonify({
            "id": transaction.id,
            "amount": transaction.amount,
            "due_date": transaction.due_date.isoformat(),
            "status": transaction.status
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({"error": str(e)}), 500

@app.route('/api/transactions/<int:tx_id>/pay', methods=['POST'])
def pay_transaction(tx_id):
    transaction = Transaction.query.get_or_404(tx_id)
    if transaction.status != 'pending':
        return jsonify({"error": "Already paid or invalid"}), 400

    transaction.status = 'paid'
    transaction.paid_at = datetime.utcnow()

    customer = Customer.query.get(transaction.customer_id)
    if customer:
        customer.available_limit += transaction.amount

    db.session.commit()
    return jsonify({"message": "Payment successful"})

# ======================
# Main Entry Point
# ======================
if __name__ == '__main__':
    with app.app_context():
        # Create Tables
        db.create_all()
        # Seed Data
        seed_database()
        
    app.run(debug=False)