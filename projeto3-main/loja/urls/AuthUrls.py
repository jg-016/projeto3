from django.urls import path

from loja.views.AuthView import (
    change_password,
    login_view,
    password_change_view,
    recovery_view,
    register_view,
    logout_view,
)

urlpatterns = [
    path('login', login_view, name='login'),
    path('register', register_view, name='register'),
    path('logout', logout_view, name='logout'),
    path('recovery', recovery_view, name='recovery'),
    path('change-password/', password_change_view, name='password_change'),
    path(
        'change-password/<uidb64>/<token>/',
        change_password,
        name='change_password',
    ),
]