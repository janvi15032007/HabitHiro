import smtplib
from email.utils import parseaddr
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from flask import current_app, render_template


def _execute_send(msg_dict, config):
    """Connects to SMTP and delivers the email message."""
    server_host = config.get('MAIL_SERVER', 'smtp.gmail.com')
    server_port = int(config.get('MAIL_PORT', 587))
    use_tls = config.get('MAIL_USE_TLS', True)
    use_ssl = config.get('MAIL_USE_SSL', False)
    username = (config.get('MAIL_USERNAME') or '').strip()
    raw_password = (config.get('MAIL_PASSWORD') or '').strip()
    # Strip spaces that users often copy from Google App Password displays
    password = raw_password.replace(' ', '')

    # For Gmail, sender display header should match username
    if 'gmail.com' in server_host.lower() and username:
        display_sender = f"HabitHero <{username}>"
        envelope_from = username
    else:
        raw_sender = config.get('MAIL_DEFAULT_SENDER') or username
        display_sender = raw_sender
        _, envelope_from = parseaddr(raw_sender)
        if not envelope_from:
            envelope_from = username

    # Build MIME message
    msg = MIMEMultipart('alternative')
    msg['Subject'] = msg_dict['subject']
    msg['From'] = display_sender
    msg['To'] = msg_dict['recipient']

    # Attach plain text and HTML versions
    part_text = MIMEText(msg_dict['text_body'], 'plain', 'utf-8')
    part_html = MIMEText(msg_dict['html_body'], 'html', 'utf-8')
    msg.attach(part_text)
    msg.attach(part_html)

    # Establish SMTP connection
    if use_ssl:
        server = smtplib.SMTP_SSL(server_host, server_port, timeout=15)
    else:
        server = smtplib.SMTP(server_host, server_port, timeout=15)

    try:
        server.ehlo()
        if use_tls and not use_ssl:
            server.starttls()
            server.ehlo()

        if username and password:
            server.login(username, password)

        server.sendmail(envelope_from, [msg_dict['recipient']], msg.as_string())
    finally:
        try:
            server.quit()
        except Exception:
            pass


def send_email(subject, recipient, text_body, html_body, sync=True):
    """
    Sends an email with both plain text and HTML alternatives.
    Returns (success: bool, message: str)
    """
    app = current_app._get_current_object()
    config = app.config

    username = (config.get('MAIL_USERNAME') or '').strip()
    password = (config.get('MAIL_PASSWORD') or '').strip()

    if not username or not password:
        return False, "SMTP credentials not configured. Please set MAIL_USERNAME and MAIL_PASSWORD in your .env file."

    msg_dict = {
        'subject': subject,
        'recipient': recipient,
        'text_body': text_body,
        'html_body': html_body
    }

    try:
        _execute_send(msg_dict, config)
        return True, f"Email delivered successfully to {recipient}."
    except smtplib.SMTPAuthenticationError as auth_err:
        err = (
            f"Gmail SMTP Authentication Failed ({auth_err.smtp_code} {auth_err.smtp_error.decode() if isinstance(auth_err.smtp_error, bytes) else auth_err.smtp_error}). "
            f"Make sure 2-Step Verification is active on '{username}' and a valid 16-character Google App Password is used."
        )
        app.logger.error(f"[Email Error]: {err}")
        return False, err
    except smtplib.SMTPServerDisconnected as disc_err:
        err = f"SMTP Connection disconnected by server: {disc_err}. Check your network, port 587/465, or Google App Password."
        app.logger.error(f"[Email Error]: {err}")
        return False, err
    except Exception as e:
        err = f"Failed to deliver email: {e}"
        app.logger.error(f"[Email Error]: {err}")
        return False, err


def send_password_reset_email(user, reset_url, sync=True):
    """
    Renders password reset templates and dispatches the email to user.email.
    """
    subject = "[HabitHero] Reset Your Password"
    text_body = render_template('emails/reset_password.txt', user=user, reset_url=reset_url)
    html_body = render_template('emails/reset_password.html', user=user, reset_url=reset_url)

    return send_email(
        subject=subject,
        recipient=user.email,
        text_body=text_body,
        html_body=html_body,
        sync=sync
    )
