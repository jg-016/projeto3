## Abertura

- Recuperação de senha por e-mail.

- O fluxo começa na validação do endereço.

- Continua com a criação de um link temporário.

- Termina na validação do link e no salvamento da nova senha.

- Código separado entre formulários, views, rotas e serviço de e-mail.

- Arquivos: loja/forms/AuthForm.py · loja/views/AuthView.py · loja/urls/AuthUrls.py · loja/services.py · projeto3/settings.py


## Formulário que recebe o e-mail

## loja/forms/AuthForm.py

```
class RecoveryForm(forms.Form):
email = forms.EmailField(
label='E-mail',
required=True,
widget=forms.EmailInput(attrs={
'class': 'form-control',
'autocomplete': 'email',
}),
)
```

- class RecoveryForm(forms.Form): herda de forms.Form para validar no servidor.

- email = forms.EmailField(...): campo do formulário, declarado como atributo da classe.

- label='E-mail' e required=True: argumentos nomeados do construtor do campo.

- widget=forms.EmailInput(attrs={...}): argumento nomeado que define o elemento HTML.

- attrs={'class': 'form-control', 'autocomplete': 'email'}: dicionário de atributos do input.

- O formulário valida o formato, mas não decide se existe uma conta com aquele endereço.


## Rota que conecta a URL à view

## loja/urls/AuthUrls.py

```
path('recovery', recovery_view, name='recovery') path(
'change-password/<uidb64>/<token>/',
change_password,
name='change_password',
)
```

- path(...): função que registra uma rota; recebe o caminho e a view.

- 'recovery' e recovery_view: argumentos posicionais (caminho, função).

- name='recovery': argumento nomeado que permite gerar a URL com reverse().

- 'change-password/<uidb64>/<token>/': <uidb64> e <token> são variáveis capturadas da URL.

- change_password: view que recebe os dois parâmetros capturados.

- Existe também 'change-password/' ligada a password_change_view, para quem está autenticado.


## View que recebe o pedido

## loja/views/AuthView.py

@require_http_methods(['GET', 'POST']) def recovery_view(request): form = RecoveryForm(request.POST or None) status = 200

source_ip = request.META.get('REMOTE_ADDR', 'unknown') bucket = int(time.time() // RECOVERY_WINDOW_SECONDS) ip_digest = hashlib.sha256(source_ip.encode('utf-8')).hexdigest() cache_key = f'password-recovery:{ip_digest}:{bucket}'

```
email = form.cleaned_data['email'] user = User.objects.filter( email__iexact=email, is_active=True,
).first()
```

- @require_http_methods(['GET', 'POST']): decorator que restringe os verbos HTTP.

- def recovery_view(request): função view; request é o argumento da requisição.

- request.POST or None: lê os dados enviados; None no GET, para exibir o formulário.

- request.META.get('REMOTE_ADDR', 'unknown'): método get com valor padrão se a chave não existir.

- int(time.time() // RECOVERY_WINDOW_SECONDS): divisão inteira para obter a janela de tempo.

- hashlib.sha256(source_ip.encode('utf-8')).hexdigest(): encoda a string e gera o resumo.

- f'password-recovery:{ip_digest}:{bucket}': string interpolada com as duas variáveis.

- form.cleaned_data['email']: acesso por índice ao dicionário de dados validados.

- User.objects.filter(email__iexact=email, is_active=True).first(): consulta com argumentos nomeados.


## Resposta genérica

## loja/views/AuthView.py

```
messages.success(
request,
'Se houver uma conta associada a esse e-mail, enviaremos
'
'instrucoes para redefinir sua senha.',
)
return redirect('recovery')
```

- messages.success(request, '...'): chamada com dois argumentos posicionais.

- Strings adjacentes entre aspas: Python as junta em uma única string.

- return redirect('recovery'): retorna a resposta de redirecionamento.

- 'recovery': argumento nomeado da rota, resolvido pelo reverse interno.

- A mesma confirmação é exibida quer a conta exista, quer não.

- Falhas no envio são registradas no log do servidor, sem expor detalhes na tela.


## Serviço que prepara o link

## loja/services.py

uid = urlsafe_base64_encode(force_bytes(user.pk)) token = default_token_generator.make_token(user)

```
reset_path = reverse(
'change_password',
kwargs={'uidb64': uid, 'token': token},
)
```

- user.pk: acesso ao atributo pk (identificador) do objeto usuário.

- force_bytes(user.pk): converte o identificador para bytes antes de codificar.

- urlsafe_base64_encode(...): função que gera uma representação segura para URL.

- default_token_generator.make_token(user): método chamado com um argumento posicional.

- reverse('change_password', kwargs={...}): encontra a rota pelo nome.

- kwargs={'uidb64': uid, 'token': token}: dicionário de argumentos nomeados da rota.

- A codificação do identificador não é senha nem token secreto.


## Montagem e envio do e-mail

## loja/services.py

```
reset_base_url = settings.PASSWORD_RESET_BASE_URL reset_url = (
f'{reset_base_url.rstrip("/")}{reset_path}'
if reset_base_url
else request.build_absolute_uri(reset_path)
)
```

context = {'user': user, 'reset_url': reset_url} text_message = render_to_string('email/recovery.txt', context) html_message = render_to_string('email/recovery.html', context)

message = EmailMultiAlternatives(

subject='Redefinição de senha',

body=text_message,

from_email=settings.DEFAULT_FROM_EMAIL,

to=[user.email],

)

message.attach_alternative(html_message, 'text/html') sent_count = message.send(fail_silently=False)

- settings.PASSWORD_RESET_BASE_URL: acesso a atributo do módulo settings.

- f-string com rstrip(): remove a barra final antes de juntar o caminho.

- X if reset_base_url else Y: expressão condicional em uma linha.

- request.build_absolute_uri(reset_path): monta o endereço a partir da requisição atual.

- context = {'user': user, 'reset_url': reset_url}: dicionário passado ao template.

- render_to_string('email/recovery.txt', context): dois argumentos posicionais.

- EmailMultiAlternatives(subject=..., body=..., from_email=..., to=[...]): argumentos nomeados.

- message.attach_alternative(html_message, 'text/html'): adiciona a versão HTML.

- message.send(fail_silently=False): argumento nomeado; erros não são ocultados.

- Templates: loja/templates/email/recovery.txt e recovery.html.


## Validação do link recebido

## loja/views/AuthView.py

```
user = _get_user_from_uid(uidb64)
valid_token = (
user is not None
and user.is_active
and default_token_generator.check_token(user, token)
)
```

- _get_user_from_uid(uidb64): função auxiliar; o _ inicial indica uso interno.

- user is not None: compara a identidade, não a igualdade.

- user.is_active: acesso ao atributo que indica se a conta está ativa.

- default_token_generator.check_token(user, token): dois argumentos posicionais.

- and entre as condições: todas precisam ser verdadeiras.

- Expressão entre parênteses: quebra visual da condição composta.

- Link inválido ou expirado retorna HTTP 400.

- O prazo padrão vem de PASSWORD_RESET_TIMEOUT em projeto3/settings.py: uma hora.


## Validação e salvamento da nova senha

## loja/forms/AuthForm.py

```
new_password = forms.CharField(
label='Nova senha',
widget=forms.PasswordInput(attrs={'class': 'form-control'}),
required=True,
)
confirm_password = forms.CharField(
label='Confirme a nova senha',
widget=forms.PasswordInput(attrs={'class': 'form-control'}), required=True,
)
```

if new_password and confirm_password and new_password != confirm_password:

self.add_error('confirm_password', 'As senhas não coincidem.')

user.set_password(form.cleaned_data['new_password']) user.save(update_fields=['password'])

- forms.CharField(label=..., widget=..., required=True): argumentos nomeados do campo.

- forms.PasswordInput(attrs={'class': 'form-control'}): input que esconde os caracteres.

- if ... and ... and ...: três condições unidas por and.

- new_password != confirm_password: operador de desigualdade entre as duas senhas.

- self.add_error('confirm_password', '...'): método do formulário com dois argumentos.

- user.set_password(form.cleaned_data['new_password']) : aplica o hash do Django.

- user.save(update_fields=['password']): lista com o único campo alterado.

- AUTH_PASSWORD_VALIDATORS está vazio em projeto3/settings.py: sem regras de complexidade.


## Troca autenticada, configuração e testes

## loja/views/AuthView.py · projeto3/settings.py · loja/tests.py

@never_cache @login_required def password_change_view(request):

...

```
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD =
os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get(
'DEFAULT_FROM_EMAIL',
EMAIL_HOST_USER or 'webmaster@localhost',
)
python manage.py test
```

- @never_cache e @login_required: decorators aplicados em sequência à mesma função.

- def password_change_view(request): view para quem já está conectado.

- os.environ.get('EMAIL_HOST', ''): lê variável de ambiente com valor padrão vazio.

- EMAIL_HOST_USER or 'webmaster@localhost': expressão or com valor de reserva.

- update_session_auth_hash() mantém a sessão ativa após a troca.

- Sem EMAIL_HOST em desenvolvimento, o backend de console imprime no terminal.

- python manage.py test: comando para executar os testes.
