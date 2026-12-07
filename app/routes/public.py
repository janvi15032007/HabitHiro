from flask import Blueprint, render_template, redirect, url_for, flash, request
from app import db
from app.models.system import ContactMessage
from app.forms import ContactForm

public_bp = Blueprint('public', __name__)


@public_bp.route('/')
def index():
    return render_template('public/index.html')


@public_bp.route('/about')
def about():
    return render_template('public/about.html')


@public_bp.route('/features')
def features():
    return render_template('public/features.html')


@public_bp.route('/contact', methods=['GET', 'POST'])
def contact():
    form = ContactForm()
    if form.validate_on_submit():
        msg = ContactMessage(
            name=form.name.data,
            email=form.email.data,
            subject=form.subject.data,
            message=form.message.data
        )
        db.session.add(msg)
        db.session.commit()
        flash('Your message has been sent! We will get back to you soon.', 'success')
        return redirect(url_for('public.contact'))
    return render_template('public/contact.html', form=form)


@public_bp.route('/faq')
def faq():
    return render_template('public/faq.html')


@public_bp.route('/privacy')
def privacy():
    return render_template('public/privacy.html')


@public_bp.route('/terms')
def terms():
    return render_template('public/terms.html')
