# Recuperação e alteração de senha

Este documento descreve como o projeto configura e envia e-mails e como
funcionam a solicitação de recuperação e a alteração de senha.

## Configuração de e-mail

As configurações estão em `projeto3/settings.py`. O projeto carrega as
variáveis do arquivo `.env` localizado na raiz `projeto3-main/`, usando
`python-dotenv`. O `.env` não deve ser versionado nem compartilhado: mantenha
as credenciais fora do código-fonte.

Para Gmail, o arquivo `.env` deve conter valores equivalentes a estes
marcadores:

```dotenv
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=true
EMAIL_USE_SSL=false
EMAIL_HOST_USER=seu-endereco@gmail.com
EMAIL_HOST_PASSWORD=sua-senha-de-app
DEFAULT_FROM_EMAIL=seu-endereco@gmail.com
```

Use uma senha de app do Google, não a senha normal da conta. Com `EMAIL_HOST`
configurado, o backend padrão é o SMTP do Django. Em desenvolvimento, quando
`EMAIL_HOST` não está definido, o backend padrão é o de console: as mensagens
são impressas no terminal e não são entregues. `EMAIL_BACKEND` pode ser
definido explicitamente para escolher outro backend, como o backend de teste
em memória.

`EMAIL_TIMEOUT` configura o tempo limite da conexão. `EMAIL_USE_TLS` e
`EMAIL_USE_SSL` selecionam os modos de segurança da conexão; para a configuração
Gmail acima, usa-se TLS na porta 587 e SSL fica desativado.

`PASSWORD_RESET_TIMEOUT` define a validade do link em segundos e, por padrão,
é uma hora. `PASSWORD_RESET_BASE_URL` é opcional: configure-o com a URL
acessível publicamente quando os destinatários não puderem acessar o servidor
pelo endereço usado na solicitação. Sem essa variável, o endereço do link é
montado a partir da requisição; em desenvolvimento, isso pode resultar em um
link com `localhost`, que não funciona em outro dispositivo.

## Solicitar recuperação

O formulário `RecoveryForm`, em `loja/forms/AuthForm.py`, usa
`forms.EmailField`, que exige o preenchimento e valida o formato do endereço.
A view `recovery_view`, em `loja/views/AuthView.py`, atende GET e POST na URL
`/recovery`, registrada em `loja/urls/AuthUrls.py`.

No POST, a view:

1. Valida o formulário.
2. Limita solicitações por IP a cinco por janela de 15 minutos, usando o cache
   configurado no Django.
3. Procura, sem diferenciar maiúsculas de minúsculas, uma conta ativa com aquele
   e-mail.
4. Se encontra a conta, chama `send_recovery_email`.
5. Exibe uma confirmação genérica e redireciona à página de recuperação,
   independentemente de a conta existir. Isso evita revelar quais endereços
   estão cadastrados.

Falhas de rede e de SMTP são registradas no log do servidor; a resposta visível
ao usuário continua genérica. Se o limite de solicitações for excedido, a view
responde com HTTP 429. Em instalações com vários processos ou servidores, use
um cache compartilhado para que o limite seja comum a todas as instâncias.

O link “Esqueci minha senha” é mostrado na tela de login em
`loja/templates/auth/auth.html`.

## Montagem e envio do e-mail

A função `send_recovery_email`, em `loja/services.py`, prepara o link e envia a
mensagem:

- Codifica o identificador do usuário para a URL.
- Gera um token com `default_token_generator` do Django.
- Usa o nome da URL `change_password` para montar o caminho.
- Usa `PASSWORD_RESET_BASE_URL`, se configurado; caso contrário, usa o host da
  requisição.
- Renderiza as versões texto e HTML a partir de
  `loja/templates/email/recovery.txt` e
  `loja/templates/email/recovery.html`.
- Envia ambas as versões com `EmailMultiAlternatives`, usando
  `DEFAULT_FROM_EMAIL`.

O envio usa `fail_silently=False`. Se o backend não confirmar o envio de
exatamente uma mensagem, o serviço sinaliza uma falha em vez de tratar o envio
como bem-sucedido.

## Alterar senha pelo link de recuperação

A URL `change-password/<uidb64>/<token>/` chama `change_password`, também em
`loja/views/AuthView.py`. Ao abrir o link, a view decodifica o identificador e
verifica se o usuário existe, está ativo e possui um token válido. Um token
inválido ou expirado apresenta uma mensagem de erro e resposta HTTP 400.

O token é verificado pelo gerador nativo do Django: não é guardado em um campo
do usuário nem criado com um hash fixo. Ele expira conforme
`PASSWORD_RESET_TIMEOUT` e deixa de ser válido depois da alteração da senha.

O formulário `ChangePasswordForm`, em `loja/forms/AuthForm.py`, pede a nova
senha duas vezes, confirma que os valores coincidem e chama os validadores de
senha do Django. Após a validação, a view grava a senha com
`user.set_password()`, preservando o hash seguro do Django, e redireciona para
o login.

**Observação sobre os validadores:** atualmente,
`AUTH_PASSWORD_VALIDATORS` está vazio em `projeto3/settings.py`. Assim, embora o
formulário invoque `validate_password`, não há regras de complexidade
configuradas para aplicar. A confirmação de que as duas senhas coincidem
continua ativa.

## Alterar senha com sessão autenticada

O projeto também oferece uma alteração de senha diferente da recuperação por
e-mail. A URL `/change-password/` chama `password_change_view` e exige que a
pessoa esteja autenticada. O formulário
`AuthenticatedPasswordChangeForm`, baseado no formulário nativo do Django,
solicita a senha atual e a nova senha.

Quando a alteração é válida, o formulário salva a senha e
`update_session_auth_hash()` mantém a sessão atual autenticada. Essa rota não
usa o token de recuperação.

## Testes

Execute os testes a partir do diretório `projeto3-main`:

```sh
python manage.py test
```

Os testes de autenticação cobrem o envio em backend de teste, a resposta
genérica para e-mails existentes e inexistentes, o limite de solicitações,
tokens inválidos ou expirados, reutilização do link, alteração efetiva da
senha e login com a nova senha. Para testar a entrega real, configure o SMTP no
`.env` e use uma conta de teste controlada.
