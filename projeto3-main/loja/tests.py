import re

from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from loja.forms.AuthForm import ChangePasswordForm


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

    @override_settings(ALLOWED_HOSTS=['localhost'])
    def test_password_change_form_token_passes_csrf_checks(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.get(
            self.url,
            secure=True,
            HTTP_HOST='localhost:8000',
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
            HTTP_HOST='localhost:8000',
            HTTP_ORIGIN='https://localhost:8000',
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
