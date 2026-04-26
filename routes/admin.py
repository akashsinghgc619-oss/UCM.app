from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from functools import wraps
from models import Construction, AdminReview, Notification, User
from extensions import db

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated

@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    all_c    = Construction.query.order_by(Construction.registered_at.desc()).all()
    pending  = [c for c in all_c if c.status in ('Pending Review', 'Admin Reviewing', 'AI Flagged')]
    total    = len(all_c)
    approved = sum(1 for c in all_c if c.status == 'Authorized')
    illegal  = sum(1 for c in all_c if c.status == 'Illegal')
    flagged  = sum(1 for c in all_c if c.status == 'AI Flagged')
    return render_template('admin/dashboard.html',
                           constructions=all_c, pending=pending,
                           total=total, approved=approved,
                           illegal=illegal, flagged=flagged)

@admin_bp.route('/review/<int:cid>', methods=['GET', 'POST'])
@login_required
@admin_required
def review(cid):
    construction = Construction.query.get_or_404(cid)

    if request.method == 'POST':
        verdict = request.form['verdict']
        remarks = request.form.get('remarks', '').strip()

        if construction.admin_review:
            review_rec = construction.admin_review
        else:
            review_rec = AdminReview(construction_id=cid)
            db.session.add(review_rec)

        review_rec.verdict    = verdict
        review_rec.remarks    = remarks
        review_rec.admin_id   = current_user.id
        construction.status   = verdict

        # Notify the citizen
        msg = (f'Your construction at "{construction.address}" has been marked as '
               f'{verdict} by the admin.' +
               (f' Remarks: {remarks}' if remarks else ''))
        notif = Notification(user_id=construction.user_id, message=msg)
        db.session.add(notif)
        db.session.commit()

        flash(f'Construction #{cid} marked as {verdict}.', 'success')
        return redirect(url_for('admin.dashboard'))

    return render_template('admin/review.html', construction=construction)


@admin_bp.route('/users')
@login_required
@admin_required
def users():
    all_users = User.query.order_by(User.created_at.desc()).all()
    return render_template('admin/users.html', users=all_users)