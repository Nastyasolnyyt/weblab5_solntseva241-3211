import os
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import check_password_hash, generate_password_hash
from functools import wraps
from models import db, User, Role, VisitLog
from reports import reports_bp

app = Flask(__name__)
app.secret_key = 'super_secret_key_lab5'


basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{os.path.join(basedir, "app.db")}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
app.register_blueprint(reports_bp)

login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# --- Автоматическое логирование ---
@app.before_request
def log_visit():
    if request.path.startswith('/static'):
        return
    log = VisitLog(
        path=request.path,
        user_id=current_user.id if current_user.is_authenticated else None
    )
    db.session.add(log)
    db.session.commit()

# --- Декоратор проверки прав ---
def check_rights(action):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            
            # Безопасное получение роли
            role = current_user.role.name if current_user.role else None
            can_access = False

            if role == 'Администратор':
                can_access = True
            elif role == 'Пользователь':
                target_user_id = kwargs.get('user_id')
                if action in ['view_user', 'edit_user'] and target_user_id == current_user.id:
                    can_access = True
            
            if not can_access:
                flash("У вас недостаточно прав.", "warning")
                return redirect(url_for('index'))
            return func(*args, **kwargs)
        return wrapper
    return decorator

@app.route('/')
def index():
    users = User.query.all()
    return render_template('index.html', users=users)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(login=request.form['login']).first()
        if user and check_password_hash(user.password_hash, request.form['password']):
            login_user(user)
            return redirect(url_for('index'))
        flash('Неверный логин или пароль', 'error')
    return render_template('login.html')

@app.route('/logout')
def logout():
    logout_user()
    return redirect(url_for('index'))

@app.route('/users/<int:user_id>')
@login_required
@check_rights('view_user')
def view_user(user_id):
    user = db.session.get(User, user_id)
    return render_template('view_user.html', user=user)

@app.route('/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
@check_rights('edit_user')
def edit_user(user_id):
    user = db.session.get(User, user_id)
    roles = Role.query.all()
    if request.method == 'POST':
        user.first_name = request.form['first_name']
        user.last_name = request.form['last_name']
        if current_user.role.name == 'Администратор':
            user.role_id = request.form['role_id']
        db.session.commit()
        flash('Данные обновлены', 'success')
        return redirect(url_for('index'))
    return render_template('edit_user.html', user=user, roles=roles)

@app.route('/create_user', methods=['GET', 'POST'])
@login_required
def create_user():
    if current_user.role.name != 'Администратор':
        flash("Только администратор может создавать пользователей", "error")
        return redirect(url_for('index'))
    
    roles = Role.query.all()
    if request.method == 'POST':
        # Создаем нового пользователя
        new_user = User(
            login=request.form['login'],
            password_hash=generate_password_hash(request.form['password']),
            first_name=request.form['first_name'],
            last_name=request.form['last_name'],
            middle_name=request.form.get('middle_name', ''),
            role_id=request.form['role_id']
        )
        db.session.add(new_user)
        db.session.commit()
        flash('Пользователь успешно создан!', 'success')
        return redirect(url_for('index'))
        
    return render_template('create_user.html', roles=roles)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        if not Role.query.first():
            admin_role = Role(name='Администратор', description='Полный доступ')
            user_role = Role(name='Пользователь', description='Ограниченный доступ')
            db.session.add(admin_role)
            db.session.add(user_role)
            db.session.commit()
            
            admin = User(
                login='admin', 
                password_hash=generate_password_hash('admin123'), 
                last_name='Админ', 
                first_name='Админ', 
                role_id=admin_role.id
            )
            db.session.add(admin)
            db.session.commit()
    app.run(debug=True)