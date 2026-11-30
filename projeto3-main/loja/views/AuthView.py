import hashlib
import logging
import smtplib
import time

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.core.cache import cache
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from loja.forms.AuthForm import (
    AuthenticatedPasswordChangeForm,
    ChangePasswordForm,
    LoginForm,
    RecoveryForm,
    RegisterForm,
)
from loja.services import send_recovery_email


logger = logging.getLogger(__name__)
RECOVERY_LIMIT = 5
RECOVERY_WINDOW_SECONDS = 15 * 60


def _get_user_from_uid(uidb64):
    try:
        user_id = urlsafe_base64_decode(uidb64).decode()
        return User.objects.get(pk=user_id)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist, UnicodeDecodeError):
        return None


@never_cache
def change_password(request, uidb64, token):
    user = _get_user_from_uid(uidb64)
    valid_token = (
        user is not None
        and user.is_active
        and default_token_generator.check_token(user, token)
    )

    if not valid_token:
        messages.error(request, 'O link de redefinição é inválido ou expirou.')
        return render(
            request,
            'auth/change_password.html',
            {'title': 'Alterar senha', 'form': None, 'link_valid': False},
            status=400,
        )

    if request.method == 'POST':
        form = ChangePasswordForm(request.POST, user=user)
        if form.is_valid():
            user.set_password(form.cleaned_data['new_password'])
            user.save(update_fields=['password'])
            messages.success(request, 'Sua senha foi alterada. Você já pode entrar.')
            return redirect('login')
    else:
        form = ChangePasswordForm(user=user)

    return render(
        request,
        'auth/change_password.html',
        {'title': 'Alterar senha', 'form': form, 'link_valid': True},
    )


@never_cache
@login_required
def password_change_view(request):
    if request.method == 'POST':
        form = AuthenticatedPasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Sua senha foi alterada com sucesso.')
            return redirect('password_change')
    else:
        form = AuthenticatedPasswordChangeForm(request.user)

    return render(
        request,
        'auth/password_change.html',
        {'title': 'Alterar senha', 'form': form},
    )


@require_http_methods(['GET', 'POST'])
def recovery_view(request):
    form = RecoveryForm(request.POST or None)
    status = 200
    if request.method == 'POST':
        source_ip = request.META.get('REMOTE_ADDR', 'unknown')
        bucket = int(time.time() // RECOVERY_WINDOW_SECONDS)
        ip_digest = hashlib.sha256(source_ip.encode('utf-8')).hexdigest()
        cache_key = f'password-recovery:{ip_digest}:{bucket}'
        if cache.add(
            cache_key,
            1,
            timeout=RECOVERY_WINDOW_SECONDS,
        ):
            attempts = 1
        else:
            try:
                attempts = cache.incr(cache_key)
            except ValueError:
                cache.add(
                    cache_key,
                    1,
                    timeout=RECOVERY_WINDOW_SECONDS,
                )
                attempts = 1

        if attempts > RECOVERY_LIMIT:
            messages.error(
                request,
                'Muitas solicitações. Aguarde alguns minutos e tente novamente.',
            )
            status = 429
        elif form.is_valid():
            email = form.cleaned_data['email']
            user = User.objects.filter(
                email__iexact=email,
                is_active=True,
            ).first()
            if user is not None:
                try:
                    send_recovery_email(user, request)
                except (OSError, smtplib.SMTPException):
                    logger.exception(
                        'Falha ao enviar e-mail de redefinição de senha.'
                    )

            messages.success(
                request,
                'Se houver uma conta associada a esse e-mail, enviaremos '
                'instruções para redefinir sua senha.',
            )
            return redirect('recovery')

    return render(
        request,
        'auth/auth.html',
        {
            'title': 'Recuperar senha',
            'button_text': 'Enviar instruções',
            'form': form,
            'link_text': 'Voltar para o login',
            'link_href': reverse('login'),
        },
        status=status,
    )


def login_view(request):
    login_form = LoginForm()
    message = None

    if request.user.is_authenticated:
        return redirect('/')

    if request.method == 'POST':
        login_form = LoginForm(request.POST)

        if login_form.is_valid():
            user = authenticate(
                username=login_form.cleaned_data['username'],
                password=login_form.cleaned_data['password'],
            )

            if user is not None:
                login(request, user)
                next_url = request.GET.get('next')
                if next_url:
                    return redirect(next_url)
                return redirect('/')

            message = {
                'type': 'danger',
                'text': 'Dados de usuário incorretos'
            }

    context = {
        'form': login_form,
        'message': message,
        'title': 'Login',
        'button_text': 'Entrar',
        'link_text': 'Registrar',
        'link_href': reverse('register'),
        'recovery_url': reverse('recovery'),
    }

    return render(request, 'auth/auth.html', context, status=200)


def logout_view(request):
    logout(request)
    return redirect('/login')


def register_view(request):
    register_form = RegisterForm()
    message = None

    if request.user.is_authenticated:
        return redirect('/')

    if request.method == 'POST':
        register_form = RegisterForm(request.POST)

        if register_form.is_valid():
            username = register_form.cleaned_data['username']
            email = register_form.cleaned_data['email']
            password = register_form.cleaned_data['password']

            if User.objects.filter(username=username).first() is not None:
                message = {
                    'type': 'danger',
                    'text': 'Já existe um usuário com este username!'
                }
            elif User.objects.filter(email=email).first() is not None:
                message = {
                    'type': 'danger',
                    'text': 'Já existe um usuário com este e-mail!'
                }
            else:
                user = User.objects.create_user(username, email, password)
                message = {
                    'type': 'success' if user is not None else 'danger',
                    'text': (
                        'Conta criada com sucesso!'
                        if user is not None
                        else 'Um erro ocorreu ao tentar criar o usuário.'
                    )
                }

    context = {
        'form': register_form,
        'message': message,
        'title': 'Registrar',
        'button_text': 'Registrar',
        'link_text': 'Login',
        'link_href': reverse('login'),
    }

    return render(request, 'auth/auth.html', context, status=200)