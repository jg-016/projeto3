from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


def send_recovery_email(user, request):
    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    reset_path = reverse(
        'change_password',
        kwargs={'uidb64': uid, 'token': token},
    )
    reset_base_url = settings.PASSWORD_RESET_BASE_URL
    reset_url = (
        f'{reset_base_url.rstrip("/")}{reset_path}'
        if reset_base_url
        else request.build_absolute_uri(reset_path)
    )
    context = {'user': user, 'reset_url': reset_url}
    subject = 'Redefinição de senha'
    text_message = render_to_string('email/recovery.txt', context)
    html_message = render_to_string('email/recovery.html', context)
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[user.email],
    )
    message.attach_alternative(html_message, 'text/html')
    sent_count = message.send(fail_silently=False)
    if sent_count != 1:
        raise RuntimeError('O e-mail de redefinição não foi enviado.')
    return sent_count
