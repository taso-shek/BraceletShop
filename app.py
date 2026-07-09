from flask import Flask, render_template, redirect, url_for, flash, request, session
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, TextAreaField, FloatField
from wtforms.validators import DataRequired, Email, EqualTo, Length
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'tbc_techschool_geolab_secret_key_2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# --- 1. მონაცემთა ბაზის მოდელები ---

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    price = db.Column(db.Float, nullable=False)
    image_url = db.Column(db.String(200), default='default.jpg')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- 2. ვალიდაციის ფორმები (Flask-WTForms) ---

class RegisterForm(FlaskForm):
    username = StringField('მომხმარებლის სახელი', validators=[DataRequired(), Length(min=4, max=20)])
    email = StringField('ელ-ფოსტა', validators=[DataRequired(), Email()])
    password = PasswordField('პაროლი', validators=[DataRequired(), Length(min=6)])
    confirm_password = PasswordField('გაიმეორეთ პაროლი', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('რეგისტრაცია')

class LoginForm(FlaskForm):
    email = StringField('ელ-ფოსტა', validators=[DataRequired(), Email()])
    password = PasswordField('პაროლი', validators=[DataRequired()])
    submit = SubmitField('შესვლა')

class ProductForm(FlaskForm):
    title = StringField('სამაჯურის დასახელება', validators=[DataRequired()])
    description = TextAreaField('აღწერა', validators=[DataRequired()])
    price = FloatField('ფასი (₾)', validators=[DataRequired()])
    image_url = StringField('სურათის ბმული/სახელი', default='default.jpg')
    submit = SubmitField('პროდუქტის დამატება')

# --- 3. მარშრუტები (Routes) ---

@app.route('/')
def home():
    products = Product.query.all()
    return render_template('home.html', products=products)

@app.route('/product/<int:product_id>')
def product_detail(product_id):
    product = Product.query.get_or_404(product_id)
    return render_template('product_detail.html', product=product)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    form = RegisterForm()
    if form.validate_on_submit():
        hashed_pw = generate_password_hash(form.password.data, method='pbkdf2:sha256')
        is_first = User.query.count() == 0
        new_user = User(username=form.username.data, email=form.email.data, password=hashed_pw, is_admin=is_first)
        db.session.add(new_user)
        db.session.commit()
        flash('რეგისტრაცია წარმატებით გაიარეთ! შეგიძლიათ შეხვიდეთ სისტემაში.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(email=form.email.data).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            flash(f'მოგესალმებით, {user.username}!', 'success')
            return redirect(url_for('home'))
        else:
            flash('არასწორი ელ-ფოსტა ან პაროლი.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    session.pop('cart', None) # გამოსვლისას კალათის გასუფთავება
    flash('თქვენ გამოხვედით სისტემიდან.', 'info')
    return redirect(url_for('home'))

# კალათაში დამატება
@app.route('/add-to-cart/<int:product_id>')
def add_to_cart(product_id):
    if 'cart' not in session:
        session['cart'] = []
    
    # მარტივი სესიის კალათა, სადაც ვინახავთ ID-ებს
    cart = session['cart']
    cart.append(product_id)
    session['cart'] = cart
    
    flash('სამაჯური წარმატებით დაემატა კალათაში!', 'success')
    return redirect(url_for('home'))

# კალათის გვერდი
@app.route('/cart')
def cart_page():
    cart_ids = session.get('cart', [])
    products = [Product.query.get(p_id) for p_id in cart_ids if Product.query.get(p_id)]
    total_price = sum([p.price for p in products])
    return render_template('cart.html', products=products, total_price=total_price)

# კალათის გასუფთავება / შეკვეთა
@app.route('/checkout')
def checkout():
    session.pop('cart', None)
    flash('გმადლობთ შეკვეთისთვის! ჩვენი კურიერი მალე დაგიკავშირდებათ.', 'success')
    return redirect(url_for('home'))

# ადმინისტრატორის მარშრუტი
@app.route('/admin/add-product', methods=['GET', 'POST'])
@login_required
def add_product():
    if not current_user.is_admin:
        flash('ამ გვერდზე წვდომა მხოლოდ ადმინს აქვს!', 'danger')
        return redirect(url_for('home'))
    
    form = ProductForm()
    if form.validate_on_submit():
        new_product = Product(
            title=form.title.data,
            description=form.description.data,
            price=form.price.data,
            image_url=form.image_url.data
        )
        db.session.add(new_product)
        db.session.commit()
        flash('ახალი სამაჯური წარმატებით დაემატა კატალოგში!', 'success')
        return redirect(url_for('home'))
    return render_template('add_product.html', form=form)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)