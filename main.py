from flask import Flask, render_template, request, redirect, session, url_for, abort, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime, date, timedelta
from decimal import Decimal
import os

app = Flask(__name__, static_folder='.', static_url_path='/static')
app.secret_key = "budget_tracking_system_secret"

basedir = os.path.abspath(os.path.dirname(__file__))
instance_folder = os.path.join(basedir, 'instance')
os.makedirs(instance_folder, exist_ok=True)

db_path = os.path.join(instance_folder, 'budget_tracker.db')
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    incomes = db.relationship('Income', backref='user', lazy=True, cascade='all, delete-orphan')
    expenses = db.relationship('Expense', backref='user', lazy=True, cascade='all, delete-orphan')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Category(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    type = db.Column(db.String(20), nullable=False)  # 'income' or 'expense'
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    incomes = db.relationship('Income', backref='category', lazy=True, cascade='all, delete-orphan')
    expenses = db.relationship('Expense', backref='category', lazy=True, cascade='all, delete-orphan')

class Income(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    transaction_date = db.Column(db.Date, nullable=False, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    description = db.Column(db.String(500), nullable=True)
    transaction_date = db.Column(db.Date, nullable=False, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

@app.route('/')
def index():
    if 'username' in session:
        return redirect(url_for('dashboard'))
    return render_template('Homepage.html')

@app.route('/loginpage')
def loginpage():
    return render_template('Loginpage.html')

@app.route('/about')
def aboutpage():
    return render_template('Aboutpage.html')

@app.route('/registerpage')
def registerpage():
    return render_template('Register.html')

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('index'))

    try:
        current_user = User.query.filter_by(username=session['username']).first()
        if not current_user:
            flash('User not found. Please log in again.', 'error')
            return redirect(url_for('loginpage'))
        
        # Get all transactions for the current user
        all_incomes = Income.query.filter_by(user_id=current_user.id).all()
        all_expenses = Expense.query.filter_by(user_id=current_user.id).all()
        
        # Calculate totals
        total_income = sum(float(income.amount) for income in all_incomes)
        total_expenses = sum(float(expense.amount) for expense in all_expenses)
        balance = total_income - total_expenses
        
        # This month's transactions
        today = date.today()
        first_day_month = date(today.year, today.month, 1)
        month_incomes = Income.query.filter_by(user_id=current_user.id).filter(
            Income.transaction_date >= first_day_month
        ).all()
        month_expenses = Expense.query.filter_by(user_id=current_user.id).filter(
            Expense.transaction_date >= first_day_month
        ).all()
        
        month_income = sum(float(income.amount) for income in month_incomes)
        month_expenses = sum(float(expense.amount) for expense in month_expenses)
        
        # Get categories
        income_categories = Category.query.filter_by(user_id=current_user.id, type='income').all()
        expense_categories = Category.query.filter_by(user_id=current_user.id, type='expense').all()
        
        # If no categories exist, create default ones
        if not income_categories and not expense_categories:
            default_income_cats = ['Salary', 'Freelance', 'Investment', 'Other Income']
            default_expense_cats = ['Food', 'Transportation', 'Entertainment', 'Bills', 'Shopping', 'Healthcare', 'Education', 'Other']
            
            for cat_name in default_income_cats:
                cat = Category(name=cat_name, type='income', user_id=current_user.id)
                db.session.add(cat)
            
            for cat_name in default_expense_cats:
                cat = Category(name=cat_name, type='expense', user_id=current_user.id)
                db.session.add(cat)
            
            db.session.commit()
            income_categories = Category.query.filter_by(user_id=current_user.id, type='income').all()
            expense_categories = Category.query.filter_by(user_id=current_user.id, type='expense').all()
        
        # Recent transactions
        recent_incomes = Income.query.filter_by(user_id=current_user.id).order_by(
            Income.created_at.desc()
        ).limit(5).all()
        recent_expenses = Expense.query.filter_by(user_id=current_user.id).order_by(
            Expense.created_at.desc()
        ).limit(5).all()
        
        # Expenses by category
        expenses_by_category = {}
        for expense in all_expenses:
            cat_name = expense.category.name
            if cat_name not in expenses_by_category:
                expenses_by_category[cat_name] = 0
            expenses_by_category[cat_name] += float(expense.amount)
        
        # Top spending categories
        top_categories = sorted(expenses_by_category.items(), key=lambda x: x[1], reverse=True)[:5]
        
        return render_template(
            'Dashboard.html',
            username=current_user.username,
            is_admin=current_user.is_admin,
            total_income=total_income,
            total_expenses=total_expenses,
            balance=balance,
            month_income=month_income,
            month_expenses=month_expenses,
            income_categories=income_categories,
            expense_categories=expense_categories,
            recent_incomes=recent_incomes,
            recent_expenses=recent_expenses,
            top_categories=top_categories,
            expenses_by_category=expenses_by_category,
            today_date=date.today().isoformat()
        )
    except Exception as e:
        flash('An error occurred while loading the dashboard. Please try again.', 'error')
        print(f"Dashboard error: {str(e)}")
        import traceback
        traceback.print_exc()
        return redirect(url_for('index'))

@app.route('/login', methods=['POST'])
def login():
    if request.method == 'POST':
        try:
            username = request.form['username']
            password = request.form['password']
            
            if not username or not password:
                flash('Username and password are required.', 'error')
                return redirect(url_for('loginpage'))
            
            user = User.query.filter_by(username=username).first()

            if user and user.check_password(password):
                session['username'] = username
                flash('Welcome back! Ready to track your budget! 💰', 'success')
                return redirect(url_for('dashboard'))
            else:
                flash('Invalid username or password. Please try again.', 'error')
        except Exception as e:
            flash('An error occurred during login. Please try again.', 'error')
            print(f"Login error: {str(e)}")
    
    return redirect(url_for('loginpage'))

@app.route('/register', methods=['POST'])
def register():
    if request.method == 'POST':
        try:
            username = request.form['new_username']
            password = request.form['new_password']
            
            if not username or not password:
                flash('Username and password are required.', 'error')
                return redirect(url_for('registerpage'))
            
            user = User.query.filter_by(username=username).first()
            if user:
                flash('Username already exists. Please choose a different username.', 'error')
                return redirect(url_for('registerpage'))
            
            is_first_user = User.query.first() is None
            new_user = User(username=username, is_admin=is_first_user)
            new_user.set_password(password)
            db.session.add(new_user)
            db.session.commit()
            
            session['username'] = username
            flash('Account created successfully! Welcome to Budget Tracking System! 💰', 'success')
            return redirect(url_for('dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('An error occurred during registration. Please try again.', 'error')
            print(f"Registration error: {str(e)}")
            return redirect(url_for('registerpage'))

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('index'))

# Income Management Routes
@app.route('/income/create', methods=['POST'])
def create_income():
    if 'username' not in session:
        return redirect(url_for('index'))

    try:
        current_user = User.query.filter_by(username=session['username']).first()
        if not current_user:
            return redirect(url_for('index'))
        
        amount = float(request.form.get('amount', 0))
        category_id = int(request.form.get('category_id', 0))
        description = request.form.get('description', '').strip()
        transaction_date = request.form.get('transaction_date', date.today().isoformat())

        if amount <= 0:
            flash('Amount must be greater than 0', 'error')
            return redirect(url_for('dashboard'))

        if not category_id:
            flash('Category is required', 'error')
            return redirect(url_for('dashboard'))

        category = Category.query.filter_by(id=category_id, user_id=current_user.id, type='income').first()
        if not category:
            flash('Invalid category', 'error')
            return redirect(url_for('dashboard'))

        try:
            trans_date = datetime.strptime(transaction_date, '%Y-%m-%d').date()
        except:
            trans_date = date.today()

        new_income = Income(
            user_id=current_user.id,
            category_id=category_id,
            amount=amount,
            description=description,
            transaction_date=trans_date
        )
        db.session.add(new_income)
        db.session.commit()
        flash(f'Income of ${amount:.2f} added successfully!', 'success')
        return redirect(url_for('dashboard'))
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while adding income. Please try again.', 'error')
        print(f"Income creation error: {str(e)}")
        return redirect(url_for('dashboard'))

@app.route('/income/<int:income_id>/delete', methods=['POST'])
def delete_income(income_id):
    if 'username' not in session:
        return redirect(url_for('index'))

    try:
        current_user = User.query.filter_by(username=session['username']).first()
        income = Income.query.get_or_404(income_id)
        
        if income.user_id != current_user.id:
            flash('Unauthorized access', 'error')
            return redirect(url_for('dashboard'))
        
        db.session.delete(income)
        db.session.commit()
        flash('Income deleted successfully', 'info')
        return redirect(url_for('dashboard'))
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting income. Please try again.', 'error')
        print(f"Income deletion error: {str(e)}")
        return redirect(url_for('dashboard'))

# Expense Management Routes
@app.route('/expense/create', methods=['POST'])
def create_expense():
    if 'username' not in session:
        return redirect(url_for('index'))

    try:
        current_user = User.query.filter_by(username=session['username']).first()
        if not current_user:
            return redirect(url_for('index'))
        
        amount = float(request.form.get('amount', 0))
        category_id = int(request.form.get('category_id', 0))
        description = request.form.get('description', '').strip()
        transaction_date = request.form.get('transaction_date', date.today().isoformat())

        if amount <= 0:
            flash('Amount must be greater than 0', 'error')
            return redirect(url_for('dashboard'))

        if not category_id:
            flash('Category is required', 'error')
            return redirect(url_for('dashboard'))

        category = Category.query.filter_by(id=category_id, user_id=current_user.id, type='expense').first()
        if not category:
            flash('Invalid category', 'error')
            return redirect(url_for('dashboard'))

        try:
            trans_date = datetime.strptime(transaction_date, '%Y-%m-%d').date()
        except:
            trans_date = date.today()

        new_expense = Expense(
            user_id=current_user.id,
            category_id=category_id,
            amount=amount,
            description=description,
            transaction_date=trans_date
        )
        db.session.add(new_expense)
        db.session.commit()
        flash(f'Expense of ${amount:.2f} added successfully!', 'success')
        return redirect(url_for('dashboard'))
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while adding expense. Please try again.', 'error')
        print(f"Expense creation error: {str(e)}")
        return redirect(url_for('dashboard'))

@app.route('/expense/<int:expense_id>/delete', methods=['POST'])
def delete_expense(expense_id):
    if 'username' not in session:
        return redirect(url_for('index'))

    try:
        current_user = User.query.filter_by(username=session['username']).first()
        expense = Expense.query.get_or_404(expense_id)
        
        if expense.user_id != current_user.id:
            flash('Unauthorized access', 'error')
            return redirect(url_for('dashboard'))
        
        db.session.delete(expense)
        db.session.commit()
        flash('Expense deleted successfully', 'info')
        return redirect(url_for('dashboard'))
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting expense. Please try again.', 'error')
        print(f"Expense deletion error: {str(e)}")
        return redirect(url_for('dashboard'))

# Category Management Routes
@app.route('/category/create', methods=['POST'])
def create_category():
    if 'username' not in session:
        return redirect(url_for('index'))

    try:
        current_user = User.query.filter_by(username=session['username']).first()
        if not current_user:
            return redirect(url_for('index'))
        
        name = request.form.get('name', '').strip()
        category_type = request.form.get('type', '').strip()

        if not name or not category_type:
            flash('Name and type are required', 'error')
            return redirect(url_for('dashboard'))

        if category_type not in ['income', 'expense']:
            flash('Type must be income or expense', 'error')
            return redirect(url_for('dashboard'))

        # Check if category already exists for this user
        existing = Category.query.filter_by(name=name, type=category_type, user_id=current_user.id).first()
        if existing:
            flash('Category already exists', 'error')
            return redirect(url_for('dashboard'))

        new_category = Category(
            name=name,
            type=category_type,
            user_id=current_user.id
        )
        db.session.add(new_category)
        db.session.commit()
        flash(f'Category "{name}" added successfully!', 'success')
        return redirect(url_for('dashboard'))
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while adding category. Please try again.', 'error')
        print(f"Category creation error: {str(e)}")
        return redirect(url_for('dashboard'))

@app.route('/reports')
def reports():
    if 'username' not in session:
        return redirect(url_for('index'))

    try:
        current_user = User.query.filter_by(username=session['username']).first()
        if not current_user:
            return redirect(url_for('index'))
        
        # Get all transactions
        all_incomes = Income.query.filter_by(user_id=current_user.id).all()
        all_expenses = Expense.query.filter_by(user_id=current_user.id).all()
        
        # Calculate totals
        total_income = sum(float(income.amount) for income in all_incomes)
        total_expenses = sum(float(expense.amount) for expense in all_expenses)
        balance = total_income - total_expenses
        
        # This month
        today = date.today()
        first_day_month = date(today.year, today.month, 1)
        month_incomes = Income.query.filter_by(user_id=current_user.id).filter(
            Income.transaction_date >= first_day_month
        ).all()
        month_expenses = Expense.query.filter_by(user_id=current_user.id).filter(
            Expense.transaction_date >= first_day_month
        ).all()
        month_income = sum(float(income.amount) for income in month_incomes)
        month_expenses = sum(float(expense.amount) for expense in month_expenses)
        
        # This year
        first_day_year = date(today.year, 1, 1)
        year_incomes = Income.query.filter_by(user_id=current_user.id).filter(
            Income.transaction_date >= first_day_year
        ).all()
        year_expenses = Expense.query.filter_by(user_id=current_user.id).filter(
            Expense.transaction_date >= first_day_year
        ).all()
        year_income = sum(float(income.amount) for income in year_incomes)
        year_expenses = sum(float(expense.amount) for expense in year_expenses)
        
        # Expenses by category
        expenses_by_category = {}
        for expense in all_expenses:
            cat_name = expense.category.name
            if cat_name not in expenses_by_category:
                expenses_by_category[cat_name] = 0
            expenses_by_category[cat_name] += float(expense.amount)
        
        # Income by category
        income_by_category = {}
        for income in all_incomes:
            cat_name = income.category.name
            if cat_name not in income_by_category:
                income_by_category[cat_name] = 0
            income_by_category[cat_name] += float(income.amount)
        
        # Recent transactions
        recent_transactions = []
        for income in all_incomes[:10]:
            recent_transactions.append({
                'type': 'income',
                'amount': float(income.amount),
                'category': income.category.name,
                'description': income.description,
                'date': income.transaction_date,
                'id': income.id
            })
        for expense in all_expenses[:10]:
            recent_transactions.append({
                'type': 'expense',
                'amount': float(expense.amount),
                'category': expense.category.name,
                'description': expense.description,
                'date': expense.transaction_date,
                'id': expense.id
            })
        
        recent_transactions.sort(key=lambda x: x['date'], reverse=True)
        recent_transactions = recent_transactions[:20]
        
        return render_template(
            'Reports.html',
            total_income=total_income,
            total_expenses=total_expenses,
            balance=balance,
            month_income=month_income,
            month_expenses=month_expenses,
            year_income=year_income,
            year_expenses=year_expenses,
            expenses_by_category=expenses_by_category,
            income_by_category=income_by_category,
            recent_transactions=recent_transactions
        )
    except Exception as e:
        flash('An error occurred while loading reports. Please try again.', 'error')
        print(f"Reports error: {str(e)}")
        return redirect(url_for('dashboard'))

@app.route('/change_password', methods=['POST'])
def change_password():
    if 'username' not in session:
        return redirect(url_for('index'))
    current_user = User.query.filter_by(username=session['username']).first()
    current_password = request.form.get('current_password', '')
    new_password = request.form.get('new_password', '')
    if not current_user.check_password(current_password):
        return redirect(url_for('dashboard'))
    if not new_password:
        return redirect(url_for('dashboard'))
    current_user.set_password(new_password)
    db.session.commit()
    return redirect(url_for('dashboard'))

def init_db():
    with app.app_context():
        try:
            db.create_all()
            if os.path.exists(db_path):
                file_size = os.path.getsize(db_path)
                print(f"Database initialized successfully!")
                print(f"Location: {db_path}")
                print(f"Size: {file_size} bytes")
                print(f"Tables: User, Category, Income, Expense")
            else:
                print(f"Warning: Database file not found at {db_path}")
        except Exception as e:
            print(f"Error initializing database: {str(e)}")
            import traceback
            traceback.print_exc()

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
