# Roteiro para apresentar o codigo de recuperacao de senha

Este roteiro acompanha a apresentacao da implementacao, explicando os trechos
principais do codigo e o papel de cada arquivo. Os exemplos sao excertos do
projeto; a implementacao completa continua nos arquivos indicados.

## Abertura

**Fala sugerida**

“Vou mostrar como funciona a recuperacao de senha por e-mail. O fluxo comeca
com a validacao do endereco, continua com a criacao de um link temporario e
termina com a validacao desse link e o salvamento da nova senha. O codigo foi
separado entre formularios, views, rotas e um servico de envio de e-mail.”

**Arquivos para apresentar**

- `loja/forms/AuthForm.py`
- `loja/views/AuthView.py`
- `loja/urls/AuthUrls.py`
- `loja/services.py`
- `projeto3/settings.py`

## 1. Formulario que recebe o e-mail

**Arquivo:** `loja/forms/AuthForm.py`

```python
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

**Fala sugerida**

“Este formulario representa os dados enviados pela pessoa que esqueceu a
senha. `EmailField` verifica se o valor tem formato de e-mail e
`required=True` impede que o campo fique vazio. A validacao acontece no
servidor, mesmo que o navegador tambem ajude no preenchimento.”

**Ponto para destacar**

O formulario valida o formato, mas nao decide se existe uma conta com aquele
endereco. Essa consulta e feita pela view.

## 2. Rota que conecta a URL a view

**Arquivo:** `loja/urls/AuthUrls.py`

```python
path('recovery', recovery_view, name='recovery')
path(
    'change-password/<uidb64>/<token>/',
    change_password,
    name='change_password',
)
```

**Fala sugerida**

“As rotas ligam os enderecos acessados no navegador as funcoes Python. A rota
`recovery` recebe o pedido de recuperacao. A rota `change_password` recebe o
identificador do usuario e o token, que serao conferidos antes de aceitar a
nova senha. Os nomes das rotas tambem permitem gerar os caminhos com
`reverse()` em vez de repetir URLs fixas.”

Ha tambem a rota `change-password/`, ligada a `password_change_view`, que e
usada por pessoas autenticadas para trocar a senha com a senha atual. Ela e
diferente da recuperacao por e-mail.

## 3. View que recebe o pedido

**Arquivo:** `loja/views/AuthView.py`

O inicio de `recovery_view` cria o formulario com os dados enviados:

```python
@require_http_methods(['GET', 'POST'])
def recovery_view(request):
    form = RecoveryForm(request.POST or None)
    status = 200
```

**Fala sugerida**

“A view aceita apenas GET e POST. No GET, apresenta a pagina com o formulario.
No POST, recebe os dados, verifica o limite de solicitacoes e valida o
formulario antes de procurar a conta.”

### Limite de solicitacoes

```python
source_ip = request.META.get('REMOTE_ADDR', 'unknown')
bucket = int(time.time() // RECOVERY_WINDOW_SECONDS)
ip_digest = hashlib.sha256(source_ip.encode('utf-8')).hexdigest()
cache_key = f'password-recovery:{ip_digest}:{bucket}'
```

**Fala sugerida**

“Para reduzir pedidos repetidos, o sistema usa uma chave de cache associada
ao IP e a janela de tempo atual. O IP e transformado em um resumo SHA-256
antes de compor a chave. O limite definido no arquivo e de cinco pedidos a
cada quinze minutos. Se exceder, a resposta e HTTP 429.”

### Consulta da conta

```python
email = form.cleaned_data['email']
user = User.objects.filter(
    email__iexact=email,
    is_active=True,
).first()
```

**Fala sugerida**

“Depois da validacao, a view procura uma conta ativa. `email__iexact` faz a
comparacao sem diferenciar letras maiusculas de minusculas. Se encontrar o
usuario, chama o servico que prepara e envia o e-mail.”

### Resposta generica

```python
messages.success(
    request,
    'Se houver uma conta associada a esse e-mail, enviaremos '
    'instrucoes para redefinir sua senha.',
)
return redirect('recovery')
```

**Fala sugerida**

“A mesma confirmacao e exibida quer a conta exista, quer nao. Assim, a pagina
nao serve para descobrir quais enderecos estao cadastrados. Falhas no envio
sao registradas no log do servidor, sem expor detalhes tecnicos na tela.”

## 4. Servico que prepara o link

**Arquivo:** `loja/services.py`

```python
uid = urlsafe_base64_encode(force_bytes(user.pk))
token = default_token_generator.make_token(user)
```

**Fala sugerida**

“O servico transforma o identificador do usuario em uma representacao que
pode ser colocada na URL e pede ao Django um token de redefinicao. A
codificacao do identificador nao e uma senha nem um token secreto; a
validacao de acesso depende do token gerado pelo mecanismo de autenticacao
do Django.”

Em seguida, o caminho da rota e montado:

```python
reset_path = reverse(
    'change_password',
    kwargs={'uidb64': uid, 'token': token},
)
```

**Fala sugerida**

“`reverse()` encontra a rota pelo nome e preenche os parametros do usuario e
do token. Isso evita construir manualmente o caminho e ajuda a manter o
servico consistente com as URLs cadastradas.”

## 5. Montagem e envio do e-mail

```python
reset_base_url = settings.PASSWORD_RESET_BASE_URL
reset_url = (
    f'{reset_base_url.rstrip("/")}{reset_path}'
    if reset_base_url
    else request.build_absolute_uri(reset_path)
)
```

**Fala sugerida**

“Se `PASSWORD_RESET_BASE_URL` estiver configurada, o servico usa o dominio
publico indicado. Caso contrario, monta o endereco usando a requisicao atual.
Em producao, configurar a URL publica evita enviar links com `localhost`.”

O servico renderiza dois formatos e monta a mensagem:

```python
context = {'user': user, 'reset_url': reset_url}
text_message = render_to_string('email/recovery.txt', context)
html_message = render_to_string('email/recovery.html', context)

message = EmailMultiAlternatives(
    subject='Redefinição de senha',
    body=text_message,
    from_email=settings.DEFAULT_FROM_EMAIL,
    to=[user.email],
)
message.attach_alternative(html_message, 'text/html')
sent_count = message.send(fail_silently=False)
```

**Fala sugerida**

“O e-mail tem uma versao em texto e outra em HTML, para funcionar em
diferentes clientes de e-mail. O link e enviado ao endereco da conta. Com
`fail_silently=False`, erros nao sao ocultados pelo mecanismo de envio.”

**Arquivos de template**

- `loja/templates/email/recovery.txt`
- `loja/templates/email/recovery.html`

## 6. Validacao do link recebido

**Arquivo:** `loja/views/AuthView.py`

```python
user = _get_user_from_uid(uidb64)
valid_token = (
    user is not None
    and user.is_active
    and default_token_generator.check_token(user, token)
)
```

**Fala sugerida**

“Quando a pessoa abre o link, a view decodifica o identificador e verifica se
o usuario existe, esta ativo e possui um token valido. Se qualquer uma dessas
condicoes falhar, o sistema nao apresenta o formulario de troca.”

Um link invalido ou expirado retorna HTTP 400. O prazo padrao do token vem de
`PASSWORD_RESET_TIMEOUT` em `projeto3/settings.py`, com valor de uma hora se
nao houver outro valor configurado.

## 7. Validacao e salvamento da nova senha

**Arquivo:** `loja/forms/AuthForm.py`

```python
new_password = forms.CharField(
    label='Nova senha',
    widget=forms.PasswordInput(attrs={'class': 'form-control'}),
    required=True,
)
confirm_password = forms.CharField(
    label='Confirme a nova senha',
    widget=forms.PasswordInput(attrs={'class': 'form-control'}),
    required=True,
)
```

O formulario compara os campos e chama a validacao de senha do Django:

```python
if new_password and confirm_password and new_password != confirm_password:
    self.add_error('confirm_password', 'As senhas não coincidem.')
```

**Fala sugerida**

“Os dois campos sao obrigatorios e usam `PasswordInput`, para esconder os
caracteres digitados. O formulario impede que a pessoa envie duas senhas
diferentes. Ele tambem chama os validadores de senha configurados no Django.”

**Observacao importante**

No estado atual do projeto, `AUTH_PASSWORD_VALIDATORS` esta vazio em
`projeto3/settings.py`. Portanto, nao ha regras adicionais de complexidade
configuradas, embora a verificacao de que as duas senhas coincidem continue
funcionando.

Quando o formulario e valido, a view grava a nova senha:

```python
user.set_password(form.cleaned_data['new_password'])
user.save(update_fields=['password'])
```

**Fala sugerida**

“`set_password()` aplica o mecanismo de hash do Django antes de salvar. A
senha nao e guardada em texto puro. Depois da alteracao, o link antigo deixa
de ser valido porque o token depende do estado da conta.”

## 8. Diferenca entre recuperacao e troca autenticada

**Arquivo:** `loja/views/AuthView.py`

```python
@never_cache
@login_required
def password_change_view(request):
    ...
```

**Fala sugerida**

“Esta outra view e para quem ja esta conectado. O decorador `login_required`
exige uma sessao autenticada, e o formulario nativo do Django pede a senha
atual. Depois de salvar, `update_session_auth_hash()` mantem a pessoa
conectada. Essa operacao nao usa o token enviado por e-mail.”

## 9. Configuracao de e-mail

**Arquivo:** `projeto3/settings.py`

```python
EMAIL_HOST = os.environ.get('EMAIL_HOST', '')
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get(
    'DEFAULT_FROM_EMAIL',
    EMAIL_HOST_USER or 'webmaster@localhost',
)
```

**Fala sugerida**

“As configuracoes sao lidas de variaveis de ambiente, normalmente colocadas
no `.env`, em vez de deixar credenciais escritas no codigo. Em
desenvolvimento, sem `EMAIL_HOST`, o projeto usa o backend de console e
imprime a mensagem no terminal; para entregar e-mails, e preciso configurar
um servidor SMTP.”

## 10. Testes e encerramento

**Arquivo:** `loja/tests.py`

**Fala sugerida**

“Os testes verificam tanto os caminhos de sucesso quanto os de falha. Eles
conferem o envio em backend de teste, a resposta generica para endereco
desconhecido, o limite por IP, tokens invalidos ou expirados e a troca real
da senha. Tambem confirmam que o link nao pode ser reutilizado e que a senha
nova permite entrar.”

Para executar os testes, no diretorio `projeto3-main`:

```sh
python manage.py test
```

**Encerramento sugerido**

“Em resumo, a view coordena o fluxo, os formularios validam os dados, o
servico prepara o e-mail e o Django verifica o token e armazena a nova senha
com hash. A resposta generica protege a privacidade das contas, e o limite
por IP reduz solicitacoes repetidas.”
