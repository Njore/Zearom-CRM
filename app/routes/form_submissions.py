# ============================================================================
# app/routes/form_submissions.py
# ============================================================================

from flask import Blueprint, request, jsonify, render_template, flash, redirect, url_for
from flask_login import login_required, current_user
from datetime import datetime, timezone
from app import db
from app.models import FormSubmission, Organization, Contact, Lead, Product

# API Blueprint (no login required)
api_bp = Blueprint('api', __name__, url_prefix='/api')

# Web UI Blueprint (login required)
form_submissions_bp = Blueprint('form_submissions', __name__, url_prefix='/form-submissions')


# ============================================================================
# API ROUTES (for external form submission)
# ============================================================================

@api_bp.route('/submit', methods=['POST'])
def submit_form():
    data = request.get_json()

    # Validate required fields
    if not data.get('full_name') or not data.get('email') or not data.get('interest_type'):
        return jsonify({'error': 'full_name, email, and interest_type are required'}), 400

    # Validate interest_type value
    if data['interest_type'] not in FormSubmission.INTEREST_TYPES:
        return jsonify({'error': f"interest_type must be one of {FormSubmission.INTEREST_TYPES}"}), 400

    submission = FormSubmission(
        full_name=data['full_name'],
        email=data['email'],
        company=data.get('company'),
        phone=data.get('phone'),
        interest_type=data['interest_type'],
        message=data.get('message'),
        status='Pending'
    )

    db.session.add(submission)
    db.session.commit()

    return jsonify({
        'message': 'Form submitted successfully',
        'id': submission.id
    }), 201


@api_bp.route('/submissions', methods=['GET'])
def api_list_submissions():
    submissions = FormSubmission.query.order_by(FormSubmission.created_at.desc()).all()
    return jsonify([{
        'id': s.id,
        'full_name': s.full_name,
        'email': s.email,
        'company': s.company,
        'phone': s.phone,
        'interest_type': s.interest_type,
        'message': s.message,
        'status': s.status,
        'created_at': s.created_at.isoformat()
    } for s in submissions]), 200


# ============================================================================
# WEB UI ROUTES (for CRM internal use)
# ============================================================================

@form_submissions_bp.route('/')
@login_required
def list_submissions():
    submissions = FormSubmission.query.order_by(FormSubmission.created_at.desc()).all()
    return render_template('form_submissions/list.html', submissions=submissions)


@form_submissions_bp.route('/<int:id>')
@login_required
def view_submission(id):
    submission = FormSubmission.query.get_or_404(id)
    return render_template('form_submissions/view.html', submission=submission)


@form_submissions_bp.route('/<int:id>/convert', methods=['POST'])
@login_required
def convert_to_lead(id):
    submission = FormSubmission.query.get_or_404(id)

    if submission.status == 'Converted':
        flash('This submission has already been converted!', 'warning')
        return redirect(url_for('form_submissions.view_submission', id=id))

    # Create or find organization
    org = Organization.query.filter_by(name=submission.company).first() if submission.company else None
    if not org and submission.company:
        org = Organization(
            name=submission.company,
            created_by_user_id=current_user.id
        )
        db.session.add(org)
        db.session.flush()

    # If no company provided, create a placeholder
    if not org:
        org = Organization(
            name=f"{submission.full_name}'s Organization",
            created_by_user_id=current_user.id
        )
        db.session.add(org)
        db.session.flush()

    # Create contact
    contact = Contact(
        organization_id=org.id,
        name=submission.full_name,
        email=submission.email,
        phone=submission.phone,
        created_by_user_id=current_user.id
    )
    db.session.add(contact)

    # Find or create product based on interest_type
    product = Product.query.filter_by(name=submission.interest_type).first()
    if not product:
        product = Product(
            name=submission.interest_type,
            active=True,
            created_by_user_id=current_user.id
        )
        db.session.add(product)
        db.session.flush()

    # Create lead
    lead = Lead(
        organization_id=org.id,
        product_id=product.id,
        owner_user_id=current_user.id,
        created_by_user_id=current_user.id,
        stage='New',
        temperature='Warm',
        source='Inbound',
        first_contact_date=datetime.now(timezone.utc).date(),
        notes=f"Converted from web form submission.\n\nOriginal message: {submission.message}"
    )
    db.session.add(lead)
    db.session.flush()

    # Update submission
    submission.status = 'Converted'
    submission.lead_id = lead.id

    db.session.commit()

    flash(f'Successfully converted to Lead #{lead.id}!', 'success')
    return redirect(url_for('leads.view_lead', id=lead.id))


@form_submissions_bp.route('/<int:id>/reject', methods=['POST'])
@login_required
def reject_submission(id):
    submission = FormSubmission.query.get_or_404(id)
    submission.status = 'Rejected'
    db.session.commit()
    flash('Submission rejected.', 'info')
    return redirect(url_for('form_submissions.list_submissions'))