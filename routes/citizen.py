from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app
from flask_login import login_required, current_user
from models import Construction, SurveillanceImage, Document, AIReport, Notification
from extensions import db
from services.ai_service import analyse_construction
import os

citizen = Blueprint('citizen', __name__)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']

@citizen.route('/dashboard')
@login_required
def dashboard():
    constructions = Construction.query.filter_by(user_id=current_user.id)\
                                      .order_by(Construction.registered_at.desc()).all()
    notifications = Notification.query.filter_by(user_id=current_user.id, is_read=False)\
                                      .order_by(Notification.created_at.desc()).limit(5).all()
    return render_template('dashboard.html',
                           constructions=constructions,
                           notifications=notifications)


@citizen.route('/submit', methods=['GET', 'POST'])
@login_required
def submit_construction():
    if request.method == 'POST':
        c = Construction(
            user_id     = current_user.id,
            address     = request.form['address'].strip(),
            type        = request.form['type'],
            area_sqft   = float(request.form['area']),
            description = request.form.get('description', '').strip()
        )
        db.session.add(c)
        db.session.flush()  # get c.id before commit

        # Save any uploaded documents
        for doc_type in ['permit', 'plan', 'ownership']:
            f = request.files.get(doc_type)
            if f and f.filename:
                fname = f'doc_{c.id}_{doc_type}_{f.filename}'
                fpath = os.path.join(current_app.config['UPLOAD_FOLDER'], fname)
                f.save(fpath)
                doc = Document(construction_id=c.id, doc_type=doc_type,
                               filename=fname, filepath=fpath)
                db.session.add(doc)

        db.session.commit()
        flash('Construction registered! Pending admin review.', 'success')
        return redirect(url_for('citizen.dashboard'))
    return render_template('submit_construction.html')


@citizen.route('/upload/<int:cid>', methods=['GET', 'POST'])
@login_required
def upload_surveillance(cid):
    construction = Construction.query.filter_by(id=cid, user_id=current_user.id).first_or_404()

    if request.method == 'POST':
        file = request.files.get('image')
        if not file or not allowed_file(file.filename):
            flash('Please upload a valid image (JPG or PNG).', 'danger')
            return redirect(url_for('citizen.upload_surveillance', cid=cid))

        fname = f'surv_{cid}_{len(construction.surveillance_images)+1}_{file.filename}'
        fpath = os.path.join(current_app.config['UPLOAD_FOLDER'], fname)
        file.save(fpath)

        img_record = SurveillanceImage(construction_id=cid, filename=fname, filepath=fpath)
        db.session.add(img_record)
        img_record.ai_analysed = True
        construction.status = 'Under AI Analysis'
        db.session.flush()

        # Run AI analysis
        result = analyse_construction(construction, current_app.config['UPLOAD_FOLDER'])

        # Update or create AI report
        if construction.ai_report:
            report = construction.ai_report
        else:
            report = AIReport(construction_id=cid)
            db.session.add(report)

        report.flag_status = result['flag_status']
        report.details     = result['details']
        report.confidence  = result['confidence']

        # Update construction status based on AI result
        if result['flag_status'] == 'Likely Unauthorized':
            construction.status = 'AI Flagged'
        elif result['flag_status'] == 'Potential Deviation':
            construction.status = 'Admin Reviewing'
        else:
            construction.status = 'Pending Review'

        db.session.commit()
        flash(f'Image uploaded. AI analysis: {result["flag_status"]}', 'success')

    return render_template('upload_surveillance.html', construction=construction)


@citizen.route('/notifications/read/<int:nid>')
@login_required
def mark_notification_read(nid):
    n = Notification.query.filter_by(id=nid, user_id=current_user.id).first_or_404()
    n.is_read = True
    db.session.commit()
    return redirect(url_for('citizen.dashboard'))