# Explicacao detalhada do codigo de recuperacao e alteracao de senha

Este documento complementa `RECUPERACAO_SENHA.md` e
`APRESENTACAO_RECUPERACAO_SENHA.md`. Aqui, a explicacao acompanha o codigo
real do projeto, mostra como os arquivos se conectam e detalha o que acontece
em cada etapa.

## 1. Visao geral da arquitetura

A funcionalidade foi dividida entre formularios, views, URLs, templates,
servico de e-mail e configuracoes:

| Arquivo | Responsabilidade no fluxo |
|---|---|
| `loja/forms/AuthForm.py` | Define os campos e as validacoes |
| `loja/views/AuthView.py` | Recebe a requisicao HTTP e coordena as acoes |
| `loja/urls/AuthUrls.py` | Associa os caminhos aos nomes das views |
| `loja/urls/__init__.py` | Junta todas as URLs da aplicacao |
| `loja/services.py` | Monta o token e envia o e-mail |
| `loja/templates/auth/` | Exibe os formularios e mensagens |
| `loja/templates/email/` | Monta as mensagens HTML e texto |
| `loja/tests.py` | Verifica o comportamento do fluxo |
| `projeto3/settings.py` | Configura banco, cache, e-mail e validade do token |

O Django usa o padrao MVC, chamado internamente de MTV:

1. A URL identifica a view correspondente.
2. A view valida dados e consulta ou altera modelos.
3. O template gera a resposta HTML.
4. O formulario separa validacao e apresentacao dos campos.

## 2. Rotas da autenticacao

O arquivo `loja/urls/AuthUrls.py` registra:

```python
path('login', login_view, name='login')
path('register', register_view, name='register')
path('logout', logout_view, name='logout')
path('recovery', recovery_view, name='recovery')
path('change-password/', password_change_view, name='password_change')
path(
    'change-password/<uidb64>/<token>/',
    change_password,
    name='change_password',
)
```

Os nomes servem para produzir URLs com `reverse()` ou `{% url %}`. Assim, o
codigo nao depende de caminhos escritos diretamente em varios lugares.

`loja/urls/__init__.py` importa `auth_urls` e o adiciona a lista global. Por
fim, `projeto3/urls.py` inclui todas as URLs da loja na raiz do projeto:

```python
path('', include('loja.urls'))
```

Existem dois caminhos diferentes com nomes parecidos:

- `/change-password/` altera a senha de quem esta autenticado.
- `/change-password/<uidb64>/<token>/` altera a senha por recuperacao.

Essa separacao evita confundir uma pessoa que tem sessao ativa com uma pessoa
que esqueceu a senha.

## 3. Tela de login e acesso ao fluxo

A view `login_view`, em `loja/views/AuthView.py`, cria o formulario de login e
passa `recovery_url` para o template:

```python
context = {
    'form': login_form,
    'title': 'Login',
    'button_text': 'Entrar',
    'link_text': 'Registrar',
    'link_href': reverse('register'),
    'recovery_url': reverse('recovery'),
}
```

No template `loja/templates/auth/auth.html`, o link aparece separadamente:

```django
{% if recovery_url %}
  <a href="{{ recovery_url }}">
    Esqueci minha senha
  </a>
{% endif %}
```

O mesmo template de autenticacao usa o objeto `form` para renderizar os campos
e exibir os erros de validacao. Para recuperacao, a view envia o formulario
`RecoveryForm`; para login, envia `LoginForm`.

## 4. Formularios usados no codigo

### 4.1 RecoveryForm

`loja/forms/AuthForm.py` define:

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

O campo:

- e obrigatorio;
- usa o tipo HTML `email`;
- valida o formato no servidor;
- permite autocomplete no navegador.

### 4.2 ChangePasswordForm

O formulario da redefinicao pede a nova senha e sua confirmacao:

```python
new_password = forms.CharField(
    label='Nova senha',
    widget=forms.PasswordInput(),
    required=True,
)
confirm_password = forms.CharField(
    label='Confirme a nova senha',
    widget=forms.PasswordInput(),
    required=True,
)
```

Ele recebe o usuario no construtor:

```python
def __init__(self, *args, user=None, **kwargs):
    self.user = user
    super().__init__(*args, **kwargs)
```

Esse usuario e necessario por `validate_password(password, self.user)`. Esse
metodo permite ao Django avaliar a senha em relacao ao usuario, mas os
validadores ativos dependem de `AUTH_PASSWORD_VALIDATORS`.

No projeto atual, esse conjunto esta vazio:

```python
AUTH_PASSWORD_VALIDATORS = []
```

Por isso, nao existem regras adicionais de comprimento ou complexidade
configuradas. O formulario ainda confirma que os dois valores sao iguais.

### 4.3 AuthenticatedPasswordChangeForm

Para uma pessoa autenticada, o projeto usa o `PasswordChangeForm` nativo do
Django:

```python
class AuthenticatedPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        labels = {
            'old_password': 'Senha atual',
            'new_password1': 'Nova senha',
            'new_password2': 'Confirme a nova senha',
        }
```

O formulario herdado ja exige a senha atual, valida a nova senha e confirma a
segunda entrada. Os nomes em ingles sao mantidos internamente, mas os rotulos
exibidos sao traduzidos.

## 5. Solicitacao de recuperacao

O metodo principal e `recovery_view`, decorado com
`require_http_methods(['GET', 'POST'])`. Por isso, apenas GET e POST sao
aceitos nessa rota.

### 5.1 Criacao do formulario

```python
form = RecoveryForm(request.POST or None)
```

- Em GET, `request.POST` esta vazio, entao o Django cria um formulario nao
  associado.
- Em POST, o formulario recebe os dados enviados e pode ser validado.

### 5.2 Identificacao do IP

No POST, o codigo pega o endereco remoto:

```python
source_ip = request.META.get('REMOTE_ADDR', 'unknown')
```

Depois cria uma chave de cache baseada em um intervalo de tempo:

```python
bucket = int(time.time() // RECOVERY_WINDOW_SECONDS)
ip_digest = hashlib.sha256(source_ip.encode('utf-8')).hexdigest()
cache_key = f'password-recovery:{ip_digest}:{bucket}'
```

`RECOVERY_WINDOW_SECONDS` vale 15 minutos. O IP nao fica salvo diretamente:
o codigo calcula um SHA-256 e usa o resultado na chave.

O cache permite apenas cinco tentativas por IP em cada intervalo. O valor
padrao local pode ser suficiente em desenvolvimento. Em producao com varios
processos ou servidores, um cache compartilhado e necessario.

### 5.3 Busca da conta

Depois da validacao do formulario:

```python
email = form.cleaned_data['email']
user = User.objects.filter(
    email__iexact=email,
    is_active=True,
).first()
```

`iexact` torna a busca insensivel a maiusculas e minusculas no endereco.
A condicao `is_active=True` impede o envio para contas desativadas.

Quando encontra o usuario, a view chama:

```python
send_recovery_email(user, request)
```

### 5.4 Resposta sem enumeracao de contas

Existindo ou nao uma conta, a resposta usa a mesma mensagem:

```python
'Se houver uma conta associada a esse e-mail, enviaremos '
'instrucoes para redefinir sua senha.'
```

Esse comportamento impede que um visitante descubra quais e-mails estao
cadastrados observando a resposta da pagina.

Se o limite for excedido, o codigo registra uma mensagem de erro e a view
retorna HTTP 429. Os demais casos usam HTTP 200 ou redirecionamento HTTP 302.

## 6. Geracao e envio do link

### 6.1 Identificador codificado

Em `loja/services.py`, o identificador numerico do usuario e convertido em
texto seguro para URL:

```python
uid = urlsafe_base64_encode(force_bytes(user.pk))
```

Essa codificacao nao substitui criptografia. Ela apenas representa o identificador
em formato utilizavel em uma URL.

### 6.2 Token de redefinicao

O token e criado pelo Django:

```python
token = default_token_generator.make_token(user)
```

O gerador combina o estado atual da conta e o valor da senha. A verificacao
usa esse mesmo estado. Por isso, a troca da senha invalida o token anterior.

Na configuracao atual, a validade vem de:

```python
PASSWORD_RESET_TIMEOUT = int(
    os.environ.get('PASSWORD_RESET_TIMEOUT', '3600')
)
```

Sem a variavel no `.env`, o prazo e de 3600 segundos, ou uma hora.

### 6.3 Montagem da URL

O nome da view gera o caminho:

```python
reset_path = reverse(
    'change_password',
    kwargs={'uidb64': uid, 'token': token},
)
```

O resultado tem o formato:

```text
/change-password/<uid>/<token>/
```

A URL publica pode ser configurada no `.env`:

```dotenv
PASSWORD_RESET_BASE_URL=https://meu-dominio.example
```

O codigo concatena essa base ao caminho. Quando ela nao existe, usa
`request.build_absolute_uri(reset_path)`, construindo a URL a partir da
requisicao.

Em desenvolvimento, isso pode produzir `http://localhost:8000/...`, que nao
sera acessivel em outro dispositivo.

### 6.4 Texto HTML e texto simples

O contexto enviado aos templates contem o usuario e a URL:

```python
context = {'user': user, 'reset_url': reset_url}
```

O mesmo e-mail pode ser exibido em dois formatos:

- `loja/templates/email/recovery.txt` para clientes simples;
- `loja/templates/email/recovery.html` para clientes com HTML.

O objeto `EmailMultiAlternatives` envia o texto como corpo principal e adiciona
a versao HTML como alternativa:

```python
message = EmailMultiAlternatives(
    subject=subject,
    body=text_message,
    from_email=settings.DEFAULT_FROM_EMAIL,
    to=[user.email],
)
message.attach_alternative(html_message, 'text/html')
```

O envio nao fica silencioso:

```python
sent_count = message.send(fail_silently=False)
if sent_count != 1:
    raise RuntimeError('O e-mail de redefinicao nao foi enviado.')
```

Somente uma mensagem confirma sucesso. O metodo envia exatamente para a
colecao `to=[user.email]`.

## 7. Tratamento de erros no envio

Na view, o envio fica dentro de um bloco que captura falhas de rede e SMTP:

```python
try:
    send_recovery_email(user, request)
except (OSError, smtplib.SMTPException):
    logger.exception(
        'Falha ao enviar e-mail de redefinicao de senha.'
    )
```

Em caso de erro:

- o log registra a excecao no servidor;
- o usuario nao recebe detalhes tecnicos;
- a pagina continua mostrando a resposta generica;
- o codigo nao revela se a conta existe.

Outras excecoes nao previstas nao sao convertidas em uma resposta de falha
generica, permitindo que sejam vistas pelo monitoramento ou pelo debug.

## 8. Abertura do link de redefinicao

### 8.1 Decodificacao do identificador

A funcao privada `_get_user_from_uid` recebe o valor `uidb64` da URL:

```python
user_id = urlsafe_base64_decode(uidb64).decode()
return User.objects.get(pk=user_id)
```

Ela devolve `None` se o identificador estiver malformado, nao puder ser
decodificado ou nao corresponder a nenhum usuario.

Falhas tratadas incluem:

- `TypeError`
- `ValueError`
- `OverflowError`
- `UnicodeDecodeError`
- `User.DoesNotExist`

### 8.2 Validacao do token

Antes de mostrar o formulario:

```python
valid_token = (
    user is not None
    and user.is_active
    and default_token_generator.check_token(user, token)
)
```

Todas as condicoes sao necessarias:

1. o identificador precisa apontar para um usuario;
2. a conta precisa estar ativa;
3. o token precisa ser valido para o estado atual da conta.

### 8.3 Resposta para link invalido

Um link invalido ou expirado retorna HTTP 400 e desabilita o formulario:

```python
{'form': None, 'link_valid': False}
```

O template apresenta apenas a mensagem e o botao de retorno ao login.

### 8.4 Envio da nova senha

Com o link valido, o POST cria o formulario com o usuario:

```python
form = ChangePasswordForm(request.POST, user=user)
```

Quando ele passa em todas as validacoes:

```python
user.set_password(form.cleaned_data['new_password'])
user.save(update_fields=['password'])
```

`set_password()` aplica o algoritmo de hash configurado pelo Django. O texto
original da senha nao e gravado no banco. Depois, a view cria uma mensagem de
sucesso e redireciona para o login.

Como o estado da senha mudou, o token usado deixa de ser valido. Uma segunda
abertura do mesmo link recalcula o token atual e o rejeita.

## 9. Alteracao com senha atual

A view `password_change_view` exige login pelo decorador `@login_required`.

Se nao houver sessao autenticada, o Django redireciona para `/login?next=...`.

Em um POST valido:

```python
user = form.save()
update_session_auth_hash(request, user)
```

O primeiro metodo grava a nova senha. O segundo atualiza o hash associado a
sessao atual. Sem essa chamada, a pessoa poderia ser desconectada apos a troca.

## 10. Template da redefinicao

O template `change_password.html` recebe `link_valid`:

- com `link_valid=True`, mostra o token CSRF e os campos do formulario;
- com `link_valid=False`, mostra apenas o link de retorno ao login.

O token CSRF protege o POST. O template nao apresenta os campos quando o link
ja expirou ou e invalido.

O template da troca autenticada usa o mesmo padrao, mas nao recebe
`link_valid`, pois o acesso ja foi protegido pelo `@login_required`.

## 11. Configuracoes e segredos

O arquivo `.env`, na raiz de `projeto3-main`, fornece:

```dotenv
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_USE_SSL=false
EMAIL_HOST_USER=seu-endereco@gmail.com
EMAIL_HOST_PASSWORD=sua-senha-de-app
DEFAULT_FROM_EMAIL=seu-endereco@gmail.com
PASSWORD_RESET_TIMEOUT=3600
PASSWORD_RESET_BASE_URL=https://meu-dominio.example
```

O `.env` e carregado por:

```python
load_dotenv(BASE_DIR / '.env')
```

O backend de e-mail depende da configuracao:

```python
EMAIL_BACKEND = os.environ.get(
    'EMAIL_BACKEND',
    (
        'django.core.mail.backends.smtp.EmailBackend'
        if os.environ.get('EMAIL_HOST') or not DEBUG
        else 'django.core.mail.backends.console.EmailBackend'
    ),
)
```

Quando `EMAIL_HOST` esta vazio e o projeto esta em modo DEBUG, o Django usa o
backend de console. Nesse modo, o e-mail aparece no terminal, mas nao e
entregue a um destinatario.

Quando `EMAIL_HOST` esta definido, o backend SMTP e usado. Gmail exige senha
de aplicativo em vez da senha normal da conta.

## 12. Fluxo completo resumido

```text
Pessoa acessa /login
        |
        v
Abre /recovery
        |
        v
POST envia o e-mail
        |
        v
RecoveryForm valida o endereco
        |
        v
recovery_view limita o IP
        |
        v
Busca usuario ativo por email__iexact
        |
        +-- conta inexistente/inativa --> resposta generica
        |
        +-- conta encontrada
                  |
                  v
          send_recovery_email()
                  |
                  v
          gera uid + token
                  |
                  v
          envia HTML e texto
                  |
                  v
Pessoa abre /change-password/<uid>/<token>/
                  |
                  v
Decodifica uid e valida usuario, conta ativa e token
                  |
                  +-- invalido --> HTTP 400
                  |
                  +-- valido
                         |
                         v
                    valida duas senhas
                         |
                         v
                    set_password() + save()
                         |
                         v
                    token anterior deixa de valer
                         |
                         v
                    redireciona para login
```

## 13. Como os testes cobrem o codigo

Os testes em `loja/tests.py` usam o backend de e-mail em memoria
`locmem.EmailBackend`, evitando depender de um servidor SMTP real durante a
suporte da suite.

Principais verificacoes:

- login possui o link para recuperacao;
- o endereco precisa ter formato valido;
- o usuario em maiusculas e minusculas recebe o e-mail;
- enderecos desconhecidos nao geram e-mail;
- a resposta de sucesso permanece generica;
- cinco solicitacoes passam e a sexta retorna HTTP 429;
- falhas SMTP sao registradas sem alterar a resposta ao usuario;
- o e-mail contem um uid e um token validos;
- `PASSWORD_RESET_BASE_URL` pode ser usada;
- token invalido retorna HTTP 400;
- token expirado retorna HTTP 400;
- a nova senha substitui a antiga;
- o mesmo link nao pode ser reutilizado;
- login com senha antiga deixa de funcionar;
- login com senha nova passa a funcionar;
- usuario autenticado pode alterar senha sem token;
- alteracao autenticada preserva a sessao ativa.

Para executar:

```sh
python manage.py test
```

## 14. Pontos de seguranca e melhorias recomendadas

O projeto ja contem protecoes importantes:

- resposta generica contra enumeracao de contas;
- limite de solicitacoes por IP;
- token temporario associado ao estado do usuario;
- hash seguro da senha pelo Django;
- invalidacao do link apos troca da senha;
- CSRF nos formularios POST;
- segredo de e-mail fora do codigo-fonte;
- registro de falhas SMTP no log.

Para producao, recomenda-se:

1. configurar uma `SECRET_KEY` independente e segura;
2. substituir o SQLite por banco adequado ao volume;
3. configurar `ALLOWED_HOSTS`;
4. usar HTTPS e configurar `CSRF_TRUSTED_ORIGINS`;
5. ativar validadores de senha em `AUTH_PASSWORD_VALIDATORS`;
6. usar cache compartilhado para o limite por IP;
7. configurar `PASSWORD_RESET_BASE_URL`;
8. ativar verificacao TLS no banco e no servidor de e-mail;
9. impedir o commit do arquivo `.env`;
10. monitorar falhas de envio sem registrar conteudo sensivel.
