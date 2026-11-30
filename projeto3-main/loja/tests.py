import re
import smtplib
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from loja.forms.AuthForm import ChangePasswordForm, RecoveryForm


class AuthenticatedPasswordChangeViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='account-password-user',
            password='old-password',
        )
        self.url = reverse('password_change')

    def test_authenticated_user_can_change_password_and_remains_logged_in(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {
                'old_password': 'old-password',
                'new_password1': 'new-password',
                'new_password2': 'new-password',
            },
            follow=True,
        )

        self.assertRedirects(response, self.url)
        self.assertContains(response, 'Sua senha foi alterada com sucesso.')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('new-password'))
        self.assertTrue(response.context['user'].is_authenticated)

    def test_user_must_be_authenticated(self):
        response = self.client.get(self.url)

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={self.url}',
        )

    @override_settings(
        ALLOWED_HOSTS=['shop-8000.app.github.dev'],
        CSRF_TRUSTED_ORIGINS=['https://shop-8000.app.github.dev'],
    )
    def test_password_change_form_token_passes_csrf_checks_for_forwarded_host(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.get(
            self.url,
            secure=True,
            HTTP_HOST='shop-8000.app.github.dev',
        )
        self.assertEqual(response.status_code, 200)

        match = re.search(
            rb'name="csrfmiddlewaretoken" value="([^"]+)"',
            response.content,
        )
        self.assertIsNotNone(match)
        response = client.post(
            self.url,
            {
                'csrfmiddlewaretoken': match.group(1).decode(),
                'old_password': 'old-password',
                'new_password1': 'new-password',
                'new_password2': 'new-password',
            },
            secure=True,
            HTTP_HOST='shop-8000.app.github.dev',
            HTTP_ORIGIN='https://shop-8000.app.github.dev',
        )

        self.assertEqual(response.status_code, 302)


class ChangePasswordFormTests(TestCase):
    def test_passwords_must_match(self):
        form = ChangePasswordForm(data={
            'new_password': 'new-password',
            'confirm_password': 'different-password',
        })

        self.assertFalse(form.is_valid())
        self.assertIn('confirm_password', form.errors)


class RecoveryFormTests(TestCase):
    def test_requires_a_valid_email_address(self):
        form = RecoveryForm(data={'email': 'not-an-email'})

        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    DEFAULT_FROM_EMAIL='no-reply@example.com',
    CACHES={
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'password-recovery-tests',
        },
    },
)
class RecoveryViewTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user(
            username='recovery-user',
            email='user@example.com',
            password='old-password',
        )
        self.url = reverse('recovery')

    def test_login_page_links_to_recovery(self):
        response = self.client.get(reverse('login'))

        self.assertContains(response, reverse('recovery'))
        self.assertContains(response, 'Esqueci minha senha')

    def test_recovery_request_sends_email_with_reset_link(self):
        response = self.client.post(
            self.url,
            {'email': 'USER@example.com'},
            follow=True,
        )

        self.assertRedirects(response, self.url)
        self.assertContains(response, 'Se houver uma conta associada')
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ['user@example.com'])
        self.assertEqual(message.from_email, 'no-reply@example.com')
        self.assertEqual(len(message.alternatives), 1)
        html_message = message.alternatives[0][0]
        match = re.search(
            r'href="([^"]+/change-password/([^/]+)/([^/]+)/)"',
            html_message,
        )
        self.assertIsNotNone(match)
        self.assertTrue(
            default_token_generator.check_token(
                self.user,
                match.group(3),
            )
        )
        self.assertEqual(
            urlsafe_base64_encode(force_bytes(self.user.pk)),
            match.group(2),
        )

    @override_settings(PASSWORD_RESET_BASE_URL='https://loja.example.com/')
    def test_recovery_email_uses_configured_public_base_url(self):
        self.client.post(self.url, {'email': self.user.email})

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(
            'https://loja.example.com/change-password/',
            mail.outbox[0].body,
        )

    def test_unknown_email_gets_same_response_without_sending_email(self):
        response = self.client.post(
            self.url,
            {'email': 'unknown@example.com'},
            follow=True,
        )

        self.assertRedirects(response, self.url)
        self.assertContains(response, 'Se houver uma conta associada')
        self.assertEqual(len(mail.outbox), 0)

    def test_smtp_failure_is_logged_without_account_enumeration(self):
        with patch(
            'loja.views.AuthView.send_recovery_email',
            side_effect=smtplib.SMTPException('SMTP unavailable'),
        ):
            with self.assertLogs('loja.views.AuthView', level='ERROR'):
                response = self.client.post(
                    self.url,
                    {'email': self.user.email},
                    follow=True,
                )

        self.assertContains(response, 'Se houver uma conta associada')

    def test_recovery_requests_are_rate_limited_by_source_ip(self):
        for _ in range(5):
            response = self.client.post(
                self.url,
                {'email': self.user.email},
            )
            self.assertEqual(response.status_code, 302)

        response = self.client.post(
            self.url,
            {'email': self.user.email},
        )

        self.assertEqual(response.status_code, 429)
        self.assertContains(response, 'Muitas solicitações', status_code=429)
        self.assertEqual(len(mail.outbox), 5)


class ChangePasswordViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='password-reset-user',
            password='old-password',
            email='user@example.com',
        )
        self.uidb64 = urlsafe_base64_encode(force_bytes(self.user.pk))
        self.token = default_token_generator.make_token(self.user)
        self.url = reverse(
            'change_password',
            kwargs={'uidb64': self.uidb64, 'token': self.token},
        )

    def test_valid_token_changes_password_and_cannot_be_reused(self):
        response = self.client.post(
            self.url,
            {
                'new_password': 'new-password',
                'confirm_password': 'new-password',
            },
            follow=True,
        )

        self.assertRedirects(response, reverse('login'))
        self.assertContains(response, 'Sua senha foi alterada.')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('new-password'))
        self.assertFalse(self.client.login(
            username='password-reset-user',
            password='old-password',
        ))
        self.assertTrue(self.client.login(
            username='password-reset-user',
            password='new-password',
        ))

        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'inválido ou expirou.', status_code=400)

    def test_invalid_token_is_rejected(self):
        response = self.client.get(
            reverse(
                'change_password',
                kwargs={'uidb64': self.uidb64, 'token': 'invalid-token'},
            )
        )

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'inválido ou expirou.', status_code=400)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password('old-password'))

    @override_settings(PASSWORD_RESET_TIMEOUT=-1)
    def test_expired_token_is_rejected(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'inválido ou expirou.', status_code=400)
