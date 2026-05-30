import csv
import io
from flask import Blueprint, render_template, request, Response, redirect, url_for, flash
from flask_login import login_required, current_user
from sqlalchemy import func
from models import db, VisitLog, User

reports_bp = Blueprint('reports', __name__, url_prefix='/reports')

@reports_bp.route('/')
@login_required
def logs():
    # Проверка: только Админ и Пользователь могут видеть журнал
    if current_user.role.name not in ['Администратор', 'Пользователь']:
        flash("У вас недостаточно прав для доступа к данной странице.", "warning")
        return redirect(url_for('index'))

    page = request.args.get('page', 1, type=int)
    query = VisitLog.query.order_by(VisitLog.created_at.desc())
    
    # Обычный пользователь видит только свои записи
    if current_user.role.name == 'Пользователь':
        query = query.filter_by(user_id=current_user.id)
    
    pagination = query.paginate(page=page, per_page=10)
    return render_template('reports/logs.html', pagination=pagination)

@reports_bp.route('/pages')
@login_required
def stats_pages():
    if current_user.role.name != 'Администратор':
        flash("У вас недостаточно прав.", "warning")
        return redirect(url_for('index'))
    
    stats = db.session.query(
        VisitLog.path, func.count(VisitLog.id).label('count')
    ).group_by(VisitLog.path).order_by(db.desc('count')).all()
    return render_template('reports/stats_pages.html', stats=stats)

@reports_bp.route('/users')
@login_required
def stats_users():
    if current_user.role.name != 'Администратор':
        flash("У вас недостаточно прав.", "warning")
        return redirect(url_for('index'))

    # Считаем посещения по пользователям (включая тех, у кого 0 посещений)
    stats = db.session.query(
        User.last_name, User.first_name, User.middle_name, func.count(VisitLog.id).label('count')
    ).outerjoin(VisitLog, User.id == VisitLog.user_id).group_by(User.id).order_by(db.desc('count')).all()
    
    # Добавляем анонимов отдельно
    anon_count = VisitLog.query.filter_by(user_id=None).count()
    
    return render_template('reports/stats_users.html', stats=stats, anon_count=anon_count)

@reports_bp.route('/export/pages')
@login_required
def export_pages_csv():
    if current_user.role.name != 'Администратор': return redirect(url_for('index'))
    
    stats = db.session.query(VisitLog.path, func.count(VisitLog.id)).group_by(VisitLog.path).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['№', 'Страница', 'Количество посещений'])
    for i, row in enumerate(stats, 1):
        writer.writerow([i, row[0], row[1]])
    
    return Response(output.getvalue(), mimetype="text/csv", 
                    headers={"Content-disposition": "attachment; filename=pages_report.csv"})

@reports_bp.route('/export/users')
@login_required
def export_users_csv():
    if current_user.role.name != 'Администратор': return redirect(url_for('index'))
    
    stats = db.session.query(
        User.last_name, User.first_name, User.middle_name, func.count(VisitLog.id)
    ).outerjoin(VisitLog).group_by(User.id).all()
    
    anon_count = VisitLog.query.filter_by(user_id=None).count()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['№', 'Пользователь', 'Количество посещений'])
    for i, row in enumerate(stats, 1):
        fio = f"{row[0]} {row[1]} {row[2] or ''}"
        writer.writerow([i, fio.strip(), row[3]])
    
    # Добавляем анонимных пользователей
    if anon_count > 0:
        writer.writerow([len(stats) + 1, "Неаутентифицированный пользователь", anon_count])
    
    return Response(output.getvalue(), mimetype="text/csv", 
                    headers={"Content-disposition": "attachment; filename=users_report.csv"})