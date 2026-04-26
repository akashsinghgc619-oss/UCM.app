from flask import Flask, render_template, redirect, url_for, request, flash, session
import os

app = Flask(__name__)
app.secret_key = 'ucm_secret_key_2024'
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Dummy data (replace with DB later)
users = {}
constructions = []

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        users[request.form['email']] = {
            'name': request.form['name'],
            'password': request.form['password'],
            'role': 'citizen'
        }
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        pwd = request.form['password']
        if email == 'admin@ucm.gov' and pwd == 'admin123':
            session['user'] = email
            session['role'] = 'admin'
            return redirect(url_for('admin_dashboard'))
        elif email in users and users[email]['password'] == pwd:
            session['user'] = email
            session['role'] = 'citizen'
            return redirect(url_for('dashboard'))
        flash('Invalid credentials.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user' not in session:
        return redirect(url_for('login'))
    my_constructions = [c for c in constructions if c['owner'] == session['user']]
    return render_template('dashboard.html', constructions=my_constructions)

@app.route('/submit', methods=['GET', 'POST'])
def submit_construction():
    if 'user' not in session:
        return redirect(url_for('login'))
    if request.method == 'POST':
        constructions.append({
            'id': len(constructions) + 1,
            'owner': session['user'],
            'address': request.form['address'],
            'type': request.form['type'],
            'area': request.form['area'],
            'status': 'Pending Review',
            'ai_flag': None,
            'admin_verdict': None,
            'surveillance_images': []
        })
        flash('Construction registered successfully!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('submit_construction.html')

@app.route('/upload/<int:cid>', methods=['GET', 'POST'])
def upload_surveillance(cid):
    if 'user' not in session:
        return redirect(url_for('login'))
    construction = next((c for c in constructions if c['id'] == cid), None)
    if request.method == 'POST':
        file = request.files.get('image')
        if file:
            filename = f"surv_{cid}_{file.filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            construction['surveillance_images'].append(filename)
            # Simulate AI analysis
            construction['ai_flag'] = 'Potential deviation detected' if len(construction['surveillance_images']) % 2 == 0 else 'No issues found'
            flash('Image uploaded. AI analysis complete.', 'success')
    return render_template('upload_surveillance.html', construction=construction)

@app.route('/admin')
def admin_dashboard():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    return render_template('admin/dashboard.html', constructions=constructions)

@app.route('/admin/review/<int:cid>', methods=['GET', 'POST'])
def admin_review(cid):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    construction = next((c for c in constructions if c['id'] == cid), None)
    if request.method == 'POST':
        construction['admin_verdict'] = request.form['verdict']
        construction['status'] = request.form['verdict']
        flash(f'Construction marked as {request.form["verdict"]}.', 'success')
        return redirect(url_for('admin_dashboard'))
    return render_template('admin/review.html', construction=construction)

if __name__ == '__main__':
    app.run(debug=True)
from flask import Flask
import os
from config import Config
from extensions import db, login_manager
from models import User

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    # Register blueprints
    from routes.auth import auth
    from routes.citizen import citizen
    from routes.admin import admin_bp

    app.register_blueprint(auth)
    app.register_blueprint(citizen)
    app.register_blueprint(admin_bp)

    # Create DB tables and seed admin user
    with app.app_context():
        db.create_all()
        _seed_admin()

    return app

def _seed_admin():
    """Create default admin if not exists."""
    if not User.query.filter_by(email='admin@ucm.gov').first():
        admin = User(name='UCM Administrator', email='admin@ucm.gov', role='admin')
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print('✓ Admin user created: admin@ucm.gov / admin123')

app = create_app()

if __name__ == '__main__':
    app.run(debug=True)