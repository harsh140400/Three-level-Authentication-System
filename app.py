from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy import select
import pyotp
import qrcode
from io import BytesIO
import base64
import os

app = Flask(__name__)
app.secret_key = 'three-level-auth-2026-super-secure-key-change-this-in-prod'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db = SQLAlchemy(app)

# User model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    otp_secret = db.Column(db.String(32), nullable=False)
    sec_question = db.Column(db.String(200), nullable=False)
    sec_answer = db.Column(db.String(150), nullable=False)

# Create tables
with app.app_context():
    db.create_all()

@app.route('/')
def index():
    return redirect(url_for('login1'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        sec_question = request.form.get('sec_question')
        sec_answer = request.form.get('sec_answer')
        
        if not all([email, password, sec_question, sec_answer]):
            flash('Please fill all fields', 'danger')
            return render_template('register.html')
            
        password_hash = generate_password_hash(password)
        sec_answer_hash = generate_password_hash(sec_answer)
        otp_secret = pyotp.random_base32()
        
        # Check if user exists
        existing_user = db.session.execute(select(User).filter_by(email=email)).scalar()
        if existing_user:
            flash('Email already registered', 'danger')
            return render_template('register.html')
            
        # Create user
        user = User(
            email=email,
            password=password_hash,
            otp_secret=otp_secret,
            sec_question=sec_question,
            sec_answer=sec_answer_hash
        )
        db.session.add(user)
        db.session.commit()
        
        # Generate QR code for TOTP
        totp_uri = pyotp.totp.TOTP(otp_secret).provisioning_uri(
            name=email, issuer_name='ThreeLevelAuth'
        )
        qr = qrcode.make(totp_uri)
        qr_buffer = BytesIO()
        qr.save(qr_buffer, format='PNG')
        qr_buffer.seek(0)
        
        return render_template('totp_setup.html', 
                             qr_image=base64.b64encode(qr_buffer.read()).decode())
    
    return render_template('register.html')

@app.route('/login1', methods=['GET', 'POST'])
def login1():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not email or not password:
            flash('Please enter email and password', 'danger')
            return render_template('login1.html')
            
        user = db.session.execute(select(User).filter_by(email=email)).scalar()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            return redirect(url_for('login2'))
        flash('Invalid email or password', 'danger')
    return render_template('login1.html')

@app.route('/login2', methods=['GET', 'POST'])
def login2():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login1'))
    
    user = db.session.execute(select(User).filter_by(id=user_id)).scalar()
    if not user:
        return redirect(url_for('login1'))
    
    totp = pyotp.TOTP(user.otp_secret)
    if request.method == 'POST':
        otp = request.form.get('otp')
        if otp and totp.verify(otp):
            return redirect(url_for('login3'))
        flash('Invalid OTP. Check your authenticator app.', 'danger')
    return render_template('login2.html')

@app.route('/login3', methods=['GET', 'POST'])
def login3():
    user_id = session.get('user_id')
    if not user_id:
        return redirect(url_for('login1'))
    
    user = db.session.execute(select(User).filter_by(id=user_id)).scalar()
    if not user:
        return redirect(url_for('login1'))
    
    if request.method == 'POST':
        sec_answer = request.form.get('sec_answer')
        if sec_answer and check_password_hash(user.sec_answer, sec_answer):
            flash('Login successful! Welcome to secure area.', 'success')
            return redirect(url_for('dashboard'))
        flash('Incorrect security answer', 'danger')
    return render_template('login3.html', question=user.sec_question)

@app.route('/dashboard')
def dashboard():
    if not session.get('user_id'):
        return redirect(url_for('login1'))
    return render_template('dashboard.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully', 'success')
    return redirect(url_for('login1'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)
