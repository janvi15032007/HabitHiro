from unittest.mock import patch, MagicMock
from app import db
from app.models import User
from app.utils.email import send_email, send_password_reset_email


def test_email_without_credentials(app):
    """Verify that send_email returns an informative error when credentials are not configured."""
    with app.app_context():
        app.config['MAIL_USERNAME'] = None
        app.config['MAIL_PASSWORD'] = None

        sent, msg = send_email(
            subject='Test',
            recipient='test@example.com',
            text_body='Hello',
            html_body='<p>Hello</p>',
            sync=True
        )
        assert sent is False
        assert 'not configured' in msg.lower()


def test_send_password_reset_email_rendering(app):
    """Verify email templates render user and reset_url correctly."""
    with app.app_context():
        user = User(username='email_tester', email='tester@example.com')
        user.set_password('pass123')
        db.session.add(user)
        db.session.commit()

        reset_url = "http://127.0.0.1:5000/auth/reset-password/sample-test-token"

        with patch('app.utils.email._execute_send') as mock_send:
            app.config['MAIL_USERNAME'] = 'mytest@gmail.com'
            app.config['MAIL_PASSWORD'] = 'secret-app-password'

            sent, msg = send_password_reset_email(user, reset_url, sync=True)
            assert sent is True
            assert mock_send.called

            # Check that the call passed our reset_url
            args, _ = mock_send.call_args
            msg_dict = args[0]
            assert 'sample-test-token' in msg_dict['text_body']
            assert 'sample-test-token' in msg_dict['html_body']
            assert 'email_tester' in msg_dict['text_body']
            assert msg_dict['recipient'] == 'tester@example.com'


def test_forgot_password_route_integration(client, app):
    """Verify forgot-password route triggers email sending logic."""
    with app.app_context():
        user = User(username='fp_tester', email='fp@example.com')
        user.set_password('pass123')
        db.session.add(user)
        db.session.commit()

        with patch('app.routes.auth.send_password_reset_email') as mock_send_email:
            mock_send_email.return_value = (True, "Email queued for delivery.")

            res = client.post('/auth/forgot-password', data={'email': 'fp@example.com'}, follow_redirects=True)
            assert res.status_code == 200
            assert mock_send_email.called
            html = res.data.decode('utf-8')
            assert 'sent to fp@example.com' in html
