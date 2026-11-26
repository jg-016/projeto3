from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.tokens import default_token_generator
from django.shortcuts import redirect, render
from django.utils.http import urlsafe_base64_decode
from django.views.decorators.cache import never_cache

from loja.forms.AuthForm import (
    AuthenticatedPasswordChangeForm,
    ChangePasswordForm,
    LoginForm,
    RegisterForm,
)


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
        'link_href': '/register',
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
        'link_href': '/login',
    }

    return render(request, 'auth/auth.html', context, status=200)